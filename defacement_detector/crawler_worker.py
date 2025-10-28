import os
import time
import threading
import queue
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import json

from flask import Flask

from config import get_config
from datastore.store import DataStore
from fetching.fetcher import ContentFetcher
from diffing.calculator import DiffCalculator
from detection.detector import DefacementDetector
from notification.alerter import Alerter
from webui.routes import create_app
from crawling import crawler
from logger import setup_logging, get_logger, log_watch_event


class CrawlerWorker:
    """Worker process that handles crawling sites to discover URLs."""

    def __init__(self, crawl_queue: queue.Queue, datastore: DataStore, config):
        """Initialize the crawler worker with a queue and datastore."""
        self.crawl_queue = crawl_queue
        self.datastore = datastore
        self.config = config
        self.logger = get_logger("crawler_worker")

    def run(self):
        """Main worker loop."""
        while True:
            try:
                # Get crawl job from queue (blocking)
                watch_uuid = self.crawl_queue.get(
                    timeout=self.config.WORKER_QUEUE_TIMEOUT
                )
                if watch_uuid is None:  # Poison pill
                    break

                # Process the crawl job
                self.process_crawl_job(watch_uuid)

                # Mark task as done
                self.crawl_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                self.logger.error(f"CrawlerWorker error: {e}")

    def process_crawl_job(self, watch_uuid: str):
        """
        Process a single crawl job.
        Discovers URLs on the site and adds them as new watches if they don't exist.
        """
        try:
            self.logger.info(f"Starting crawl job for site watch {watch_uuid}")

            # Get the parent watch configuration
            parent_watch = self.datastore.get_watch(watch_uuid)
            if not parent_watch:
                self.logger.error(f"Parent watch {watch_uuid} not found")
                return

            # Crawl the site to discover internal URLs
            self.logger.info(f"Crawling site: {parent_watch['url']}")
            discovered_urls = crawler.discover_links(parent_watch["url"], self.config)

            if not discovered_urls:
                self.logger.warning(
                    f"No URLs discovered for site: {parent_watch['url']}"
                )
                # Still update the status even if no URLs were found
                self.datastore.update_watch_status(
                    watch_uuid, self.config.STATUSES["NORMAL"]
                )
                return

            # Get all existing watches to check for duplicates
            all_watches = self.datastore.get_all_watches()
            existing_urls = {watch_info["url"] for watch_info in all_watches.values()}

            # Find new URLs that aren't already being watched
            new_urls = set(discovered_urls) - existing_urls

            self.logger.info(
                f"Found {len(discovered_urls)} total URLs, {len(new_urls)} new URLs for site {parent_watch['url']}"
            )

            # Add new URLs as watches with the parent's settings
            for new_url in new_urls:
                try:
                    child_interval = parent_watch.get("default_child_interval", 3600)
                    fetch_method = parent_watch.get(
                        "fetch_method", self.config.DEFAULT_FETCH_METHOD
                    )

                    # Add the new URL as a child watch
                    self.datastore.add_watch(
                        url=new_url,
                        interval_seconds=child_interval,
                        fetch_method=fetch_method,
                        watch_type="url",
                        parent_uuid=watch_uuid,
                        default_child_interval_seconds=child_interval,
                    )
                    self.logger.info(f"Added new child watch for: {new_url}")
                except Exception as e:
                    self.logger.error(f"Failed to add watch for {new_url}: {e}")

            # Update the parent watch status to indicate it was crawled
            self.datastore.update_watch_status(
                watch_uuid, self.config.STATUSES["NORMAL"]
            )
            self.logger.info(f"Completed crawl job for site watch {watch_uuid}")

        except Exception as e:
            self.logger.error(f"Error processing crawl job {watch_uuid}: {e}")
            try:
                # Update status to error if something went wrong
                self.datastore.update_watch_status(watch_uuid, "error")
            except:
                pass
