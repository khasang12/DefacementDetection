"""
Content fetching module using Playwright and Selenium.
"""

import os
from typing import Tuple, Optional
from playwright.sync_api import sync_playwright
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

from logger import get_logger
from config import get_config


class ContentFetcher:
    """Handles fetching web content using different browser drivers."""

    def __init__(self, config=None):
        """Initialize the fetcher with configuration."""
        self.config = config or get_config()
        self.logger = get_logger("fetcher")

        self.timeout = self.config.CONTENT_FETCH_TIMEOUT
        self.playwright_url = self.config.PLAYWRIGHT_DRIVER_URL
        self.selenium_url = self.config.WEBDRIVER_URL

    def _debug_playwright_request(self, request):
        self.logger.debug(
            f"Playwright Request: {request.method} {request.url} Headers: {request.headers}"
        )

    def _debug_playwright_response(self, response):
        self.logger.debug(
            f"Playwright Response: {response.status} {response.url} Headers: {response.headers}"
        )

    def fetch(
        self, url: str, method: str = "playwright"
    ) -> Tuple[Optional[str], Optional[bytes]]:
        """
        Fetches content and screenshot for a URL.
        Returns: (html_content, screenshot_bytes)
        """
        self.logger.info(f"Fetching {url} using {method}")
        try:
            if method == "playwright":
                return self._fetch_with_playwright(url)
            elif method == "selenium":
                return self._fetch_with_selenium(url)
            else:
                raise ValueError(f"Unknown fetch method: {method}")
        except Exception as e:
            self.logger.error(f"Failed to fetch {url} using {method}: {e}")
            return None, None

    def _fetch_with_playwright(self, url: str) -> Tuple[Optional[str], Optional[bytes]]:
        """Fetches using Playwright (sockpuppetbrowser)."""
        if not self.playwright_url:
            raise EnvironmentError("PLAYWRIGHT_DRIVER_URL not set in configuration.")

        with sync_playwright() as p:
            try:
                browser = p.chromium.connect_over_cdp(self.playwright_url)
                context = browser.new_context(
                    viewport=self.config.VIEWPORT,
                    user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
                    extra_http_headers={},
                )
                page = context.new_page()

                page.on("request", self._debug_playwright_request)
                page.on("response", self._debug_playwright_response)

                page.goto(
                    url,
                    wait_until="networkidle",
                    timeout=self.timeout * 1000,
                    referer="https://google.com/",
                )

                # Wait a bit more for any dynamic content to load
                time.sleep(self.config.PAGE_LOAD_DELAY)

                html_content = page.content()

                screenshot_bytes = page.screenshot(full_page=True)

                page.close()
                context.close()
                browser.close()

                self.logger.info(f"Playwright fetch for {url} successful")
                return html_content, screenshot_bytes
            except Exception as e:
                self.logger.error(f"Playwright fetch for {url} failed: {e}")
                return None, None

    def _fetch_with_selenium(self, url: str) -> Tuple[Optional[str], Optional[bytes]]:
        """Fetches using Selenium."""
        if not self.selenium_url:
            raise EnvironmentError("WEBDRIVER_URL not set in configuration.")

        chrome_options = Options()
        for option in self.config.CHROME_OPTIONS:
            chrome_options.add_argument(option)
        chrome_options.add_argument(
            "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )

        try:
            driver = webdriver.Remote(
                command_executor=self.selenium_url, options=chrome_options
            )

            driver.set_page_load_timeout(self.timeout)

            driver.get(url)

            WebDriverWait(driver, self.timeout).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            time.sleep(self.config.PAGE_LOAD_DELAY)

            html_content = driver.page_source

            # Take full page screenshot
            # Selenium's get_screenshot_as_png only captures the visible area
            # For full page, we need to use JavaScript to get total height and stitch screenshots
            total_height = driver.execute_script("return document.body.scrollHeight")
            driver.set_window_size(self.config.VIEWPORT_WIDTH, total_height)
            screenshot_bytes = driver.get_screenshot_as_png()

            driver.quit()

            self.logger.info(f"Selenium fetch for {url} successful")
            self.logger.debug(
                f"Content length: {len(html_content)} chars, Screenshot size: {len(screenshot_bytes)} bytes"
            )
            return html_content, screenshot_bytes
        except Exception as e:
            self.logger.error(f"Selenium fetch for {url} failed: {e}")
            return None, None

    def test_connection(self, method: str = "playwright") -> bool:
        """Test connection to the browser service."""
        try:
            if method == "playwright":
                if not self.playwright_url:
                    return False
                with sync_playwright() as p:
                    browser = p.chromium.connect_over_cdp(self.playwright_url)
                    browser.close()
                    return True
            elif method == "selenium":
                if not self.selenium_url:
                    return False
                chrome_options = Options()
                # Add all configured Chrome options for consistency
                for option in self.config.CHROME_OPTIONS:
                    chrome_options.add_argument(option)
                driver = webdriver.Remote(
                    command_executor=self.selenium_url, options=chrome_options
                )
                driver.quit()
                return True
        except Exception as e:
            self.logger.error(f"Connection test failed for {method}: {e}")
            return False
