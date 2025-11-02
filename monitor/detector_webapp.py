"""
Main application entry point for the Defection Detection System.
Combines the web UI and scheduler functionality.
"""

import os
import time
import threading
import queue
from datetime import datetime


from config import get_config
from datastore.store import DataStore
from webui.routes import create_app
from logger import setup_logging, get_logger
from crawler_worker import CrawlerWorker
from detection_worker import DefectionDetectionWorker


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
                watch_uuid = self.work_queue.get(
                    timeout=self.config.WORKER_QUEUE_TIMEOUT
                )
                if watch_uuid is None:
                    break

                worker.process_watch_job(watch_uuid)

                self.work_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                self.logger.error(f"Worker error: {e}")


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
                watch_uuid = self.work_queue.get(
                    timeout=self.config.WORKER_QUEUE_TIMEOUT
                )
                if watch_uuid is None:
                    break

                worker.process_watch_job(watch_uuid)
                self.work_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                self.logger.error(f"Worker error: {e}")

    def start(self):
        """Start the entire system."""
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
