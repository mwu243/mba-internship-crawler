"""Centralized logging configuration for MBA Internship Crawler.

Security considerations:
- Sanitizes sensitive data from log messages
- Restricts log file permissions to owner-only
- Separates debug logs from production logs
"""

import logging
import os
import re
from logging.handlers import RotatingFileHandler

# Patterns for sensitive data that should be redacted
SENSITIVE_PATTERNS = [
    (re.compile(r'password["\']?\s*[:=]\s*["\']?[^"\'}\s]+', re.I), 'password=***REDACTED***'),
    (re.compile(r'api[_-]?key["\']?\s*[:=]\s*["\']?[^"\'}\s]+', re.I), 'api_key=***REDACTED***'),
    (re.compile(r'token["\']?\s*[:=]\s*["\']?[^"\'}\s]+', re.I), 'token=***REDACTED***'),
    (re.compile(r'secret["\']?\s*[:=]\s*["\']?[^"\'}\s]+', re.I), 'secret=***REDACTED***'),
    (re.compile(r'smtp_pass["\']?\s*[:=]\s*["\']?[^"\'}\s]+', re.I), 'smtp_pass=***REDACTED***'),
    (re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'), '***EMAIL***'),
]


class SanitizingFormatter(logging.Formatter):
    """Formatter that redacts sensitive information from log messages."""

    def format(self, record):
        message = super().format(record)
        for pattern, replacement in SENSITIVE_PATTERNS:
            message = pattern.sub(replacement, message)
        return message


def setup_logging(
    name: str = "mba_crawler",
    log_dir: str | None = None,
    level: int = logging.INFO,
    console: bool = True,
) -> logging.Logger:
    """
    Configure and return a logger with secure defaults.

    Args:
        name: Logger name
        log_dir: Directory for log files (default: ./data/logs)
        level: Logging level
        console: Whether to also log to console

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)

    # Avoid duplicate handlers if called multiple times
    if logger.handlers:
        return logger

    logger.setLevel(level)

    # Sanitizing formatter
    formatter = SanitizingFormatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Console handler
    if console:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # File handler with rotation
    if log_dir is None:
        log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "logs")

    os.makedirs(log_dir, exist_ok=True)

    # Set restrictive permissions on log directory (owner only)
    try:
        os.chmod(log_dir, 0o700)
    except OSError:
        pass  # May fail on some systems

    log_file = os.path.join(log_dir, f"{name}.log")

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding='utf-8'
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # Set restrictive permissions on log file (owner only)
    try:
        os.chmod(log_file, 0o600)
    except OSError:
        pass

    return logger


def get_logger(name: str = "mba_crawler") -> logging.Logger:
    """Get an existing logger or create one with default settings."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        return setup_logging(name)
    return logger


def sanitize_error(error: Exception) -> str:
    """
    Sanitize an exception message to remove sensitive information.

    Use this when logging errors that might contain credentials,
    file paths, or other sensitive data.
    """
    message = str(error)

    # Remove file paths that might reveal system structure
    message = re.sub(r'/Users/[^/\s]+', '/Users/***', message)
    message = re.sub(r'/home/[^/\s]+', '/home/***', message)

    # Apply sensitive patterns
    for pattern, replacement in SENSITIVE_PATTERNS:
        message = pattern.sub(replacement, message)

    # Truncate very long messages
    if len(message) > 500:
        message = message[:500] + "... [truncated]"

    return message
