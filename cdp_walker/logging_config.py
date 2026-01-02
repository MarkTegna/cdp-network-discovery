"""
Logging configuration for CDP Network Discovery Tool

Provides console and optional file-based logging with credential filtering.
Author: Mark Oldham
"""

import logging
import sys
from typing import Optional
import re

from .version import get_version_info


class CredentialFilter(logging.Filter):
    """Filter to prevent credentials from appearing in log output."""
    
    def __init__(self):
        super().__init__()
        # Patterns to detect potential credentials
        self.credential_patterns = [
            re.compile(r'password["\s]*[:=]["\s]*\S+', re.IGNORECASE),
            re.compile(r'passwd["\s]*[:=]["\s]*\S+', re.IGNORECASE),
            re.compile(r'secret["\s]*[:=]["\s]*\S+', re.IGNORECASE),
            re.compile(r'key["\s]*[:=]["\s]*\S+', re.IGNORECASE),
        ]
    
    def filter(self, record):
        """Filter out log records containing credential information."""
        message = record.getMessage()
        for pattern in self.credential_patterns:
            if pattern.search(message):
                record.msg = "[CREDENTIAL FILTERED]"
                record.args = ()
                break
        return True


def setup_logging(console_level: str = "INFO", log_file: Optional[str] = None) -> None:
    """
    Set up logging configuration for the CDP Walker.
    
    Args:
        console_level: Logging level for console output (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional path to log file for file-based logging
    """
    # Create root logger
    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG)
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # Create credential filter
    credential_filter = CredentialFilter()
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, console_level.upper()))
    console_handler.addFilter(credential_filter)
    
    # Console formatter
    console_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File handler (if specified)
    if log_file:
        try:
            file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            file_handler.addFilter(credential_filter)
            
            # File formatter (more detailed)
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)
            
            logger.info(f"File logging enabled: {log_file}")
        except Exception as e:
            logger.warning(f"Failed to set up file logging: {e}")


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for the specified module."""
    return logging.getLogger(name)