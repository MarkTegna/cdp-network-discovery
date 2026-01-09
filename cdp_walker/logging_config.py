"""
Logging configuration for CDP Network Discovery Tool

Provides console and optional file-based logging with credential filtering,
enhanced error handling, and structured logging capabilities.

Author: Mark Oldham
"""

import logging
import sys
from typing import Optional, Dict, Any
import re
from datetime import datetime
from pathlib import Path
import traceback
import json

from .version import get_version_info


class StructuredFormatter(logging.Formatter):
    """Enhanced formatter that provides structured logging with context."""
    
    def __init__(self, include_context: bool = True):
        """Initialize structured formatter.
        
        Args:
            include_context: Whether to include additional context in log messages
        """
        super().__init__()
        self.include_context = include_context
        
    def format(self, record):
        """Format log record with structured information."""
        # Basic message formatting
        timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S')
        
        # Build structured log entry
        log_entry = {
            'timestamp': timestamp,
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage()
        }
        
        # Add context if enabled
        if self.include_context:
            if hasattr(record, 'funcName'):
                log_entry['function'] = record.funcName
            if hasattr(record, 'lineno'):
                log_entry['line'] = record.lineno
            if hasattr(record, 'pathname'):
                log_entry['file'] = Path(record.pathname).name
        
        # Add exception information if present
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': traceback.format_exception(*record.exc_info)
            }
        
        # Add custom fields if present
        for key, value in record.__dict__.items():
            if key.startswith('custom_'):
                log_entry[key[7:]] = value  # Remove 'custom_' prefix
        
        # Format for console (human readable)
        if not getattr(record, 'structured_output', False):
            base_msg = f"{timestamp} - {record.levelname} - {record.getMessage()}"
            if self.include_context and hasattr(record, 'funcName'):
                base_msg += f" [{record.funcName}:{record.lineno}]"
            return base_msg
        
        # Format for file (JSON structured)
        return json.dumps(log_entry, default=str, ensure_ascii=False)


class ErrorTracker:
    """Tracks and categorizes errors for analysis and reporting."""
    
    def __init__(self):
        """Initialize error tracker."""
        self.errors: Dict[str, Dict[str, Any]] = {}
        self.error_counts: Dict[str, int] = {}
        
    def track_error(self, error_type: str, error_message: str, context: Dict[str, Any] = None):
        """Track an error occurrence.
        
        Args:
            error_type: Category of error (e.g., 'connection', 'authentication', 'parsing')
            error_message: Specific error message
            context: Additional context information
        """
        error_key = f"{error_type}:{error_message}"
        
        if error_key not in self.errors:
            self.errors[error_key] = {
                'type': error_type,
                'message': error_message,
                'first_seen': datetime.now(),
                'count': 0,
                'contexts': []
            }
        
        self.errors[error_key]['count'] += 1
        self.errors[error_key]['last_seen'] = datetime.now()
        
        if context:
            self.errors[error_key]['contexts'].append({
                'timestamp': datetime.now(),
                'context': context
            })
        
        # Update error type counts
        self.error_counts[error_type] = self.error_counts.get(error_type, 0) + 1
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of tracked errors.
        
        Returns:
            Dictionary containing error statistics and summaries
        """
        return {
            'total_errors': sum(self.error_counts.values()),
            'error_types': dict(self.error_counts),
            'top_errors': sorted(
                [(key, data['count']) for key, data in self.errors.items()],
                key=lambda x: x[1],
                reverse=True
            )[:10]
        }
    
    def clear_errors(self):
        """Clear all tracked errors."""
        self.errors.clear()
        self.error_counts.clear()


# Global error tracker instance
_global_error_tracker = None


def get_error_tracker() -> ErrorTracker:
    """Get the global error tracker instance."""
    global _global_error_tracker
    if _global_error_tracker is None:
        _global_error_tracker = ErrorTracker()
    return _global_error_tracker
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


def setup_logging(console_level: str = "INFO", log_file: Optional[str] = None, 
                 structured_logging: bool = False) -> None:
    """
    Set up enhanced logging configuration for the CDP Walker.
    
    Args:
        console_level: Logging level for console output (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional path to log file for file-based logging
        structured_logging: Enable structured JSON logging for file output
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
    
    # Console handler with enhanced formatting
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, console_level.upper()))
    console_handler.addFilter(credential_filter)
    
    # Console formatter (human readable)
    console_formatter = StructuredFormatter(include_context=False)
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File handler (if specified)
    if log_file:
        try:
            file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            file_handler.addFilter(credential_filter)
            
            # File formatter (structured if requested)
            if structured_logging:
                file_formatter = StructuredFormatter(include_context=True)
                # Mark records for structured output
                class StructuredFilter(logging.Filter):
                    def filter(self, record):
                        record.structured_output = True
                        return True
                file_handler.addFilter(StructuredFilter())
            else:
                file_formatter = StructuredFormatter(include_context=True)
            
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)
            
            logger.info(f"File logging enabled: {log_file}")
            if structured_logging:
                logger.info("Structured JSON logging enabled for file output")
        except Exception as e:
            logger.warning(f"Failed to set up file logging: {e}")
    
    # Log application startup information
    version_info = get_version_info()
    logger.info(f"CDP Network Discovery Tool v{version_info['version']} starting")
    logger.info(f"Build Date: {version_info['build_date']}")


def log_error_with_context(logger: logging.Logger, error_type: str, message: str, 
                          exception: Exception = None, context: Dict[str, Any] = None):
    """Log an error with enhanced context and tracking.
    
    Args:
        logger: Logger instance to use
        error_type: Category of error for tracking
        message: Error message
        exception: Optional exception object
        context: Additional context information
    """
    # Track the error
    error_tracker = get_error_tracker()
    error_tracker.track_error(error_type, message, context)
    
    # Create log record with custom fields
    extra = {}
    if context:
        for key, value in context.items():
            extra[f'custom_{key}'] = value
    
    # Log the error
    if exception:
        logger.error(f"{message}: {str(exception)}", exc_info=exception, extra=extra)
    else:
        logger.error(message, extra=extra)


def log_performance_metric(logger: logging.Logger, operation: str, duration: float, 
                          context: Dict[str, Any] = None):
    """Log performance metrics for operations.
    
    Args:
        logger: Logger instance to use
        operation: Name of the operation
        duration: Duration in seconds
        context: Additional context information
    """
    extra = {
        'custom_operation': operation,
        'custom_duration_seconds': duration,
        'custom_metric_type': 'performance'
    }
    
    if context:
        for key, value in context.items():
            extra[f'custom_{key}'] = value
    
    logger.info(f"Performance: {operation} completed in {duration:.2f}s", extra=extra)


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for the specified module."""
    return logging.getLogger(name)