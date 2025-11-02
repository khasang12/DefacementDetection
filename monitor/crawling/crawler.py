"""
Site crawler module for discovering internal links on a website.

This module uses Scrapy to crawl a given base URL and discover all internal links,
respecting robots.txt and following best practices for crawling performance and
politeness.
"""

from scrapy.crawler import CrawlerProcess
from scrapy.spiders import CrawlSpider, Rule
from scrapy.linkextractors import LinkExtractor
from urllib.parse import urlparse
import logging
from typing import List
import traceback
import multiprocessing
from multiprocessing import Queue


class InternalLinkSpider(CrawlSpider):
    """
    A Scrapy spider to crawl internal links within a domain.

    This spider follows all internal links and collects URLs that belong to the
    same domain as the starting URL.
    """

    name = "internal_link_spider"

    def __init__(
        self,
        start_url: str,
        allowed_domain: str,
        results_list: List[str],
        *args,
        **kwargs,
    ):
        """
        Initialize the spider with start URL, allowed domain, and results list.

        Args:
            start_url: The URL to start crawling from
            allowed_domain: The domain to restrict crawling to (to prevent external links)
            results_list: A list to store discovered URLs
        """
        self.start_urls = [start_url]

        self.allowed_domains = [allowed_domain]

        self.results_list = results_list

        super().__init__(*args, **kwargs)

        self.rules = (
            Rule(
                LinkExtractor(
                    allow_domains=self.allowed_domains,
                    unique=True,
                ),
                callback="parse_item",
                follow=True,
            ),
        )

        # Reinitialize rules to ensure they're properly set
        self._compile_rules()

    def parse_item(self, response):
        """
        Callback method to process each response and extract URLs.

        This method is called for each URL that the spider visits.
        It adds the URL to the results list if it's not already present.

        Args:
            response: The response object from the crawled page
        """
        if response.url not in self.results_list:
            self.results_list.append(response.url)

        # Log the visited URL for debugging
        self.logger.info(f"Visited: {response.url}")


def _run_crawl(base_url: str, config, results_queue: Queue):
    """
    Internal target function to run the crawl in a separate process.

    This function calls the original discover_links and puts the
    results into the provided queue.
    """
    try:
        results = discover_links(base_url, config)
        results_queue.put(results)
    except Exception as e:
        logging.error(f"Error in crawler subprocess: {e}")
        logging.error(traceback.format_exc())
        results_queue.put([])


def run_crawler_in_process(base_url: str, config) -> List[str]:
    """
    Runs the Scrapy crawler in a separate, isolated process.

    This function should be called by your main application instead of
    calling discover_links() directly. It prevents the
    'ReactorNotRestartable' error when running multiple crawls.

    Args:
        base_url: The base URL to start crawling from
        config: Configuration object (must be "pickleable")

    Returns:
        A list of unique URLs discovered during crawling.
    """
    ctx = multiprocessing.get_context("spawn")
    results_queue = ctx.Queue()

    process = ctx.Process(target=_run_crawl, args=(base_url, config, results_queue))

    logging.info(f"Starting crawler process for: {base_url}")
    process.start()

    results = results_queue.get()

    process.join()
    logging.info(f"Crawler process finished for: {base_url}")

    return results


def discover_links(base_url: str, config) -> List[str]:
    """
    Discover internal links on a website using Scrapy.

    This function creates and runs a Scrapy crawler to find all internal links
    on the provided base URL, respecting robots.txt and other crawling constraints.

    Args:
        base_url: The base URL to start crawling from
        config: Configuration object with crawler settings

    Returns:
        A list of unique URLs discovered during crawling
    """
    # Extract the domain from the base URL to set as the allowed domain
    parsed_url = urlparse(base_url)
    domain = parsed_url.netloc

    # Create a list to store discovered URLs
    discovered_urls = []

    # Configure Scrapy settings for polite crawling
    settings = {
        "LOG_LEVEL": config.LOG_LEVEL,
        "USER_AGENT": config.CRAWLER_USER_AGENT,
        "ROBOTSTXT_OBEY": True,
        "CLOSESPIDER_PAGECOUNT": config.CRAWLER_MAX_PAGES,
        "DOWNLOAD_DELAY": 0.25,
        "CONCURRENT_REQUESTS": 8,
        "CONCURRENT_REQUESTS_PER_DOMAIN": 4,
        "RETRY_TIMES": 2,
        "DOWNLOAD_TIMEOUT": 10,
        "CLOSESPIDER_TIMEOUT": 30,
    }

    try:
        process = CrawlerProcess(settings=settings)

        process.crawl(
            InternalLinkSpider,
            start_url=base_url,
            allowed_domain=domain,
            results_list=discovered_urls,
        )

        process.start()

    except Exception as e:
        # Log any errors that occur during crawling
        logging.error(f"Error during crawling: {e}")
        logging.error(traceback.format_exc())
        return []

    # Return the list of unique URLs discovered during crawling
    return list(set(discovered_urls))
