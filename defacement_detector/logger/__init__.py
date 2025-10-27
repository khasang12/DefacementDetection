"""
Logging module for the Defection Detection System.
Provides centralized logging configuration with file and console output.

Usage:
    # Preferred way to get a logger (prevents duplicates)
    from logger import get_defection_logger
    logger_obj = get_defection_logger("my_logger")
    
    # Or use the convenience functions
    from logger import get_logger, log_defacement_alert, log_watch_event
    logger = get_logger("my_logger")
    log_defacement_alert(uuid, url, reasons)
    
    # Avoid direct instantiation of DefectionDetectionLogger to prevent duplicates
"""

import logging as std_logging
import logging.handlers
import sys
from datetime import datetime
from typing import Optional, Dict, Any
import json
from pathlib import Path
from config import get_config


class DefectionDetectionLogger:
    """Centralized logger for the Defection Detection System."""

    def __init__(self, name: str, log_level: str, log_dir: str):
        """
        Initialize the logger.

        Args:
            name: Logger name
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_dir: Directory to store log files
        """
        self.name = name
        self.log_level = getattr(std_logging, log_level.upper(), std_logging.INFO)
        self.logger = std_logging.getLogger(name)
        self.logger.setLevel(self.log_level)
        self.log_dir = log_dir

        # More robust check to prevent duplicate handlers
        # Check if we already have our specific handlers by looking for our marker
        has_our_handlers = any(
            hasattr(handler, '_defection_detection_marker') 
            for handler in self.logger.handlers
        )
        
        if not has_our_handlers:
            self._setup_handlers()

    def _setup_handlers(self):
        """Set up console and file handlers."""
        # Create logs directory
        log_dir = Path(self.log_dir)
        log_dir.mkdir(exist_ok=True)

        # Console handler with formatting
        console_handler = std_logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.log_level)
        console_formatter = self._get_console_formatter()
        console_handler.setFormatter(console_formatter)

        # Main log file handler (with rotation)
        main_log_file = log_dir / "defection_detection.log"
        file_handler = std_logging.handlers.RotatingFileHandler(
            main_log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(self.log_level)
        file_formatter = self._get_file_formatter()
        file_handler.setFormatter(file_formatter)

        # Error log file handler (for errors and critical only)
        error_log_file = log_dir / "errors.log"
        error_handler = std_logging.handlers.RotatingFileHandler(
            error_log_file,
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=3,
            encoding="utf-8",
        )
        error_handler.setLevel(std_logging.ERROR)
        error_handler.setFormatter(file_formatter)

        # Alert log file handler (structured JSON for alerts)
        alert_log_file = log_dir / "alerts.json"
        alert_handler = std_logging.handlers.RotatingFileHandler(
            alert_log_file,
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=3,
            encoding="utf-8",
        )
        alert_handler.setLevel(std_logging.INFO)
        alert_handler.addFilter(AlertFilter())
        alert_formatter = self._get_json_formatter()
        alert_handler.setFormatter(alert_formatter)

        # Add handlers to logger
        self.logger.addHandler(console_handler)
        self.logger.addHandler(file_handler)
        self.logger.addHandler(error_handler)
        self.logger.addHandler(alert_handler)

        # Mark our handlers with a unique identifier to prevent duplicates
        for handler in [console_handler, file_handler, error_handler, alert_handler]:
            handler._defection_detection_marker = True

    def _get_console_formatter(self) -> std_logging.Formatter:
        """Get console formatter with colors."""
        return ColoredFormatter(
            fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    def _get_file_formatter(self) -> std_logging.Formatter:
        """Get file formatter."""
        return std_logging.Formatter(
            fmt="%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    def _get_json_formatter(self) -> std_logging.Formatter:
        """Get JSON formatter for structured logging."""
        return JsonFormatter()

    def get_logger(self) -> std_logging.Logger:
        """Get the configured logger instance."""
        return self.logger

    def log_watch_event(
        self,
        watch_uuid: str,
        url: str,
        event_type: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        """
        Log watch-specific events.

        Args:
            watch_uuid: Unique identifier for the watch
            url: URL being watched
            event_type: Type of event (check_start, check_complete, error, etc.)
            details: Additional event details
        """
        message = f"[{event_type}] Watch {watch_uuid} - {url}"
        if details:
            details_str = ", ".join(f"{k}: {v}" for k, v in details.items())
            message += f" - {details_str}"

        if event_type in ["error", "defaced"]:
            self.logger.error(message)
        elif event_type in ["warning", "changed"]:
            self.logger.warning(message)
        else:
            self.logger.info(message)

    def log_defacement_alert(
        self, watch_uuid: str, url: str, reasons: list, severity: str = "medium"
    ):
        """
        Log defacement alerts with structured data.

        Args:
            watch_uuid: Unique identifier for the watch
            url: URL that was defaced
            reasons: List of detection reasons
            severity: Alert severity level
        """
        alert_data = {
            "timestamp": datetime.now().isoformat(),
            "type": "defacement_alert",
            "watch_uuid": watch_uuid,
            "url": url,
            "reasons": reasons,
            "severity": severity,
        }

        # Log to main logger
        self.logger.critical(
            f"🚨 DEFACEMENT ALERT - {url} - Reasons: {', '.join(reasons)}"
        )

        # Log structured alert
        alert_logger = std_logging.getLogger("defection_detection.alerts")
        alert_logger.info(json.dumps(alert_data, indent=2))

    def log_system_metrics(self, metrics: Dict[str, Any]):
        """
        Log system metrics for monitoring.

        Args:
            metrics: Dictionary of system metrics
        """
        metrics_json = json.dumps(metrics, indent=2)
        self.logger.info(f"📊 System Metrics: {metrics_json}")

    def set_log_level(self, level: str):
        """Dynamically change log level."""
        new_level = getattr(std_logging, level.upper(), std_logging.INFO)
        self.logger.setLevel(new_level)
        for handler in self.logger.handlers:
            if isinstance(handler, std_logging.StreamHandler) and not isinstance(
                handler, std_logging.FileHandler
            ):
                handler.setLevel(new_level)


class AlertFilter(std_logging.Filter):
    """Filter to only allow alert-related messages."""

    def filter(self, record):
        """Filter log records."""
        # Check if this is an alert message
        return (
            hasattr(record, "alert")
            or "DEFACEMENT" in record.getMessage()
            or "ALERT" in record.getMessage()
            or record.levelno >= std_logging.ERROR
        )


class ColoredFormatter(std_logging.Formatter):
    """Console formatter with ANSI colors."""

    # ANSI color codes
    COLORS = {
        "DEBUG": "\033[36m",  # Cyan
        "INFO": "\033[32m",  # Green
        "WARNING": "\033[33m",  # Yellow
        "ERROR": "\033[31m",  # Red
        "CRITICAL": "\033[35m",  # Magenta
        "RESET": "\033[0m",  # Reset
    }

    def format(self, record):
        """Format the log record with colors."""
        if hasattr(record, "levelname"):
            color = self.COLORS.get(record.levelname, self.COLORS["RESET"])
            record.levelname = f"{color}{record.levelname}{self.COLORS['RESET']}"

        return super().format(record)


class JsonFormatter(std_logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record):
        """Format the log record as JSON."""
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        # Add extra fields
        for key, value in record.__dict__.items():
            if key not in [
                "name",
                "msg",
                "args",
                "levelname",
                "levelno",
                "pathname",
                "filename",
                "module",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
                "getMessage",
                "exc_info",
                "exc_text",
                "stack_info",
            ]:
                log_entry[key] = value

        return json.dumps(log_entry, default=str)

_global_loggers = {}

def get_detection_logger(name: str = "defection_detection") -> DefectionDetectionLogger:
    global _global_loggers
    config = get_config()

    if name not in _global_loggers:
        _global_loggers[name] = DefectionDetectionLogger(
            name, config.LOG_LEVEL, config.LOG_DIR
        )

    return _global_loggers[name]

def _get_logger_obj(name: str = "defection_detection") -> DefectionDetectionLogger:
    """Legacy function - use get_defection_logger instead."""
    return get_detection_logger(name)

def get_logger(name: str) -> std_logging.Logger:
    return _get_logger_obj(name).get_logger()


def setup_logging(log_level: str, log_dir: str):
    """
    Set up global logging configuration.

    Args:
        log_level: Logging level
        log_dir: Custom log directory
    """
    # Set up root logger
    std_logging.basicConfig(
        level=getattr(std_logging, log_level.upper(), std_logging.INFO),
        format="%(asctime)s - %(name)s - %(filename)s:%(lineno)d  - %(levelname)s - %(message)s",
        handlers=[std_logging.StreamHandler(sys.stdout)],
    )

    # Use the global cache to create the main logger
    global _global_loggers
    _global_loggers["defection_detection"] = DefectionDetectionLogger(
        "defection_detection", log_level, log_dir
    )


def log_defacement_alert(
    watch_uuid: str, url: str, reasons: list, severity: str = "medium"
):
    logger_obj = _get_logger_obj("defection_detection")
    logger_obj.log_defacement_alert(watch_uuid, url, reasons, severity)

def log_watch_event(
    watch_uuid: str, url: str, event_type: str, details: Optional[Dict[str, Any]] = None
):
    logger_obj = _get_logger_obj("defection_detection")
    logger_obj.log_watch_event(watch_uuid, url, event_type, details)
