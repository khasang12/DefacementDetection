"""
Datastore module for managing watch configurations and history storage.
"""

import json
import os
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, Tuple

try:
    from ..logger import get_logger
except ImportError:
    from logger import get_logger


class DataStore:
    """Handles all read/write operations for watches and history."""

    def __init__(self, config):
        """Initialize the datastore with configuration and logger."""
        self.config = config
        self.logger = get_logger("datastore")

        # Initialize paths from configuration
        self.watch_file = config.WATCH_FILE
        self.history_path = config.HISTORY_PATH

        # Ensure directories exist
        os.makedirs(self.history_path, exist_ok=True)
        if not os.path.exists(self.watch_file):
            with open(self.watch_file, "w") as f:
                json.dump({}, f)

    def get_all_watches(self) -> Dict[str, Any]:
        """Fetches all watch configurations from watches.json."""
        self.logger.debug("Loading watches from JSON configuration")
        try:
            with open(self.watch_file, "r") as f:
                watches = json.load(f)
                self.logger.info(f"Loaded {len(watches)} watch configurations")
                return watches
        except Exception as e:
            self.logger.error(f"Failed to load watches configuration: {e}")
            return {}

    def get_watch(self, watch_uuid: str) -> Optional[Dict[str, Any]]:
        """Gets a single watch by its UUID."""
        watches = self.get_all_watches()
        return watches.get(watch_uuid)

    def add_watch(
        self,
        url: str,
        interval_seconds: int,
        fetch_method: str = None,
        watch_type: str = "url",
        parent_uuid: str = None,
        default_child_interval_seconds: int = 3600,
    ) -> str:
        """Adds a new URL to the watch list."""
        if fetch_method is None:
            fetch_method = self.config.DEFAULT_FETCH_METHOD

        watches = self.get_all_watches()
        watch_uuid = str(uuid.uuid4())
        watches[watch_uuid] = {
            "url": url,
            "interval": interval_seconds,
            "fetch_method": fetch_method,  # 'playwright' or 'selenium'
            "last_checked": 0,
            "status": self.config.STATUSES["NEW"],
            "is_defaced": False,
            "watch_type": watch_type,  # 'url' or 'site'
            "parent_uuid": parent_uuid,  # Links a child URL watch to its parent site watch
            "default_child_interval": default_child_interval_seconds,  # Set on the "Site Watch," defines the interval for all child watches it creates
        }
        self._save_watches(watches)
        os.makedirs(os.path.join(self.history_path, watch_uuid), exist_ok=True)
        self.logger.info(
            f"Added new {'site' if watch_type == 'site' else 'url'} watch {watch_uuid} for {url}"
        )
        return watch_uuid

    def get_child_watches(self, parent_uuid: str) -> Dict[str, Any]:
        """Returns all watches that have the given parent_uuid as their parent."""
        all_watches = self.get_all_watches()
        child_watches = {}

        for watch_uuid, watch in all_watches.items():
            if watch.get("parent_uuid") == parent_uuid:
                child_watches[watch_uuid] = watch

        self.logger.debug(
            f"Found {len(child_watches)} child watches for parent {parent_uuid}"
        )
        return child_watches

    def update_watch_status(
        self, watch_uuid: str, status: str, is_defaced: Optional[bool] = None
    ) -> None:
        """Updates the status and last_checked time for a watch."""
        watches = self.get_all_watches()
        if watch_uuid in watches:
            watches[watch_uuid]["last_checked"] = int(datetime.now().timestamp())
            watches[watch_uuid]["status"] = status
            if is_defaced is not None:
                watches[watch_uuid]["is_defaced"] = is_defaced
            self._save_watches(watches)

    def delete_watch(self, watch_uuid: str) -> bool:
        """Deletes a watch from the configuration."""
        watches = self.get_all_watches()
        if watch_uuid in watches:
            del watches[watch_uuid]
            self._save_watches(watches)

            # Optionally delete history directory
            watch_dir = os.path.join(self.history_path, watch_uuid)
            if os.path.exists(watch_dir):
                import shutil

                shutil.rmtree(watch_dir)

            self.logger.info(f"Deleted watch {watch_uuid}")
            return True
        return False

    def _save_watches(self, watches: Dict[str, Any]) -> None:
        """Private helper to save the main watch file."""
        with open(self.watch_file, "w") as f:
            json.dump(watches, f, indent=4)

    def save_snapshot(
        self, watch_uuid: str, content_html: str, screenshot_png: bytes
    ) -> str:
        """Saves a new content snapshot and screenshot."""
        timestamp = int(datetime.now().timestamp())
        watch_dir = os.path.join(self.history_path, watch_uuid)

        html_file = f"{timestamp}_content.html"
        png_file = f"{timestamp}_snapshot.png"

        with open(os.path.join(watch_dir, html_file), "w", encoding="utf-8") as f:
            f.write(content_html)

        with open(os.path.join(watch_dir, png_file), "wb") as f:
            f.write(screenshot_png)

        self.logger.info(f"Saved snapshot for {watch_uuid} at {timestamp}")
        return os.path.join(watch_dir, html_file)

    def get_latest_snapshot_path(self, watch_uuid: str) -> Optional[str]:
        """Finds the most recent content.html file for a watch."""
        watch_dir = os.path.join(self.history_path, watch_uuid)
        if not os.path.exists(watch_dir):
            return None

        files = [f for f in os.listdir(watch_dir) if f.endswith("_content.html")]
        if not files:
            return None
        latest_file = sorted(files)[-1]
        return os.path.join(watch_dir, latest_file)

    def get_snapshot_content(self, snapshot_path: str) -> str:
        """Reads the content of a snapshot file."""
        with open(snapshot_path, "r", encoding="utf-8") as f:
            return f.read()

    def get_watch_history(self, watch_uuid: str) -> list:
        """Returns list of snapshot timestamps for a watch."""
        watch_dir = os.path.join(self.history_path, watch_uuid)
        if not os.path.exists(watch_dir):
            return []

        files = [f for f in os.listdir(watch_dir) if f.endswith("_content.html")]
        timestamps = []
        for f in sorted(files):
            timestamp = int(f.split("_")[0])
            timestamps.append(timestamp)

        return sorted(timestamps, reverse=True)

    def save_diff(
        self, watch_uuid: str, old_timestamp: int, new_timestamp: int, diff_html: str
    ) -> str:
        """Saves a diff between two snapshots."""
        watch_dir = os.path.join(self.history_path, watch_uuid)
        diff_file = f"{new_timestamp}_diff_{old_timestamp}.html"

        with open(os.path.join(watch_dir, diff_file), "w", encoding="utf-8") as f:
            f.write(diff_html)

        return os.path.join(watch_dir, diff_file)
