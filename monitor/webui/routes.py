"""
Flask routes for the web UI.
"""

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    send_file,
)
import os
from datetime import datetime
from typing import Dict, Any
import traceback
import collections

from datastore.store import DataStore
from fetching.fetcher import ContentFetcher
from diffing.calculator import DiffCalculator
from detection.detector import DefacementDetector
from notification.alerter import Alerter
from config import Config
from logger import get_logger


def create_app(config: Config, datastore: DataStore, crawl_queue=None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.secret_key = os.urandom(24)  # For flash messages

    # Initialize components
    fetcher = ContentFetcher(config)
    diff_calculator = DiffCalculator()
    detector = DefacementDetector()
    alerter = Alerter(config)
    logger = get_logger("webui")
    history_path = config.HISTORY_PATH

    # Store the crawl queue in the app for use in routes
    app.crawl_queue = crawl_queue

    @app.route("/")
    def index():
        """Main dashboard page."""
        watches = datastore.get_all_watches()

        # Create a counter for child watches to count pages for each site watch
        child_counts = collections.Counter(
            w["parent_uuid"] for w in watches.values() if w.get("parent_uuid")
        )

        # Filter to only show top-level watches (those without a parent)
        display_watches = {}
        for uuid, watch in watches.items():
            # Skip children, they are shown in details page
            if watch.get("parent_uuid"):
                continue

            # For site watches, add the child count
            if watch.get("watch_type") == "site":
                watch["child_count"] = child_counts.get(uuid, 0)

            display_watches[uuid] = watch

        return render_template("index.html", watches=display_watches)

    @app.route("/add_watch", methods=["GET", "POST"])
    def add_watch():
        """Add a new URL to watch."""
        if request.method == "POST":
            url = request.form.get("url", "").strip()
            fetch_method = request.form.get("fetch_method", "playwright")

            # Check if this is a site watch
            is_site_watch = request.form.get("monitor_entire_site") == "on"
            watch_type = "site" if is_site_watch else "url"

            if is_site_watch:
                # For site watches, use crawl interval and set child interval
                interval = int(request.form.get("crawl_interval", "86400"))
                child_interval = int(request.form.get("child_interval", "3600"))
            else:
                # For URL watches, use the normal interval
                interval = int(request.form.get("interval", "3600"))
                child_interval = 3600  # Default/ignored for URL watches

            if not url:
                flash("URL is required", "error")
                return render_template("add_watch.html")

            try:
                interval = int(interval)
                if interval < 60:  # Minimum 1 minute
                    interval = 60
            except ValueError:
                interval = 3600  # Default to 1 hour

            # Add the watch with the appropriate parameters
            watch_uuid = datastore.add_watch(
                url,
                interval,
                fetch_method,
                watch_type=watch_type,
                parent_uuid=None,
                default_child_interval_seconds=child_interval,
            )
            flash(
                f"Added {'site' if is_site_watch else 'URL'} watch for {url}", "success"
            )
            return redirect(url_for("index"))

        return render_template("add_watch.html")

    @app.route("/delete_watch/<watch_uuid>")
    def delete_watch(watch_uuid: str):
        """Delete a watch."""
        watch = datastore.get_watch(watch_uuid)
        if watch:
            if datastore.delete_watch(watch_uuid):
                flash(f'Deleted watch for {watch["url"]}', "success")
            else:
                flash("Failed to delete watch", "error")
        else:
            flash("Watch not found", "error")
        return redirect(url_for("index"))

    @app.route("/history/<watch_uuid>")
    def history(watch_uuid: str):
        """Show history for a specific watch."""
        watch = datastore.get_watch(watch_uuid)
        if not watch:
            flash("Watch not found", "error")
            return redirect(url_for("index"))

        history_timestamps = datastore.get_watch_history(watch_uuid)
        history_data = []

        for timestamp in history_timestamps:
            watch_dir = os.path.join("datastore", "data", "history", watch_uuid)
            html_file = f"{timestamp}_content.html"
            png_file = f"{timestamp}_snapshot.png"

            history_data.append(
                {
                    "timestamp": timestamp,
                    "date": datetime.fromtimestamp(timestamp),
                    "html_file": html_file,
                    "png_file": png_file,
                    "html_exists": os.path.exists(os.path.join(watch_dir, html_file)),
                    "png_exists": os.path.exists(os.path.join(watch_dir, png_file)),
                }
            )

        return render_template(
            "history.html", watch=watch, watch_uuid=watch_uuid, history=history_data
        )

    @app.route("/view_snapshot/<watch_uuid>/<timestamp>")
    def view_snapshot(watch_uuid: str, timestamp: str):
        """View a specific snapshot."""
        watch = datastore.get_watch(watch_uuid)
        if not watch:
            flash("Watch not found", "error")
            return redirect(url_for("index"))

        parent_uuid = watch.get("parent_uuid", None)

        try:
            timestamp_int = int(timestamp)
        except ValueError:
            flash("Invalid timestamp", "error")
            return redirect(url_for("history", watch_uuid=watch_uuid))

        watch_dir = os.path.join("datastore", "data", "history", watch_uuid)
        html_file = os.path.join(watch_dir, f"{timestamp_int}_content.html")

        if not os.path.exists(html_file):
            flash("Snapshot not found", "error")
            return redirect(url_for("history", watch_uuid=watch_uuid))

        with open(html_file, "r", encoding="utf-8") as f:
            content = f.read()

        return render_template(
            "snapshot.html",
            watch=watch,
            watch_uuid=watch_uuid,
            timestamp=timestamp_int,
            content=content,
            parent_uuid=parent_uuid,
        )

    @app.route("/api/test_fetch", methods=["POST"])
    def api_test_fetch():
        """API endpoint to test fetching a URL."""
        data = request.get_json()
        url = data.get("url")
        method = data.get("method", "playwright")

        if not url:
            return jsonify({"success": False, "error": "URL is required"})

        try:
            html_content, screenshot_bytes = fetcher.fetch(url, method)
            if html_content and screenshot_bytes:
                return jsonify(
                    {
                        "success": True,
                        "message": f"Successfully fetched {url}",
                        "content_length": len(html_content),
                        "screenshot_size": len(screenshot_bytes),
                    }
                )
            else:
                return jsonify({"success": False, "error": "Failed to fetch content"})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)})

    def perform_immediate_check(watch_uuid: str) -> Dict[str, Any]:
        """
        Perform an immediate check of a watch.
        Returns: Dict with success status and message
        """
        try:
            watch = datastore.get_watch(watch_uuid)
            if not watch:
                return {"success": False, "error": "Watch not found"}

            logger.info(
                f"Starting immediate check for watch {watch_uuid}: {watch['url']}"
            )

            datastore.update_watch_status(watch_uuid, "checking")

            html_content, screenshot_bytes = fetcher.fetch(
                watch["url"], watch.get("fetch_method", "playwright")
            )

            if not html_content or not screenshot_bytes:
                logger.error(f"Failed to fetch content for {watch['url']}")
                datastore.update_watch_status(watch_uuid, "error")
                return {"success": False, "error": "Failed to fetch content"}

            prev_snapshot_path = datastore.get_latest_snapshot_path(watch_uuid)
            snapshot_path = datastore.save_snapshot(
                watch_uuid, html_content, screenshot_bytes
            )

            prev_content = None

            if prev_snapshot_path and prev_snapshot_path != snapshot_path:
                prev_content = datastore.get_snapshot_content(prev_snapshot_path)

                # Calculate diff
                diff_html = diff_calculator.get_diff(
                    prev_content,
                    html_content,
                    f"Previous Version ({datetime.fromtimestamp(watch['last_checked'])})",
                    f"Current Version ({datetime.now()})",
                )

                old_timestamp = int(os.path.basename(prev_snapshot_path).split("_")[0])
                new_timestamp = int(os.path.basename(snapshot_path).split("_")[0])
                datastore.save_diff(watch_uuid, old_timestamp, new_timestamp, diff_html)

                is_defaced, reasons = detector.detect(
                    html_content, screenshot_bytes, prev_content
                )

                if is_defaced:
                    alerter.send_alert(watch_uuid, watch["url"], reasons)
                    datastore.update_watch_status(watch_uuid, "defaced", True)
                    logger.critical(
                        f"DEFACEMENT DETECTED for {watch['url']} - Reasons: {reasons}"
                    )
                    return {
                        "success": True,
                        "message": "Defacement detected!",
                        "status": "defaced",
                        "reasons": reasons,
                    }
                else:
                    # Check if previously defaced and now recovered
                    if watch.get("is_defaced", False):
                        alerter.send_recovery_alert(watch_uuid, watch["url"])
                        datastore.update_watch_status(watch_uuid, "normal", False)
                        logger.info(f"RECOVERY detected for {watch['url']}")
                        return {
                            "success": True,
                            "message": "Content appears to be restored",
                            "status": "normal",
                        }
                    else:
                        datastore.update_watch_status(watch_uuid, "changed")
                        logger.info(f"Changes detected for {watch['url']}")
                        return {
                            "success": True,
                            "message": "Content has changed",
                            "status": "changed",
                        }
            else:
                datastore.update_watch_status(watch_uuid, "normal")
                is_defaced, reasons = detector.detect(
                    html_content, screenshot_bytes, prev_content
                )
                if is_defaced:
                    alerter.send_alert(watch_uuid, watch["url"], reasons)
                    datastore.update_watch_status(watch_uuid, "defaced", True)
                    logger.critical(
                        f"DEFACEMENT DETECTED for {watch['url']} - Reasons: {reasons}"
                    )
                    return {
                        "success": True,
                        "message": "Defacement detected!",
                        "status": "defaced",
                        "reasons": reasons,
                    }
                logger.info(f"Baseline established for {watch['url']}")
                return {
                    "success": True,
                    "message": "Baseline established successfully",
                    "status": "normal",
                }

        except Exception as e:
            logger.error(f"Error during immediate check for {watch_uuid}: {e}")
            logger.debug(traceback.format_exc())
            try:
                datastore.update_watch_status(watch_uuid, "error")
            except:
                pass
            return {"success": False, "error": str(e)}

    @app.route("/api/check_now/<watch_uuid>")
    def api_check_now(watch_uuid: str):
        """API endpoint to check a URL immediately."""
        try:
            watch = datastore.get_watch(watch_uuid)
            if not watch:
                return jsonify({"success": False, "error": "Watch not found"})

            # Handle site vs URL watches differently
            if watch.get("watch_type") == "site":
                if app.crawl_queue:
                    app.crawl_queue.put(watch_uuid)
                    return jsonify({"success": True, "message": "Site crawl queued"})
                else:
                    return jsonify(
                        {"success": False, "error": "Crawl queue not available"}
                    )
            else:
                result = perform_immediate_check(watch_uuid)
                return jsonify(result)
        except Exception as e:
            logger.error(f"API check now failed for {watch_uuid}: {e}")
            return jsonify({"success": False, "error": str(e)})

    @app.route("/screenshot/<watch_uuid>/<timestamp>")
    def view_screenshot(watch_uuid: str, timestamp: str):
        """View a screenshot."""
        try:
            timestamp_int = int(timestamp)
        except ValueError:
            flash("Invalid timestamp", "error")
            return redirect(url_for("index"))

        watch_dir = os.path.join(history_path, watch_uuid)
        png_file = os.path.join(watch_dir, f"{timestamp_int}_snapshot.png")

        if not os.path.exists(png_file):
            flash("Screenshot not found", "error")
            return redirect(url_for("index"))

        return send_file(png_file, mimetype="image/png")

    @app.route("/compare/<watch_uuid>/<old_timestamp>/<new_timestamp>")
    def compare_snapshots(watch_uuid: str, old_timestamp: str, new_timestamp: str):
        """Compare two snapshots."""
        watch = datastore.get_watch(watch_uuid)
        if not watch:
            flash("Watch not found", "error")
            return redirect(url_for("index"))

        try:
            old_ts = int(old_timestamp)
            new_ts = int(new_timestamp)
        except ValueError:
            flash("Invalid timestamp", "error")
            return redirect(url_for("history", watch_uuid=watch_uuid))

        # Load both snapshots
        watch_dir = os.path.join("datastore", "data", "history", watch_uuid)
        old_file = os.path.join(watch_dir, f"{old_ts}_content.html")
        new_file = os.path.join(watch_dir, f"{new_ts}_content.html")

        if not os.path.exists(old_file) or not os.path.exists(new_file):
            flash("One or both snapshots not found", "error")
            return redirect(url_for("history", watch_uuid=watch_uuid))

        with open(old_file, "r", encoding="utf-8") as f:
            old_content = f.read()

        with open(new_file, "r", encoding="utf-8") as f:
            new_content = f.read()

        diff_html = diff_calculator.get_diff(
            old_content,
            new_content,
            f"Version {datetime.fromtimestamp(old_ts)}",
            f"Version {datetime.fromtimestamp(new_ts)}",
        )

        change_summary = diff_calculator.get_change_summary(old_content, new_content)

        return render_template(
            "compare.html",
            watch=watch,
            watch_uuid=watch_uuid,
            old_timestamp=old_ts,
            new_timestamp=new_ts,
            diff_html=diff_html,
            change_summary=change_summary,
        )

    @app.route("/api/status")
    def api_status():
        """API endpoint to get system status."""
        watches = datastore.get_all_watches()

        # Count by status
        status_counts = {
            "new": 0,
            "checking": 0,
            "normal": 0,
            "changed": 0,
            "defaced": 0,
        }

        for watch in watches.values():
            status = watch.get("status", "new")
            if status in status_counts:
                status_counts[status] += 1

        # Test browser connections
        playwright_ok = fetcher.test_connection("playwright")
        selenium_ok = fetcher.test_connection("selenium")

        return jsonify(
            {
                "total_watches": len(watches),
                "status_counts": status_counts,
                "browser_status": {
                    "playwright": playwright_ok,
                    "selenium": selenium_ok,
                },
            }
        )

    @app.route("/site/<site_watch_uuid>")
    def site_details(site_watch_uuid: str):
        """Show details for a Site Watch and list its child URL watches."""
        parent_watch = datastore.get_watch(site_watch_uuid)
        if not parent_watch or parent_watch.get("watch_type") != "site":
            flash("Site watch not found", "error")
            return redirect(url_for("index"))

        child_watches = datastore.get_child_watches(site_watch_uuid)

        return render_template(
            "site_details.html",
            parent_watch=parent_watch,
            child_watches=child_watches,
            parent_watch_uuid=site_watch_uuid,
        )

    return app
