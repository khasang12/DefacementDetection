import os
import queue
from datetime import datetime


from datastore.store import DataStore
from fetching.fetcher import ContentFetcher
from diffing.calculator import DiffCalculator
from detection.detector import DefacementDetector
from notification.alerter import Alerter
from logger import get_logger, log_watch_event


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

            prev_snapshot_path = self.datastore.get_latest_snapshot_path(watch_uuid)
            prev_content = None

            if prev_snapshot_path and prev_snapshot_path != snapshot_path:
                prev_content = self.datastore.get_snapshot_content(prev_snapshot_path)

                diff_html = self.diff_calculator.get_diff(
                    prev_content,
                    html_content,
                    f"Previous Version ({datetime.fromtimestamp(watch['last_checked'])})",
                    f"Current Version ({datetime.now()})",
                )

                old_timestamp = int(os.path.basename(prev_snapshot_path).split("_")[0])
                new_timestamp = int(os.path.basename(snapshot_path).split("_")[0])
                self.datastore.save_diff(
                    watch_uuid, old_timestamp, new_timestamp, diff_html
                )

                is_defaced, reasons = self.detector.detect(
                    html_content, screenshot_bytes, prev_content
                )

                if is_defaced:
                    self.alerter.send_alert(watch_uuid, watch["url"], reasons)
                    self.datastore.update_watch_status(
                        watch_uuid, self.config.STATUSES["DEFACED"], True
                    )
                    log_watch_event(
                        watch_uuid, watch["url"], "defaced", {"reasons": reasons}
                    )
                    if watch.get("parent_uuid"):
                        self.datastore.update_watch_status(
                            watch["parent_uuid"], self.config.STATUSES["DEFACED"], True
                        )
                else:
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
                is_defaced, reasons = self.detector.detect(
                    html_content, screenshot_bytes, prev_content
                )

                if is_defaced:
                    self.alerter.send_alert(watch_uuid, watch["url"], reasons)
                    self.datastore.update_watch_status(
                        watch_uuid, self.config.STATUSES["DEFACED"], True
                    )
                    log_watch_event(
                        watch_uuid, watch["url"], "defaced", {"reasons": reasons}
                    )
                    if watch.get("parent_uuid"):
                        self.datastore.update_watch_status(
                            watch["parent_uuid"], self.config.STATUSES["DEFACED"], True
                        )
                else:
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
