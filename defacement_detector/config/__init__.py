"""Configuration module for defacement detection system.

This module provides centralized configuration management for all components
of the defacement detection system, supporting different environments and
configuration validation.

Example:
    from config import get_config

    config = get_config()
    workers_count = config.NUM_WORKERS
    log_level = config.LOG_LEVEL
"""

import os
from typing import List, Dict


class Config:
    """Base configuration class with default values.

    All configuration parameters are defined here with sensible defaults.
    Environment variables can override these values.
    """

    # Application settings
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "5000"))
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    NUM_WORKERS: int = int(os.getenv("NUM_WORKERS", "2"))

    # Data storage paths
    DATA_PATH: str = os.getenv("DATA_PATH", "datastore/data")
    WATCH_FILE: str = os.path.join(DATA_PATH, "watches.json")
    HISTORY_PATH: str = os.path.join(DATA_PATH, "history")

    # Logging configuration
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR: str = os.getenv("LOG_DIR", "logs")

    # Log file rotation settings
    LOG_FILE_MAX_SIZE: int = 10 * 1024 * 1024  # 10MB
    LOG_BACKUP_COUNT: int = 5
    ERROR_LOG_MAX_SIZE: int = 5 * 1024 * 1024  # 5MB
    ERROR_LOG_BACKUP_COUNT: int = 3
    ALERT_LOG_MAX_SIZE: int = 5 * 1024 * 1024  # 5MB
    ALERT_LOG_BACKUP_COUNT: int = 3

    # Content fetching configuration
    CONTENT_FETCH_TIMEOUT: int = int(os.getenv("CONTENT_FETCH_TIMEOUT", "30"))
    PAGE_LOAD_DELAY: int = int(os.getenv("PAGE_LOAD_DELAY", "2"))
    SCHEDULER_POLL_INTERVAL: int = int(os.getenv("SCHEDULER_POLL_INTERVAL", "60"))
    WORKER_QUEUE_TIMEOUT: int = int(os.getenv("WORKER_QUEUE_TIMEOUT", "60"))
    WORKER_JOIN_TIMEOUT: int = int(os.getenv("WORKER_JOIN_TIMEOUT", "5"))

    # Browser service URLs
    PLAYWRIGHT_DRIVER_URL: str = os.getenv("PLAYWRIGHT_DRIVER_URL", "")
    WEBDRIVER_URL: str = os.getenv("WEBDRIVER_URL", "")

    # Browser configuration
    VIEWPORT_WIDTH: int = int(os.getenv("VIEWPORT_WIDTH", "1920"))
    VIEWPORT_HEIGHT: int = int(os.getenv("VIEWPORT_HEIGHT", "1080"))

    # Crawler configuration
    CRAWLER_MAX_PAGES: int = int(os.getenv("CRAWLER_MAX_PAGES", "1000"))
    CRAWLER_USER_AGENT: str = os.getenv(
        "CRAWLER_USER_AGENT", "DefacementDetectionCrawler/1.0"
    )

    @property
    def CHROME_OPTIONS(self) -> List[str]:
        """Chrome browser options for Selenium."""
        return [
            "--headless",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--window-size={self.VIEWPORT_WIDTH},{self.VIEWPORT_HEIGHT}",
        ]

    @property
    def VIEWPORT(self) -> Dict[str, int]:
        """Browser viewport configuration."""
        return {"width": self.VIEWPORT_WIDTH, "height": self.VIEWPORT_HEIGHT}

    HTML_STRUCTURE_REDUCTION_THRESHOLD: float = float(
        os.getenv("HTML_STRUCTURE_REDUCTION_THRESHOLD", "0.3")
    )
    DARK_IMAGE_THRESHOLD: int = int(os.getenv("DARK_IMAGE_THRESHOLD", "50"))
    BRIGHT_IMAGE_THRESHOLD: int = int(os.getenv("BRIGHT_IMAGE_THRESHOLD", "200"))
    COLOR_DIVERSITY_THRESHOLD: float = float(
        os.getenv("COLOR_DIVERSITY_THRESHOLD", "0.01")
    )

    # Change severity thresholds
    SEVERITY_CRITICAL_THRESHOLD: float = float(
        os.getenv("SEVERITY_CRITICAL_THRESHOLD", "80")
    )
    SEVERITY_HIGH_THRESHOLD: float = float(os.getenv("SEVERITY_HIGH_THRESHOLD", "50"))
    SEVERITY_MEDIUM_THRESHOLD: float = float(
        os.getenv("SEVERITY_MEDIUM_THRESHOLD", "20")
    )

    # Defacement detection keywords and patterns
    DEFACEMENT_KEYWORDS: List[str] = [
        "hacked by",
        "defaced",
        "pwned",
        "owned by",
        "hacked by",
        "defaced by",
        "pwned by",
        "security is weak",
        "your site has been hacked",
        "your website has been hacked",
        "this site has been hacked",
        "website hacked",
        "site hacked",
        "hackeado",
        "piraté",
        "defacement",
        "cyber attack",
        "cyber",
        "security",
        "vulnerability",
        "exploit",
        "shell",
        "backdoor",
        "injection",
        "xss",
        "sql injection",
        "you have been",
        "your site is",
        "your security",
        "all your base",
        "mess with the best",
        "game bài",
        "bắn cá",
        "nổ hủ",
        "bet88",
        "casino",
        "jackpot",
        "uy tín",
        "xổ số",
        "đá gà",
        # Vietnamese gambling keywords
        "game bài",
        "bài cào",
        "xì dách",
        "xì dzach",
        "blackjack",
        "poker",
        "bacarat",
        "baccarat",
        "rồng hổ",
        "tài xỉu",
        "xóc đĩa",
        "chẵn lẻ",
        "3d",
        "4d",
        "lô đề",
        "lô tô",
        "cờ bạc",
        "đánh bạc",
        "cược",
        "cá cược",
        "nhà cái",
        "nhà cái uy tín",
        "đăng ký",
        "đăng nhập",
        "thể thao",
        "kèo",
        "tỷ lệ",
        "bắt bài",
        "bắt bài tại",
        "casino trực tuyến",
        "live casino",
        "slot game",
        "quay hũ",
        "nổ hũ",
        "free spin",
        "tiền cược",
        "đổi thưởng",
        "đổi xu",
        "đổi tiền",
        "vietlott",
        "mega 6/45",
        "max 4d",
        "power 6/55",
        "keno",
        "number game",
        "thùng phá sảnh",
        "sảnh rồng",
        "game slot",
        # Vietnamese adult content keywords
        "sex",
        "sex chat",
        "web phết",
        "phệt",
        "phết",
        "gái gọi",
        "trai bao",
        "massage",
        "mát xa",
        "karaoke",
        "bồ nhí",
        "gái nhảy",
        "bán hoa",
        "hái hoa",
        "kiếm gái",
        "kiếm trai",
        "đi khách",
        "người lớn",
        "18+",
        "vú",
        "địt",
        "đụ",
        "cặc",
        "cứt",
        "địt mẹ",
        "địt cụ",
        "đụ mẹ",
        "đụ cụ",
        "phò",
        "gái làng chơi",
        "hooker",
        "bóng kín",
        "bóng lộn",
        "bóng",
        "đi khách",
        "xàm",
        "lồn",
        "cứt",
        "đụ",
        "cặc",
        "vú",
        "bướm",
        "gái xinh",
        "em gái",
        "thiếu nữ",
        "gái tân",
        "vú to",
        "mông to",
        "chim to",
        "hentai",
        "jav",
        "japanese",
        "korean",
        "vietnamese",
        "sex tape",
        "nude",
        "naked",
        "tits",
        "boobs",
        "ass",
        "pussy",
        "cock",
        "cum",
        "horny",
        "fuck",
        "sex",
        "porn",
        "porno",
        "erotic",
        "erotic story",
        "sex story",
        "love story",
        "yêu",
        "cưới",
        "dục",
        "dâm",
        "khiêu dâm",
        "khiêu khích",
        "quần chip",
        "áo lót",
        "áo ngực",
        "quần lót",
    ]

    # Additional detection patterns and phrases for comprehensive coverage
    DEFACEMENT_PHRASES: List[str] = [
        "your site has been hacked",
        "you have been hacked",
        "security is weak",
        "owned by",
        "hacked by",
        "defaced by",
        # Vietnamese defacement phrases
        "bị cướp quyền",
        "bị tấn công",
        "bị phá hoại",
        "bị xâm nhập",
        "đã bị chiếm quyền",
        "đã bị thay đổi",
        "đây là trang web cược",
        "đây là trang cờ bạc",
        "trang web đánh bạc",
        "game bài uy tín",
        "nhà cái số 1",
        "cược siêu nhanh",
        "tỷ lệ hấp dẫn",
    ]

    # Additional detection patterns and phrases for comprehensive coverage
    DEFACEMENT_PHRASES: List[str] = [
        "your site has been hacked",
        "you have been hacked",
        "security is weak",
        "owned by",
        "hacked by",
        "defaced by",
    ]

    SUSPICIOUS_SCRIPTS: List[str] = [
        "document.title",
        "document.body.innerHTML",
        "eval(",
        "setTimeout(",
        "alert(",
        "confirm(",
        "prompt(",
    ]

    # Common HTML elements to check for removal
    COMMON_HTML_ELEMENTS: List[str] = [
        "<nav",
        "<header",
        "<footer",
        "<main",
        "<section",
    ]

    SUSPICIOUS_PATTERNS: List[str] = [
        r"<script[^>]*eval\s*\(",
        r"<script[^>]*setTimeout\s*\(",
        r"<script[^>]*document\.write\s*\(",
        r'<iframe[^>]*style\s*=\s*["\'][^"\']*display\s*:\s*none',
        r'<div[^>]*style\s*=\s*["\'][^"\']*display\s*:\s*none',
        r"<script[^>]*innerHTML\s*=",
        r"<script[^>]*outerHTML\s*=",
        r"document\.body\.innerHTML",
        r"document\.documentElement\.innerHTML",
        r"location\.href\s*=",
        r"window\.location\s*=",
        # Vietnamese gambling patterns
        r"game[-_\s]*bài",  # Matches game-bài, game bài, game_bài
        r"cược[-_\s]*trực[-_\s]*tuyến",
        r"nhà[-_\s]*cái[-_\s]*uy[-_\s]*tín",
        r"casino[-_\s]*trực[-_\s]*tuyến",
        r"live[-_\s]*casino",
        r"xì[-_\s]*dách",  # Matches xì dách, xì_dách, xì-dách
        r"xì[-_\s]*dzach",
        r"tài[-_\s]*xỉu",
        r"xóc[-_\s]*đĩa",
        r"nổ[-_\s]*hũ",
        r"quay[-_\s]*hũ",
        r"lô[-_\s]*đề",
        r"vietlott|mega[-_\s]*6/45|max[-_\s]*4d|power[-_\s]*6/55",
        # Vietnamese adult content patterns
        r"gái[-_\s]*gọi",
        r"trai[-_\s]*bao",
        r"massage[-_\s]*dục",
        r"18\+[-_\s]*content",
        r"sex[-_\s]*chat",
        r"web[-_\s]*phết",
        r"gái[-_\s]*xinh[-_\s]*online",
        # Image patterns for adult content
        r"<img[^>]*src[^>]*(?:nude|porn|sex|adult|boobs|ass|pussy|cock)[^>]*>",
        r"<a[^>]*href[^>]*(?:porn|sex|adult|casino|bet|gambling)[^>]*>",
    ]

    # Email alert configuration
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")

    @property
    def ALERT_RECIPIENTS(self) -> List[str]:
        """Parse alert recipients from environment variable."""
        recipients = os.getenv("ALERT_RECIPIENTS", "")
        return [email.strip() for email in recipients.split(",") if email.strip()]

    ALERT_LOG_FILE: str = os.getenv("ALERT_LOG_FILE", "alerts.log")

    # Web UI configuration
    MIN_INTERVAL_SECONDS: int = int(os.getenv("MIN_INTERVAL_SECONDS", "60"))
    DEFAULT_INTERVAL_SECONDS: int = int(os.getenv("DEFAULT_INTERVAL_SECONDS", "3600"))
    DEFAULT_FETCH_METHOD: str = os.getenv("DEFAULT_FETCH_METHOD", "playwright")

    # Watch statuses
    STATUSES: Dict[str, str] = {
        "NEW": "new",
        "CHECKING": "checking",
        "NORMAL": "normal",
        "CHANGED": "changed",
        "DEFACED": "defaced",
    }

    # Severity levels
    SEVERITY_LEVELS: Dict[str, str] = {
        "CRITICAL": "critical",
        "HIGH": "high",
        "MEDIUM": "medium",
        "LOW": "low",
        "INFO": "info",
    }

    # Event types for logging
    EVENT_TYPES: Dict[str, str] = {
        "CHECK_START": "check_start",
        "CHECK_COMPLETE": "check_complete",
        "ERROR": "error",
        "DEFACED": "defaced",
        "RECOVERED": "recovered",
    }

    # Diff calculation settings
    DIFF_WRAP_COLUMN: int = int(os.getenv("DIFF_WRAP_COLUMN", "80"))
    DIFF_CONTEXT_LINES: int = int(os.getenv("DIFF_CONTEXT_LINES", "3"))

    def validate(self) -> List[str]:
        """Validate configuration and return list of errors.

        Returns:
            List of validation error messages. Empty list means configuration is valid.
        """
        errors = []

        # Validate numeric values
        if self.PORT < 1 or self.PORT > 65535:
            errors.append("PORT must be between 1 and 65535")

        if self.NUM_WORKERS < 1:
            errors.append("NUM_WORKERS must be at least 1")

        if self.CONTENT_FETCH_TIMEOUT < 1:
            errors.append("CONTENT_FETCH_TIMEOUT must be at least 1 second")

        if self.SCHEDULER_POLL_INTERVAL < 1:
            errors.append("SCHEDULER_POLL_INTERVAL must be at least 1 second")

        # Validate threshold values
        if not 0 <= self.CAPITALIZATION_THRESHOLD <= 1:
            errors.append("CAPITALIZATION_THRESHOLD must be between 0 and 1")

        if not 0 <= self.HTML_STRUCTURE_REDUCTION_THRESHOLD <= 1:
            errors.append("HTML_STRUCTURE_REDUCTION_THRESHOLD must be between 0 and 1")

        if not 0 <= self.COLOR_DIVERSITY_THRESHOLD <= 1:
            errors.append("COLOR_DIVERSITY_THRESHOLD must be between 0 and 1")

        # Validate severity thresholds
        if not (
            0 <= self.SEVERITY_CRITICAL_THRESHOLD <= 100
            and 0 <= self.SEVERITY_HIGH_THRESHOLD <= 100
            and 0 <= self.SEVERITY_MEDIUM_THRESHOLD <= 100
        ):
            errors.append("Severity thresholds must be between 0 and 100")

        if not (
            self.SEVERITY_CRITICAL_THRESHOLD > self.SEVERITY_HIGH_THRESHOLD
            and self.SEVERITY_HIGH_THRESHOLD > self.SEVERITY_MEDIUM_THRESHOLD
        ):
            errors.append(
                "Severity thresholds must be in descending order: critical > high > medium"
            )

        # Validate fetch method
        if self.DEFAULT_FETCH_METHOD not in ["playwright", "selenium"]:
            errors.append("DEFAULT_FETCH_METHOD must be 'playwright' or 'selenium'")

        # Validate log level
        valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.LOG_LEVEL not in valid_log_levels:
            errors.append(f"LOG_LEVEL must be one of: {', '.join(valid_log_levels)}")

        # Validate data path
        if not self.DATA_PATH:
            errors.append("DATA_PATH cannot be empty")

        return errors

    def __repr__(self) -> str:
        """Return string representation of configuration."""
        return f"<Config: {self.__class__.__name__}>"


class DevelopmentConfig(Config):
    """Development environment configuration."""

    DEBUG: bool = True
    LOG_LEVEL: str = "DEBUG"
    NUM_WORKERS: int = 1

    # More relaxed thresholds for development
    CAPITALIZATION_THRESHOLD: float = 0.15
    HTML_STRUCTURE_REDUCTION_THRESHOLD: float = 0.4


class TestingConfig(Config):
    """Testing environment configuration."""

    DEBUG: bool = True
    LOG_LEVEL: str = "DEBUG"
    NUM_WORKERS: int = 1

    # Faster intervals for testing
    SCHEDULER_POLL_INTERVAL: int = 5
    CONTENT_FETCH_TIMEOUT: int = 10
    DEFAULT_INTERVAL_SECONDS: int = 30

    # In-memory paths for testing (would need to be handled by test framework)
    DATA_PATH: str = "/tmp/test_data"
    LOG_DIR: str = "/tmp/test_logs"


class ProductionConfig(Config):
    """Production environment configuration."""

    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    NUM_WORKERS: int = 4

    # More conservative thresholds for production
    CAPITALIZATION_THRESHOLD: float = 0.08
    HTML_STRUCTURE_REDUCTION_THRESHOLD: float = 0.25


# Environment to configuration mapping
_CONFIG_MAP: Dict[str, type] = {
    "development": DevelopmentConfig,
    "dev": DevelopmentConfig,
    "testing": TestingConfig,
    "test": TestingConfig,
    "production": ProductionConfig,
    "prod": ProductionConfig,
}


def get_config(env: str = None) -> Config:
    """Get configuration class for specified environment.

    Args:
        env: Environment name ('development', 'testing', 'production').
              If None, uses FLASK_ENV or falls back to 'development'.

    Returns:
        Configuration instance for the specified environment.

    Raises:
        ValueError: If environment is not recognized.
    """
    if env is None:
        env = os.getenv("FLASK_ENV", "development").lower()

    if env not in _CONFIG_MAP:
        available = ", ".join(_CONFIG_MAP.keys())
        raise ValueError(f"Unknown environment '{env}'. Available: {available}")

    config_class = _CONFIG_MAP[env]
    config = config_class()

    # Validate configuration
    errors = config.validate()
    if errors:
        error_msg = "Configuration validation failed:\n" + "\n".join(
            f"  - {error}" for error in errors
        )
        raise ValueError(error_msg)

    return config


# Create default configuration instance
config = get_config()
