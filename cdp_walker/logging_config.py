"""
Logging configuration for CDP Network Discovery Tool

Provides console and optional file-based logging with credential filtering.
Author: Mark Oldham
"""

import logging
import sys
from typing import Optional
import re
from datetime import datetime
from pathlib import Path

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
        # Store actual credential values to filter
        self.credential_values = set()
    
    def add_credential_value(self, value: str) -> None:
        """Add a credential value to be filtered from log output."""
        if value and len(value.strip()) > 0:
            self.credential_values.add(value.strip())
    
    def remove_credential_value(self, value: str) -> None:
        """Remove a credential value from filtering."""
        if value and value.strip() in self.credential_values:
            self.credential_values.discard(value.strip())
    
    def clear_credential_values(self) -> None:
        """Clear all stored credential values."""
        self.credential_values.clear()
    
    def filter(self, record):
        """Filter out log records containing credential information."""
        message = record.getMessage()
        
        # First check for pattern-based credentials
        for pattern in self.credential_patterns:
            if pattern.search(message):
                record.msg = "[CREDENTIAL FILTERED]"
                record.args = ()
                return True
        
        # Then check for actual credential values
        for credential_value in self.credential_values:
            if credential_value and len(credential_value) > 3:  # Skip very short values
                if credential_value in message:
                    record.msg = "[CREDENTIAL FILTERED]"
                    record.args = ()
                    return True
        
        return True


def generate_log_filename(seed_device: str, output_dir: str = "./reports") -> str:
    """
    Generate a log filename using the same naming convention as Excel files.
    
    Args:
        seed_device: The seed device name/IP for the discovery session
        output_dir: Output directory for the log file
        
    Returns:
        Full path to the log file
    """
    # Generate timestamp in same format as Excel files
    timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
    
    # Clean seed device name for filename (same logic as Excel exporter)
    clean_seed = _clean_filename(seed_device)
    
    # Generate log filename
    filename = f"cdp_walk_{clean_seed}_{timestamp}.log"
    
    # Ensure output directory exists
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    return str(output_path / filename)


def _clean_filename(filename: str) -> str:
    """
    Clean a filename by removing invalid characters.
    Same logic as used in Excel exporter.
    
    Args:
        filename: Original filename
        
    Returns:
        Cleaned filename safe for filesystem use
    """
    if not filename:
        return "unknown"
    
    # Replace invalid characters with underscores
    invalid_chars = '<>:"/\\|?*'
    clean_name = filename
    for char in invalid_chars:
        clean_name = clean_name.replace(char, '_')
    
    # Remove multiple consecutive underscores
    while '__' in clean_name:
        clean_name = clean_name.replace('__', '_')
    
    # Remove leading/trailing underscores and dots
    clean_name = clean_name.strip('_.')
    
    # Ensure we have something
    if not clean_name:
        clean_name = "unknown"
    
    return clean_name


# Global credential filter instance
_global_credential_filter = None


def get_credential_filter() -> CredentialFilter:
    """Get the global credential filter instance."""
    global _global_credential_filter
    if _global_credential_filter is None:
        _global_credential_filter = CredentialFilter()
    return _global_credential_filter


def setup_logging(console_level: str = "INFO", log_file: Optional[str] = None) -> None:
    """
    Set up logging configuration for the CDP Walker.
    
    Args:
        console_level: Logging level for console output (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional path to log file for file-based logging
    """
    global _global_credential_filter
    
    # Create root logger
    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG)
    
    # Clear any existing handlers
    logger.handlers.clear()
    
    # Create or reuse global credential filter
    if _global_credential_filter is None:
        _global_credential_filter = CredentialFilter()
    credential_filter = _global_credential_filter
    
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