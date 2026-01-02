"""
Unit tests for logging configuration functionality.

Tests console output, file logging, credential filtering, log levels and message formatting.
Requirements: 8.1, 8.2

Author: Mark Oldham
"""

import unittest
import logging
import tempfile
import os
import sys
from io import StringIO
from unittest.mock import patch, Mock

from cdp_walker.logging_config import setup_logging, get_logger, CredentialFilter


class TestCredentialFilter(unittest.TestCase):
    """Test credential filtering functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.filter = CredentialFilter()
        
    def test_filter_password_patterns(self):
        """Test filtering of password patterns in log messages."""
        # Requirements: 8.2 - Credentials never appear in log output
        test_cases = [
            "password=secret123",
            "password: secret123", 
            "password = secret123",
            'password="secret123"',
            "Password: secret123",
            "PASSWORD=secret123"
        ]
        
        for message in test_cases:
            record = logging.LogRecord(
                name="test", level=logging.INFO, pathname="", lineno=0,
                msg=message, args=(), exc_info=None
            )
            
            # Filter should return True but modify the message
            self.assertTrue(self.filter.filter(record))
            self.assertEqual(record.msg, "[CREDENTIAL FILTERED]")
            self.assertEqual(record.args, ())
    
    def test_filter_other_credential_patterns(self):
        """Test filtering of various credential patterns."""
        # Requirements: 8.2 - Credentials never appear in log output
        test_cases = [
            "passwd=mypassword",
            "secret: topsecret",
            "key=privatekey123",
            "Secret = confidential"
        ]
        
        for message in test_cases:
            record = logging.LogRecord(
                name="test", level=logging.INFO, pathname="", lineno=0,
                msg=message, args=(), exc_info=None
            )
            
            self.assertTrue(self.filter.filter(record))
            self.assertEqual(record.msg, "[CREDENTIAL FILTERED]")
    
    def test_filter_allows_safe_messages(self):
        """Test that non-credential messages pass through unchanged."""
        # Requirements: 8.2 - Only credentials are filtered
        safe_messages = [
            "Connected to device successfully",
            "CDP neighbors discovered: 3",
            "Processing device at depth 2",
            "Excel export completed",
            "Authentication successful"
        ]
        
        for message in safe_messages:
            record = logging.LogRecord(
                name="test", level=logging.INFO, pathname="", lineno=0,
                msg=message, args=(), exc_info=None
            )
            original_msg = record.msg
            
            self.assertTrue(self.filter.filter(record))
            self.assertEqual(record.msg, original_msg)


class TestLoggingSetup(unittest.TestCase):
    """Test logging setup and configuration."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Clear any existing handlers
        logging.getLogger().handlers.clear()
        
    def tearDown(self):
        """Clean up after tests."""
        # Clear handlers after each test
        logging.getLogger().handlers.clear()
    
    def test_console_logging_setup(self):
        """Test console logging configuration."""
        # Requirements: 8.1 - INFO level messages to console
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            setup_logging(console_level="INFO")
            
            logger = get_logger("test")
            logger.info("Test info message")
            logger.debug("Test debug message")  # Should not appear
            logger.warning("Test warning message")
            
            output = mock_stdout.getvalue()
            self.assertIn("Test info message", output)
            self.assertNotIn("Test debug message", output)  # DEBUG below INFO
            self.assertIn("Test warning message", output)
    
    def test_console_log_levels(self):
        """Test different console log levels."""
        # Requirements: 8.1 - Configurable log levels
        test_levels = ["DEBUG", "INFO", "WARNING", "ERROR"]
        
        for level in test_levels:
            with self.subTest(level=level):
                # Clear handlers
                logging.getLogger().handlers.clear()
                
                with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                    setup_logging(console_level=level)
                    
                    logger = get_logger("test")
                    logger.debug("Debug message")
                    logger.info("Info message")
                    logger.warning("Warning message")
                    logger.error("Error message")
                    
                    output = mock_stdout.getvalue()
                    
                    # Check that only messages at or above the set level appear
                    if level == "DEBUG":
                        self.assertIn("Debug message", output)
                        self.assertIn("Info message", output)
                    elif level == "INFO":
                        self.assertNotIn("Debug message", output)
                        self.assertIn("Info message", output)
                    elif level == "WARNING":
                        self.assertNotIn("Debug message", output)
                        self.assertNotIn("Info message", output)
                        self.assertIn("Warning message", output)
                    elif level == "ERROR":
                        self.assertNotIn("Warning message", output)
                        self.assertIn("Error message", output)
    
    def test_console_message_formatting(self):
        """Test console message formatting."""
        # Requirements: 8.1 - Proper message formatting
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            setup_logging(console_level="INFO")
            
            logger = get_logger("test")
            logger.info("Test message")
            
            output = mock_stdout.getvalue()
            
            # Check format: timestamp - level - message
            self.assertRegex(output, r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} - INFO - Test message')
    
    def test_file_logging_setup(self):
        """Test file logging configuration."""
        # Requirements: 8.2 - Optional file-based logging
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.log') as temp_file:
            log_file_path = temp_file.name
        
        try:
            setup_logging(console_level="INFO", log_file=log_file_path)
            
            logger = get_logger("test")
            logger.info("Test file message")
            logger.debug("Test debug message")
            
            # Force flush and close file handlers
            for handler in logging.getLogger().handlers:
                if hasattr(handler, 'flush'):
                    handler.flush()
                if hasattr(handler, 'close') and hasattr(handler, 'stream'):
                    handler.close()
            
            # Read log file content
            with open(log_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self.assertIn("Test file message", content)
            self.assertIn("Test debug message", content)  # File logging at DEBUG level
            
        finally:
            # Clean up handlers first
            logging.getLogger().handlers.clear()
            # Clean up file
            if os.path.exists(log_file_path):
                try:
                    os.unlink(log_file_path)
                except PermissionError:
                    pass  # File may still be locked on Windows
    
    def test_file_logging_detailed_format(self):
        """Test file logging has more detailed format than console."""
        # Requirements: 8.2 - Detailed file logging format
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.log') as temp_file:
            log_file_path = temp_file.name
        
        try:
            setup_logging(console_level="INFO", log_file=log_file_path)
            
            logger = get_logger("test_module")
            logger.info("Test detailed message")
            
            # Force flush and close file handlers
            for handler in logging.getLogger().handlers:
                if hasattr(handler, 'flush'):
                    handler.flush()
                if hasattr(handler, 'close') and hasattr(handler, 'stream'):
                    handler.close()
            
            # Read log file content
            with open(log_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Check detailed format includes module name, function, line number
            self.assertRegex(content, r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} - test_module - INFO - \w+:\d+ - Test detailed message')
            
        finally:
            # Clean up handlers first
            logging.getLogger().handlers.clear()
            # Clean up file
            if os.path.exists(log_file_path):
                try:
                    os.unlink(log_file_path)
                except PermissionError:
                    pass  # File may still be locked on Windows
    
    def test_file_logging_failure_handling(self):
        """Test handling of file logging setup failures."""
        # Requirements: 8.2 - Graceful handling of file logging errors
        invalid_path = "/invalid/path/that/does/not/exist.log"
        
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            setup_logging(console_level="INFO", log_file=invalid_path)
            
            output = mock_stdout.getvalue()
            self.assertIn("Failed to set up file logging", output)
    
    def test_credential_filtering_in_console(self):
        """Test credential filtering in console output."""
        # Requirements: 8.2 - Credentials never appear in console
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            setup_logging(console_level="INFO")
            
            logger = get_logger("test")
            logger.info("Connecting with password=secret123")
            logger.info("Authentication successful")
            
            output = mock_stdout.getvalue()
            self.assertIn("[CREDENTIAL FILTERED]", output)
            self.assertNotIn("secret123", output)
            self.assertIn("Authentication successful", output)
    
    def test_credential_filtering_in_file(self):
        """Test credential filtering in file output."""
        # Requirements: 8.2 - Credentials never appear in log files
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.log') as temp_file:
            log_file_path = temp_file.name
        
        try:
            setup_logging(console_level="INFO", log_file=log_file_path)
            
            logger = get_logger("test")
            logger.info("Using password: topsecret")
            logger.info("Connection established")
            
            # Force flush and close file handlers
            for handler in logging.getLogger().handlers:
                if hasattr(handler, 'flush'):
                    handler.flush()
                if hasattr(handler, 'close') and hasattr(handler, 'stream'):
                    handler.close()
            
            # Read log file content
            with open(log_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self.assertIn("[CREDENTIAL FILTERED]", content)
            self.assertNotIn("topsecret", content)
            self.assertIn("Connection established", content)
            
        finally:
            # Clean up handlers first
            logging.getLogger().handlers.clear()
            # Clean up file
            if os.path.exists(log_file_path):
                try:
                    os.unlink(log_file_path)
                except PermissionError:
                    pass  # File may still be locked on Windows


class TestGetLogger(unittest.TestCase):
    """Test logger retrieval functionality."""
    
    def test_get_logger_returns_logger(self):
        """Test that get_logger returns a proper logger instance."""
        # Requirements: 8.1 - Consistent logger creation
        logger = get_logger("test_module")
        
        self.assertIsInstance(logger, logging.Logger)
        self.assertEqual(logger.name, "test_module")
    
    def test_get_logger_different_names(self):
        """Test that different module names return different loggers."""
        # Requirements: 8.1 - Module-specific loggers
        logger1 = get_logger("module1")
        logger2 = get_logger("module2")
        
        self.assertNotEqual(logger1, logger2)
        self.assertEqual(logger1.name, "module1")
        self.assertEqual(logger2.name, "module2")


if __name__ == '__main__':
    unittest.main()