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


class InternalLinkSpider(CrawlSpider):
    """
    A Scrapy spider to crawl internal links within a domain.
    
    This spider follows all internal links and collects URLs that belong to the
    same domain as the starting URL.
    """
    
    name = "internal_link_spider"
    
    def __init__(self, start_url: str, allowed_domain: str, results_list: List[str], *args, **kwargs):
        """
        Initialize the spider with start URL, allowed domain, and results list.
        
        Args:
            start_url: The URL to start crawling from
            allowed_domain: The domain to restrict crawling to (to prevent external links)
            results_list: A list to store discovered URLs
        """
        # Set the starting URL
        self.start_urls = [start_url]
        
        # Set the allowed domain to restrict crawling to internal links only
        self.allowed_domains = [allowed_domain]
        
        # Reference to the results list to store found URLs
        self.results_list = results_list
        
        # Initialize parent class
        super().__init__(*args, **kwargs)
        
        # Define the crawling rules - follow all internal links
        self.rules = (
            Rule(
                LinkExtractor(
                    allow_domains=self.allowed_domains,  # Only follow links within allowed domains
                    unique=True  # Only follow each URL once
                ),
                callback='parse_item',
                follow=True  # Follow discovered links to continue crawling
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
        # Add the URL to results list if it's not already there
        if response.url not in self.results_list:
            self.results_list.append(response.url)
            
        # Log the visited URL for debugging
        self.logger.info(f"Visited: {response.url}")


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
        "ROBOTSTXT_OBEY": True,  # Respect robots.txt
        "CLOSESPIDER_PAGECOUNT": config.CRAWLER_MAX_PAGES,  # Limit number of pages to prevent infinite crawling
        "DOWNLOAD_DELAY": 0.25,  # Delay between requests to be polite
        "CONCURRENT_REQUESTS": 8,  # Number of concurrent requests
        "CONCURRENT_REQUESTS_PER_DOMAIN": 4,  # Max concurrent requests per domain
        "RETRY_TIMES": 2,  # Number of times to retry failed requests
        "DOWNLOAD_TIMEOUT": 10,  # Timeout for each request
    }
    
    try:
        # Create the CrawlerProcess with the configured settings
        process = CrawlerProcess(settings=settings)
        
        # Start the crawl with the InternalLinkSpider
        process.crawl(
            InternalLinkSpider,
            start_url=base_url,
            allowed_domain=domain,
            results_list=discovered_urls
        )
        
        # Start the crawling process (this will block until crawling is finished)
        process.start()
        
    except Exception as e:
        # Log any errors that occur during crawling
        logging.error(f"Error during crawling: {e}")
        return []  # Return empty list in case of error
    
    # Return the list of unique URLs discovered during crawling
    return list(set(discovered_urls))