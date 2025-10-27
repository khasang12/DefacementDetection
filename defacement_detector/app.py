"""
Main application entry point for the Defection Detection System.
Combines the web UI and scheduler functionality.
"""

import os
import time
import threading
import queue
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import json

from flask import Flask

# Import configuration
from config import get_config

# Import our modules
from datastore.store import DataStore
from fetching.fetcher import ContentFetcher
from diffing.calculator import DiffCalculator
from detection.detector import DefacementDetector
from notification.alerter import Alerter

# Import web UI routes
from webui.routes import create_app

# Import crawling module
from crawling import crawler

# Import logging
try:
    from .logger import setup_logging, get_logger, log_watch_event
except ImportError:
    from logger import setup_logging, get_logger, log_watch_event


class DefectionDetectionWorker:
    """Worker process that handles checking URLs for defacement."""

    def __init__(self, work_queue: queue.Queue, datastore: DataStore, config):
        """Initialize the worker with a queue and datastore."""
        self.work_queue = work_queue
        self.datastore = datastore
        self.config = config
        self.fetcher = ContentFetcher(config)
        self.diff_calculator = DiffCalculator()
        self.detector = DefacementDetector(config)
        self.alerter = Alerter(config)
        self.logger = get_logger("worker")

    def process_watch_job(self, watch_uuid: str) -> bool:
        """
        Process a single watch job.
        Returns: True if successful, False otherwise
        """
        try:
            log_watch_event(
                watch_uuid,
                watch["url"] if "watch" in locals() else "unknown",
                "check_start",
            )

            # Get watch configuration
            watch = self.datastore.get_watch(watch_uuid)
            if not watch:
                self.logger.error(f"Watch {watch_uuid} not found")
                log_watch_event(
                    watch_uuid, "unknown", "error", {"reason": "watch_not_found"}
                )
                return False

            # Update status to checking
            self.datastore.update_watch_status(
                watch_uuid, self.config.STATUSES["CHECKING"]
            )
            log_watch_event(
                watch_uuid,
                watch["url"],
                "status_update",
                {"status": self.config.STATUSES["CHECKING"]},
            )

            # Fetch content and screenshot
            html_content, screenshot_bytes = self.fetcher.fetch(
                watch["url"],
                watch.get("fetch_method", self.config.DEFAULT_FETCH_METHOD),
            )

            if not html_content or not screenshot_bytes:
                self.logger.error(f"Failed to fetch content for {watch['url']}")
                log_watch_event(
                    watch_uuid, watch["url"], "error", {"reason": "fetch_failed"}
                )
                self.datastore.update_watch_status(watch_uuid, "error")
                return False

            # Save new snapshot
            snapshot_path = self.datastore.save_snapshot(
                watch_uuid, html_content, screenshot_bytes
            )

            # Get previous snapshot for comparison
            prev_snapshot_path = self.datastore.get_latest_snapshot_path(watch_uuid)
            prev_content = None

            if prev_snapshot_path and prev_snapshot_path != snapshot_path:
                prev_content = self.datastore.get_snapshot_content(prev_snapshot_path)

                # Calculate diff
                diff_html = self.diff_calculator.get_diff(
                    prev_content,
                    html_content,
                    f"Previous Version ({datetime.fromtimestamp(watch['last_checked'])})",
                    f"Current Version ({datetime.now()})",
                )

                # Save diff
                old_timestamp = int(os.path.basename(prev_snapshot_path).split("_")[0])
                new_timestamp = int(os.path.basename(snapshot_path).split("_")[0])
                self.datastore.save_diff(
                    watch_uuid, old_timestamp, new_timestamp, diff_html
                )

                # Detect defacement
                is_defaced, reasons = self.detector.detect(
                    html_content, screenshot_bytes, prev_content
                )

                if is_defaced:
                    # Send alert
                    self.alerter.send_alert(watch_uuid, watch["url"], reasons)
                    self.datastore.update_watch_status(
                        watch_uuid, self.config.STATUSES["DEFACED"], True
                    )
                    log_watch_event(
                        watch_uuid, watch["url"], "defaced", {"reasons": reasons}
                    )
                else:
                    # Check if previously defaced and now recovered
                    if watch.get("is_defaced", False):
                        self.alerter.send_recovery_alert(watch_uuid, watch["url"])
                        self.datastore.update_watch_status(
                            watch_uuid, self.config.STATUSES["NORMAL"], False
                        )
                        log_watch_event(watch_uuid, watch["url"], "recovered")
                    else:
                        self.datastore.update_watch_status(
                            watch_uuid, self.config.STATUSES["CHANGED"]
                        )
                        log_watch_event(watch_uuid, watch["url"], "changed")
            else:
                # First time checking this URL
                self.datastore.update_watch_status(
                    watch_uuid, self.config.STATUSES["NORMAL"]
                )
                log_watch_event(watch_uuid, watch["url"], "baseline_established")

            return True

        except Exception as e:
            self.logger.error(f"Error processing watch {watch_uuid}: {e}")
            log_watch_event(watch_uuid, "unknown", "error", {"reason": str(e)})
            try:
                self.datastore.update_watch_status(watch_uuid, "error")
            except:
                pass
            return False


class DefectionDetectionScheduler:
    """Scheduler that manages when to check URLs."""

    def __init__(
        self,
        datastore: DataStore,
        work_queue: queue.Queue,
        crawl_queue: queue.Queue,
        config,
    ):
        """Initialize the scheduler."""
        self.datastore = datastore
        self.work_queue = work_queue
        self.crawl_queue = crawl_queue  # Queue for crawl jobs
        self.config = config
        self.logger = get_logger("scheduler")
        self.running = False

    def start(self):
        """Start the scheduler in a separate thread."""
        self.running = True
        scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        scheduler_thread.start()
        self.logger.info("Scheduler started")

    def stop(self):
        """Stop the scheduler."""
        self.running = False
        self.logger.info("Scheduler stopped")

    def _run_scheduler(self):
        """Main scheduler loop."""
        while self.running:
            try:
                self._check_due_watches()
                time.sleep(self.config.SCHEDULER_POLL_INTERVAL)
            except Exception as e:
                self.logger.error(f"Scheduler error: {e}")
                time.sleep(self.config.SCHEDULER_POLL_INTERVAL)

    def _check_due_watches(self):
        """Check for watches that are due for checking."""
        watches = self.datastore.get_all_watches()
        current_time = int(datetime.now().timestamp())

        for watch_uuid, watch in watches.items():
            last_checked = watch.get("last_checked", 0)
            interval = watch.get("interval", 3600)
            next_check = last_checked + interval

            if current_time >= next_check:
                watch_type = watch.get("watch_type", "url")

                if watch_type == "url":
                    self.logger.info(f"Scheduler: URL watch {watch_uuid} due for check")
                    self.work_queue.put(watch_uuid)
                elif watch_type == "site":
                    self.logger.info(
                        f"Scheduler: Site watch {watch_uuid} due for crawl"
                    )
                    self.crawl_queue.put(watch_uuid)


class DefectionDetectionSystem:
    """Main system that orchestrates everything."""

    def __init__(self, config=None):
        """Initialize the system."""
        self.config = config or get_config()
        self.datastore = DataStore(self.config)
        self.work_queue = queue.Queue()
        self.crawl_queue = queue.Queue()  # New queue for crawl jobs
        self.scheduler = DefectionDetectionScheduler(
            self.datastore, self.work_queue, self.crawl_queue, self.config
        )
        self.workers = []
        self.num_workers = self.config.NUM_WORKERS
        self.logger = get_logger("system")

        # Initialize Flask app
        self.flask_app = create_app(self.config, self.datastore, self.crawl_queue)

        # Add template filter for timestamp formatting
        @self.flask_app.template_filter("timestamp_to_datetime")
        def timestamp_to_datetime(timestamp):
            if timestamp:
                return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
            return "Never"

    def start_workers(self):
        """Start worker threads."""
        for i in range(self.num_workers):
            worker = DefectionDetectionWorker(
                self.work_queue, self.datastore, self.config
            )
            worker_thread = threading.Thread(
                target=self._run_worker,
                args=(worker,),
                daemon=True,
                name=f"Worker-{i+1}",
            )
            worker_thread.start()
            self.workers.append(worker_thread)
            self.logger.info(f"Started worker {i+1}")

    def _run_worker(self, worker: DefectionDetectionWorker):
        """Run a worker thread."""
        while True:
            try:
                # Get work from queue (blocking)
                watch_uuid = self.work_queue.get(
                    timeout=self.config.WORKER_QUEUE_TIMEOUT
                )
                if watch_uuid is None:  # Poison pill
                    break

                # Process the watch job
                worker.process_watch_job(watch_uuid)

                # Mark task as done
                self.work_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                self.logger.error(f"Worker error: {e}")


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


class DefectionDetectionSystem:
    """Main system that orchestrates everything."""

    def __init__(self, config=None):
        """Initialize the system."""
        self.config = config or get_config()
        self.datastore = DataStore(self.config)
        self.work_queue = queue.Queue()
        self.crawl_queue = queue.Queue()  # New queue for crawl jobs
        self.scheduler = DefectionDetectionScheduler(
            self.datastore, self.work_queue, self.crawl_queue, self.config
        )
        self.workers = []
        self.num_workers = self.config.NUM_WORKERS
        self.logger = get_logger("system")

        # Initialize Flask app
        self.flask_app = create_app(self.config, self.datastore, self.crawl_queue)

        # Add template filter for timestamp formatting
        @self.flask_app.template_filter("timestamp_to_datetime")
        def timestamp_to_datetime(timestamp):
            if timestamp:
                return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
            return "Never"

    def start_workers(self):
        """Start worker threads."""
        for i in range(self.num_workers):
            worker = DefectionDetectionWorker(
                self.work_queue, self.datastore, self.config
            )
            worker_thread = threading.Thread(
                target=self._run_worker,
                args=(worker,),
                daemon=True,
                name=f"Worker-{i+1}",
            )
            worker_thread.start()
            self.workers.append(worker_thread)
            self.logger.info(f"Started worker {i+1}")

    def _run_worker(self, worker: DefectionDetectionWorker):
        """Run a worker thread."""
        while True:
            try:
                # Get work from queue (blocking)
                watch_uuid = self.work_queue.get(
                    timeout=self.config.WORKER_QUEUE_TIMEOUT
                )
                if watch_uuid is None:  # Poison pill
                    break

                # Process the watch job
                worker.process_watch_job(watch_uuid)

                # Mark task as done
                self.work_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                self.logger.error(f"Worker error: {e}")

    def start(self):
        """Start the entire system."""
        # Configure logging using our centralized system
        setup_logging(log_level=self.config.LOG_LEVEL, log_dir=self.config.LOG_DIR)

        self.logger.info("Starting Defection Detection System")

        # Start scheduler
        self.scheduler.start()

        # Start workers
        self.start_workers()

        # Start crawler worker
        self.start_crawler_worker()

        # Start Flask app
        self.logger.info(
            f"Starting web server on {self.config.HOST}:{self.config.PORT}"
        )
        self.flask_app.run(
            host=self.config.HOST,
            port=self.config.PORT,
            debug=self.config.DEBUG,
            threaded=True,
        )

    def stop(self):
        """Stop the system."""
        self.logger.info("Stopping Defection Detection System")
        self.scheduler.stop()

        # Send poison pills to workers
        for _ in range(len(self.workers)):
            self.work_queue.put(None)

        # Wait for workers to finish
        for worker_thread in self.workers:
            worker_thread.join(timeout=self.config.WORKER_JOIN_TIMEOUT)

        self.logger.info("System stopped")

    def start_crawler_worker(self):
        """Start the crawler worker thread."""
        self.logger.info("Starting Crawler worker")
        crawler_worker = CrawlerWorker(self.crawl_queue, self.datastore, self.config)
        crawler_thread = threading.Thread(
            target=crawler_worker.run, daemon=True, name="CrawlerWorker"
        )
        crawler_thread.start()
        self.logger.info("Crawler worker started successfully")


def main():
    """Main entry point."""
    # Load configuration
    config = get_config()

    # Set up environment
    os.makedirs(config.DATA_PATH, exist_ok=True)
    os.makedirs(config.LOG_DIR, exist_ok=True)

    # Create and start system
    system = DefectionDetectionSystem(config)

    try:
        system.start()
    except KeyboardInterrupt:
        print("\nShutting down...")
        system.stop()


if __name__ == "__main__":
    main()
