"""
Simple logging module for the Defacement Detection System.
Provides basic console and file logging.

Usage:
    from logger import get_logger, log_defacement_alert
    logger = get_logger("my_module")
    logger.info("This is a log message")
    
    # For alerts
    log_defacement_alert(uuid, url, reasons)
"""

import logging
import sys
from datetime import datetime
from typing import Optional, Dict, Any
import json
from pathlib import Path
from config import get_config


class ColoredFormatter(logging.Formatter):
    """Console formatter with ANSI colors."""

    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",     # Cyan
        "INFO": "\033[32m",      # Green
        "WARNING": "\033[33m",   # Yellow
        "ERROR": "\033[31m",     # Red
        "CRITICAL": "\033[35m",  # Magenta
        "RESET": "\033[0m",      # Reset
    }

    def format(self, record):
        """Format the log record with colors."""
        # Add color to level name
        if hasattr(record, "levelname"):
            color = self.COLORS.get(record.levelname, self.COLORS["RESET"])
            record.levelname = f"{color}{record.levelname}{self.COLORS['RESET']}"

        return super().format(record)


def setup_logging(log_level: str = "INFO", log_dir: str = "logs"):
    """
    Set up simple logging configuration with colored console output.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: Directory to store log files
    """
    # Create logs directory
    log_dir_path = Path(log_dir)
    log_dir_path.mkdir(exist_ok=True)
    
    # Create console handler with colors
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(ColoredFormatter(
        "%(asctime)s - %(name)s - %(filename)s:%(lineno)d - %(levelname)s - %(message)s"
    ))
    
    # Create file handler without colors
    file_handler = logging.FileHandler(
        log_dir_path / "defacement_detection.log", 
        encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    ))
    
    # Configure root logger
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        handlers=[console_handler, file_handler]
    )


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance."""
    return logging.getLogger(name)


def log_defacement_alert(watch_uuid: str, url: str, reasons: list, severity: str = "medium"):
    """
    Log defacement alerts.
    
    Args:
        watch_uuid: Unique identifier for the watch
        url: URL that was defaced
        reasons: List of detection reasons
        severity: Alert severity level
    """
    logger = get_logger("defacement_detection.alerts")
    
    # Log the alert
    alert_message = f"🚨 DEFACEMENT ALERT - {url} - Reasons: {', '.join(reasons)}"
    logger.critical(alert_message)
    
    # Also save to alerts.json file
    config = get_config()
    alert_data = {
        "timestamp": datetime.now().isoformat(),
        "type": "defacement_alert", 
        "watch_uuid": watch_uuid,
        "url": url,
        "reasons": reasons,
        "severity": severity,
    }
    
    alerts_file = Path(config.LOG_DIR) / "alerts.json"
    try:
        # Read existing alerts
        if alerts_file.exists():
            with open(alerts_file, "r") as f:
                alerts = json.load(f)
        else:
            alerts = []
            
        # Add new alert
        alerts.append(alert_data)
        
        # Keep only last 1000 alerts
        alerts = alerts[-1000:]
        
        # Write back
        with open(alerts_file, "w") as f:
            json.dump(alerts, f, indent=2)
            
    except Exception as e:
        logger.error(f"Failed to save alert to file: {e}")


def log_watch_event(watch_uuid: str, url: str, event_type: str, details: Optional[Dict[str, Any]] = None):
    """
    Log watch-specific events.
    
    Args:
        watch_uuid: Unique identifier for the watch
        url: URL being watched
        event_type: Type of event (check_start, check_complete, error, etc.)
        details: Additional event details
    """
    logger = get_logger("defacement_detection.watch")
    
    message = f"[{event_type}] Watch {watch_uuid} - {url}"
    if details:
        details_str = ", ".join(f"{k}: {v}" for k, v in details.items())
        message += f" - {details_str}"
    
    if event_type in ["error", "defaced"]:
        logger.error(message)
    elif event_type in ["warning", "changed"]:
        logger.warning(message)  
    else:
        logger.info(message)
