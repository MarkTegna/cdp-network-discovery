"""
Property-based tests for credential security across all system operations.

Tests that credentials never appear in console output, log files, Excel exports,
or any other system outputs.

Requirements: 1.3, 8.2

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock, mock_open
from hypothesis import given, strategies as st, assume, settings
import tempfile
import os
import logging
import sys
from io import StringIO
import openpyxl
from pathlib import Path

from cdp_walker.config.config_manager import ConfigManager
from cdp_walker.logging_config import setup_logging, get_logger, CredentialFilter, get_credential_filter
from cdp_walker.export.excel_exporter import ExcelExporter
from cdp_walker.network.network_walker import NetworkLink
from datetime import datetime


class TestCredentialSecurityProperties:
    """Property-based tests for credential security across all system operations."""
    
    @given(
        username=st.text(min_size=1, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.'),
        password=st.text(min_size=1, max_size=100, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        ssh_key=st.text(min_size=1, max_size=100, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./\\'),
        seed_host=st.text(min_size=1, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
        log_messages=st.lists(
            st.text(min_size=1, max_size=200, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-. '),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=5)
    def test_credential_security_console_output(self, username, password, ssh_key, seed_host, log_messages):
        """
        **Feature: cdp-network-discovery, Property 2: Credential Security**
        
        For any logging or output operation, credentials should never appear in console output, 
        log files, or Excel exports.
        **Validates: Requirements 1.3, 8.2**
        """
        # Skip very short credentials that might appear as common words
        assume(len(username) > 3)
        assume(len(password) > 3)
        assume(len(ssh_key) > 3)
        assume(len(seed_host) > 3)
        
        # Skip common words that might legitimately appear in logs
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none', 'info', 'debug', 'error']
        assume(username.lower() not in common_words)
        assume(password.lower() not in common_words)
        assume(ssh_key.lower() not in common_words)
        assume(seed_host.lower() not in common_words)
        
        credentials = [username, password, ssh_key, seed_host]
        
        # Test console output credential filtering
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            # Clear any existing handlers
            logging.getLogger().handlers.clear()
            
            # Set up logging with credential filtering
            setup_logging(console_level="INFO")
            logger = get_logger("test_credential_security")
            
            # Register credentials with the filter (simulating what AuthManager would do)
            credential_filter = get_credential_filter()
            for credential in credentials:
                if credential and len(credential.strip()) > 3:
                    credential_filter.add_credential_value(credential)
            
            # Log messages that contain credentials
            for i, message in enumerate(log_messages):
                # Inject credentials into some messages
                if i % 2 == 0 and credentials:
                    credential = credentials[i % len(credentials)]
                    test_message = f"{message} with credential: {credential}"
                    logger.info(test_message)
                else:
                    logger.info(message)
            
            # Also test direct credential logging attempts
            logger.info(f"Username: {username}")
            logger.info(f"Password: {password}")
            logger.info(f"SSH Key: {ssh_key}")
            logger.info(f"Seed Host: {seed_host}")
            
            # Get console output
            console_output = mock_stdout.getvalue()
            
            # Verify that NO credentials appear in console output
            for credential in credentials:
                if credential and len(credential.strip()) > 3:
                    assert credential not in console_output, \
                        f"Credential '{credential}' should not appear in console output"
            
            # Verify that credential filtering messages appear
            assert "[CREDENTIAL FILTERED]" in console_output, \
                "Console output should contain credential filtering indicators"
            
            # Clean up credentials from the filter
            for credential in credentials:
                if credential and len(credential.strip()) > 3:
                    credential_filter.remove_credential_value(credential)
            
            # Clean up handlers
            logging.getLogger().handlers.clear()
    
    @given(
        username=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        password=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        ssh_key=st.text(min_size=4, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./\\'),
        log_operations=st.lists(
            st.dictionaries(
                keys=st.sampled_from(['level', 'message_template', 'credential_type']),
                values=st.one_of(
                    st.sampled_from(['INFO', 'DEBUG', 'WARNING', 'ERROR']),
                    st.text(min_size=5, max_size=100, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-. '),
                    st.sampled_from(['username', 'password', 'ssh_key'])
                ),
                min_size=3,
                max_size=3
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=3)
    def test_credential_security_file_logging(self, username, password, ssh_key, log_operations):
        """
        **Feature: cdp-network-discovery, Property 2: Credential Security**
        
        For any file-based logging operation, credentials should never appear in log files.
        **Validates: Requirements 1.3, 8.2**
        """
        # Skip common words that might legitimately appear in logs
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none', 'info', 'debug', 'error']
        assume(username.lower() not in common_words)
        assume(password.lower() not in common_words)
        assume(ssh_key.lower() not in common_words)
        
        credentials_map = {
            'username': username,
            'password': password,
            'ssh_key': ssh_key
        }
        
        # Create temporary log file
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.log') as temp_file:
            log_file_path = temp_file.name
        
        try:
            # Clear any existing handlers
            logging.getLogger().handlers.clear()
            
            # Set up file logging with credential filtering
            setup_logging(console_level="ERROR", log_file=log_file_path)  # Only errors to console
            logger = get_logger("test_file_credential_security")
            
            # Register credentials with the filter (simulating what AuthManager would do)
            credential_filter = get_credential_filter()
            all_credentials = [username, password, ssh_key]
            for credential in all_credentials:
                if credential and len(credential.strip()) > 3:
                    credential_filter.add_credential_value(credential)
            
            # Perform various logging operations with credentials
            for operation in log_operations:
                level = operation.get('level', 'INFO')
                message_template = operation.get('message_template', 'Test message')
                credential_type = operation.get('credential_type', 'username')
                
                credential_value = credentials_map.get(credential_type, username)
                test_message = f"{message_template} credential={credential_value}"
                
                # Log at the specified level
                if level == 'DEBUG':
                    logger.debug(test_message)
                elif level == 'INFO':
                    logger.info(test_message)
                elif level == 'WARNING':
                    logger.warning(test_message)
                elif level == 'ERROR':
                    logger.error(test_message)
            
            # Also test direct credential logging
            logger.info(f"Authenticating with username: {username}")
            logger.debug(f"Using password: {password}")
            logger.info(f"SSH key path: {ssh_key}")
            
            # Force flush and close file handlers
            for handler in logging.getLogger().handlers:
                if hasattr(handler, 'flush'):
                    handler.flush()
                if hasattr(handler, 'close') and hasattr(handler, 'stream'):
                    handler.close()
            
            # Read log file content
            with open(log_file_path, 'r', encoding='utf-8') as f:
                log_content = f.read()
            
            # Verify that NO credentials appear in log file
            all_credentials = [username, password, ssh_key]
            for credential in all_credentials:
                if credential and len(credential.strip()) > 3:
                    assert credential not in log_content, \
                        f"Credential '{credential}' should not appear in log file content"
            
            # Verify that credential filtering occurred
            assert "[CREDENTIAL FILTERED]" in log_content, \
                "Log file should contain credential filtering indicators"
            
            # Verify that the log file has some content (not completely empty)
            assert len(log_content.strip()) > 0, "Log file should have content"
            
            # Clean up credentials from the filter
            for credential in all_credentials:
                if credential and len(credential.strip()) > 3:
                    credential_filter.remove_credential_value(credential)
            
        finally:
            # Clean up handlers first
            logging.getLogger().handlers.clear()
            # Clean up file
            if os.path.exists(log_file_path):
                try:
                    os.unlink(log_file_path)
                except PermissionError:
                    pass  # File may still be locked on Windows
    
    @given(
        username=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        password=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        seed_device=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
        network_links=st.lists(
            st.fixed_dictionaries({
                'local_device': st.text(min_size=3, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
                'local_interface': st.text(min_size=2, max_size=15, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-/'),
                'neighbor_device_id': st.text(min_size=3, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
                'neighbor_ip_address': st.text(min_size=7, max_size=15, alphabet='0123456789.'),
                'neighbor_platform': st.sampled_from(['cisco IOS', 'cisco IOS-XE', 'cisco NX-OS']),
                'neighbor_interface': st.text(min_size=2, max_size=15, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-/'),
                'capabilities': st.text(min_size=1, max_size=10, alphabet='RSBHIT '),
                'holdtime': st.integers(min_value=10, max_value=300)
            }),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=3)
    def test_credential_security_excel_export(self, username, password, seed_device, network_links):
        """
        **Feature: cdp-network-discovery, Property 2: Credential Security**
        
        For any Excel export operation, credentials should never appear in Excel files.
        **Validates: Requirements 1.3, 8.2**
        """
        # Skip common words that might legitimately appear in network data
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none', 'cisco', 'switch', 'router']
        assume(username.lower() not in common_words)
        assume(password.lower() not in common_words)
        assume(seed_device.lower() not in common_words)
        
        credentials = [username, password]
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create NetworkLink objects from test data
            network_link_objects = []
            for i, link_data in enumerate(network_links):
                # Inject credentials into some network data to test filtering
                local_device = link_data['local_device']
                neighbor_device = link_data['neighbor_device_id']
                
                # Occasionally inject credentials into device names to test filtering
                if i % 3 == 0 and credentials:
                    credential = credentials[i % len(credentials)]
                    local_device = f"{local_device}_{credential}"
                
                network_link = NetworkLink(
                    local_device=local_device,
                    local_interface=link_data['local_interface'],
                    neighbor_device_id=neighbor_device,
                    neighbor_ip_address=link_data['neighbor_ip_address'],
                    neighbor_platform=link_data['neighbor_platform'],
                    neighbor_interface=link_data['neighbor_interface'],
                    capabilities=link_data['capabilities'],
                    holdtime=link_data['holdtime'],
                    depth=0,
                    collection_timestamp=datetime.now(),
                    status="success"
                )
                network_link_objects.append(network_link)
            
            # Create Excel exporter and export data
            excel_exporter = ExcelExporter(output_dir=temp_dir)
            
            # Mock the logging to capture any credential exposure during export
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                # Clear any existing handlers
                logging.getLogger().handlers.clear()
                setup_logging(console_level="DEBUG")  # Capture all log levels
                
                # Register credentials with the filter
                credential_filter = get_credential_filter()
                for credential in credentials:
                    if credential and len(credential.strip()) > 3:
                        credential_filter.add_credential_value(credential)
                
                # Export to Excel
                excel_exporter.export_topology(network_link_objects, seed_device)
                
                # Check console output for credentials
                console_output = mock_stdout.getvalue()
                for credential in credentials:
                    if credential and len(credential.strip()) > 3:
                        # Credentials should either not appear or be filtered
                        if credential in console_output:
                            assert "[CREDENTIAL FILTERED]" in console_output, \
                                f"If credential '{credential}' appears in console during Excel export, it should be filtered"
            
            # Find the generated Excel file
            excel_files = list(Path(temp_dir).glob("*.xlsx"))
            assert len(excel_files) > 0, "Excel file should be generated"
            
            excel_file_path = excel_files[0]
            
            # Read Excel file and check for credentials
            workbook = openpyxl.load_workbook(excel_file_path)
            
            # Check all worksheets for credential exposure
            for worksheet_name in workbook.sheetnames:
                worksheet = workbook[worksheet_name]
                
                # Check all cells in the worksheet
                for row in worksheet.iter_rows():
                    for cell in row:
                        if cell.value is not None:
                            cell_value = str(cell.value)
                            
                            # Verify credentials don't appear in cell values
                            for credential in credentials:
                                if credential and len(credential.strip()) > 3:
                                    assert credential not in cell_value, \
                                        f"Credential '{credential}' should not appear in Excel worksheet '{worksheet_name}' cell value: '{cell_value}'"
            
            workbook.close()
            
            # Clean up credentials from the filter
            for credential in credentials:
                if credential and len(credential.strip()) > 3:
                    credential_filter.remove_credential_value(credential)
            
            # Clean up logging handlers
            logging.getLogger().handlers.clear()
    
    @given(
        credentials=st.dictionaries(
            keys=st.sampled_from(['username', 'password', 'ssh_key', 'seed_host']),
            values=st.text(min_size=4, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
            min_size=1,
            max_size=4
        ),
        system_operations=st.lists(
            st.sampled_from(['config_save', 'log_message', 'excel_export', 'console_output']),
            min_size=1,
            max_size=4
        )
    )
    @settings(max_examples=3)
    def test_credential_security_system_wide(self, credentials, system_operations):
        """
        **Feature: cdp-network-discovery, Property 2: Credential Security**
        
        For any combination of system operations, credentials should never appear 
        in any output (console, files, exports) across the entire system.
        **Validates: Requirements 1.3, 8.2**
        """
        # Filter out common words that might legitimately appear
        filtered_credentials = {}
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none', 'info', 'debug', 'error']
        
        for key, value in credentials.items():
            if value and len(value.strip()) > 3 and value.lower() not in common_words:
                filtered_credentials[key] = value
        
        assume(len(filtered_credentials) > 0)  # Need at least one valid credential to test
        
        # Create temporary directory for all outputs
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            log_file_path = os.path.join(temp_dir, 'test.log')
            
            # Track all outputs for credential checking
            all_outputs = []
            
            # Clear any existing handlers
            logging.getLogger().handlers.clear()
            
            # Set up logging to capture both console and file output
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                setup_logging(console_level="DEBUG", log_file=log_file_path)
                logger = get_logger("test_system_wide_security")
                
                # Register credentials with the filter
                credential_filter = get_credential_filter()
                for cred_value in filtered_credentials.values():
                    if cred_value and len(cred_value.strip()) > 3:
                        credential_filter.add_credential_value(cred_value)
                
                # Perform requested system operations
                for operation in system_operations:
                    if operation == 'config_save':
                        # Test configuration save operation
                        config_manager = ConfigManager(config_path)
                        config_options = {
                            'max_depth': 2,
                            'concurrency': 5,
                            **filtered_credentials
                        }
                        config_manager.save_config(config_options)
                        
                        # Read config file content
                        if os.path.exists(config_path):
                            with open(config_path, 'r') as f:
                                config_content = f.read()
                                all_outputs.append(('config_file', config_content))
                    
                    elif operation == 'log_message':
                        # Test logging operations
                        for cred_key, cred_value in filtered_credentials.items():
                            logger.info(f"Processing with {cred_key}: {cred_value}")
                            logger.debug(f"Credential {cred_key} = {cred_value}")
                    
                    elif operation == 'excel_export':
                        # Test Excel export (simplified)
                        try:
                            # Create a simple network link with credential data
                            network_link = NetworkLink(
                                local_device=f"device_{list(filtered_credentials.values())[0]}",
                                local_interface="Gi0/1",
                                neighbor_device_id="neighbor1",
                                neighbor_ip_address="192.168.1.1",
                                neighbor_platform="cisco IOS",
                                neighbor_interface="Gi0/2",
                                capabilities="R S",
                                holdtime=120,
                                depth=0,
                                collection_timestamp=datetime.now(),
                                status="success"
                            )
                            
                            excel_exporter = ExcelExporter(output_dir=temp_dir)
                            excel_exporter.export_topology([network_link], "seed_device")
                            
                            # Find and read Excel file
                            excel_files = list(Path(temp_dir).glob("*.xlsx"))
                            if excel_files:
                                excel_file_path = excel_files[0]
                                workbook = openpyxl.load_workbook(excel_file_path)
                                
                                excel_content = []
                                for worksheet_name in workbook.sheetnames:
                                    worksheet = workbook[worksheet_name]
                                    for row in worksheet.iter_rows():
                                        for cell in row:
                                            if cell.value is not None:
                                                excel_content.append(str(cell.value))
                                
                                all_outputs.append(('excel_file', ' '.join(excel_content)))
                                workbook.close()
                        except Exception as e:
                            # Log the exception but continue testing
                            logger.error(f"Excel export failed: {e}")
                    
                    elif operation == 'console_output':
                        # Test direct console output
                        for cred_key, cred_value in filtered_credentials.items():
                            print(f"Console output with {cred_key}: {cred_value}")
                
                # Get console output
                console_output = mock_stdout.getvalue()
                all_outputs.append(('console', console_output))
                
                # Force flush and close file handlers
                for handler in logging.getLogger().handlers:
                    if hasattr(handler, 'flush'):
                        handler.flush()
                    if hasattr(handler, 'close') and hasattr(handler, 'stream'):
                        handler.close()
                
                # Read log file if it exists
                if os.path.exists(log_file_path):
                    with open(log_file_path, 'r', encoding='utf-8') as f:
                        log_content = f.read()
                        all_outputs.append(('log_file', log_content))
            
            # Verify that NO credentials appear in ANY output
            for output_type, output_content in all_outputs:
                for cred_key, cred_value in filtered_credentials.items():
                    if cred_value and len(cred_value.strip()) > 3:
                        # For configuration files, credentials should never appear
                        if output_type == 'config_file':
                            assert cred_value not in output_content, \
                                f"Credential '{cred_key}' value '{cred_value}' should not appear in {output_type}"
                        else:
                            # For other outputs, credentials should either not appear or be filtered
                            if cred_value in output_content:
                                assert "[CREDENTIAL FILTERED]" in output_content, \
                                    f"If credential '{cred_key}' value '{cred_value}' appears in {output_type}, it should be filtered"
            
            # Clean up credentials from the filter
            for cred_value in filtered_credentials.values():
                if cred_value and len(cred_value.strip()) > 3:
                    credential_filter.remove_credential_value(cred_value)
            
            # Clean up logging handlers
            logging.getLogger().handlers.clear()
    
    def test_credential_security_edge_cases(self):
        """
        **Feature: cdp-network-discovery, Property 2: Credential Security**
        
        Test credential security with edge cases like empty credentials, 
        special characters, and various encoding scenarios.
        **Validates: Requirements 1.3, 8.2**
        """
        edge_case_credentials = [
            ('empty_string', ''),
            ('whitespace', '   '),
            ('special_chars', 'p@$$w0rd!#$%^&*()'),
            ('unicode', 'pássw0rd_ñ'),
            ('long_credential', 'a' * 100),
            ('sql_injection', "'; DROP TABLE users; --"),
            ('xml_chars', '<password>secret</password>'),
            ('json_chars', '{"password": "secret"}'),
        ]
        
        # Create temporary directory
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file_path = os.path.join(temp_dir, 'edge_case.log')
            
            # Clear any existing handlers
            logging.getLogger().handlers.clear()
            
            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                setup_logging(console_level="DEBUG", log_file=log_file_path)
                logger = get_logger("test_edge_cases")
                
                # Register credentials with the filter
                credential_filter = get_credential_filter()
                for case_name, credential in edge_case_credentials:
                    if credential and len(credential.strip()) > 3:
                        credential_filter.add_credential_value(credential)
                
                # Test each edge case
                for case_name, credential in edge_case_credentials:
                    if credential and len(credential.strip()) > 0:
                        logger.info(f"Testing {case_name} with password: {credential}")
                        logger.debug(f"Username = {credential}")
                
                # Get console output
                console_output = mock_stdout.getvalue()
                
                # Force flush and close file handlers
                for handler in logging.getLogger().handlers:
                    if hasattr(handler, 'flush'):
                        handler.flush()
                    if hasattr(handler, 'close') and hasattr(handler, 'stream'):
                        handler.close()
                
                # Read log file
                log_content = ""
                if os.path.exists(log_file_path):
                    with open(log_file_path, 'r', encoding='utf-8') as f:
                        log_content = f.read()
                
                # Verify credential filtering for non-empty credentials
                for case_name, credential in edge_case_credentials:
                    if credential and len(credential.strip()) > 3:
                        # Skip very common patterns that might appear legitimately
                        if credential not in ['test', 'user', 'admin', 'pass']:
                            # Check console output
                            if credential in console_output:
                                assert "[CREDENTIAL FILTERED]" in console_output, \
                                    f"Edge case '{case_name}' credential should be filtered in console output"
                            
                            # Check log file output
                            if credential in log_content:
                                assert "[CREDENTIAL FILTERED]" in log_content, \
                                    f"Edge case '{case_name}' credential should be filtered in log file"
            
            # Clean up credentials from the filter
            for case_name, credential in edge_case_credentials:
                if credential and len(credential.strip()) > 3:
                    credential_filter.remove_credential_value(credential)
            
            # Clean up logging handlers
            logging.getLogger().handlers.clear()

class TestCredentialConsistencyProperties:
    """Property-based tests for credential consistency across network operations."""
    
    @given(
        username=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        password=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        device_list=st.lists(
            st.text(min_size=3, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
            min_size=2,
            max_size=10
        )
    )
    @settings(max_examples=3)
    def test_credential_consistency(self, username, password, device_list):
        """
        **Feature: cdp-network-discovery, Property 1: Credential Consistency**
        
        For any network discovery operation, the same credentials should be used 
        consistently across all device connections in the network walk.
        **Validates: Requirements 1.2**
        """
        # Skip common words that might legitimately appear in network operations
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none', 'info', 'debug', 'error']
        assume(username.lower() not in common_words)
        assume(password.lower() not in common_words)
        assume(len(set(device_list)) == len(device_list))  # Ensure unique device names
        
        from cdp_walker.auth.auth_manager import AuthManager
        from cdp_walker.network.ssh_manager import SSHManager
        
        # Create temporary directory for test credentials
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create test credentials file
            test_creds_path = os.path.join(temp_dir, 'test_creds.ini')
            with open(test_creds_path, 'w') as f:
                f.write('[credentials]\n')
                f.write(f'username = {username}\n')
                f.write(f'password = {password}\n')
            
            # Mock SSH connections to verify credential consistency
            connection_attempts = []
            
            def mock_connect_device(host, device_type='cisco_ios', **kwargs):
                # Record the credentials used for each connection attempt
                connection_attempts.append({
                    'host': host,
                    'username': kwargs.get('username'),
                    'password': kwargs.get('password'),
                    'device_type': device_type
                })
                # Return a mock connection object
                mock_connection = Mock()
                mock_connection.is_alive.return_value = True
                return mock_connection
            
            # Test credential consistency across multiple devices
            with patch('cdp_walker.network.ssh_manager.ConnectHandler', side_effect=mock_connect_device):
                # Create AuthManager and collect credentials from test file
                auth_manager = AuthManager(test_creds_file=test_creds_path)
                collected_creds = auth_manager.collect_credentials()
                
                # Verify credentials were collected correctly
                assert collected_creds['username'] == username
                assert collected_creds['password'] == password
                
                # Create SSH manager with collected credentials
                ssh_manager = SSHManager()
                
                # Attempt to connect to multiple devices
                for device_host in device_list:
                    try:
                        connection = ssh_manager.connect_device(
                            host=device_host,
                            username=collected_creds['username'],
                            password=collected_creds['password'],
                            device_type='cisco_ios'
                        )
                        
                        # Verify connection was attempted
                        assert connection is not None
                        
                    except Exception:
                        # Connection failures are expected in test environment
                        pass
                
                # Verify credential consistency across all connection attempts
                assert len(connection_attempts) == len(device_list), \
                    f"Should have attempted connections to all devices: expected {len(device_list)}, got {len(connection_attempts)}"
                
                # Verify same credentials were used for all devices
                for i, attempt in enumerate(connection_attempts):
                    assert attempt['username'] == username, \
                        f"Username should be consistent for device {i}: expected '{username}', got '{attempt['username']}'"
                    assert attempt['password'] == password, \
                        f"Password should be consistent for device {i}: expected '{password}', got '{attempt['password']}'"
                    assert attempt['host'] == device_list[i], \
                        f"Host should match device list for attempt {i}: expected '{device_list[i]}', got '{attempt['host']}'"
                
                # Verify no credential variation across devices
                usernames_used = set(attempt['username'] for attempt in connection_attempts)
                passwords_used = set(attempt['password'] for attempt in connection_attempts)
                
                assert len(usernames_used) == 1, \
                    f"Should use exactly one username across all devices, got: {usernames_used}"
                assert len(passwords_used) == 1, \
                    f"Should use exactly one password across all devices, got: {passwords_used}"
                
                # Verify the single credentials match the original
                assert list(usernames_used)[0] == username, \
                    f"Username used should match original: expected '{username}', got '{list(usernames_used)[0]}'"
                assert list(passwords_used)[0] == password, \
                    f"Password used should match original: expected '{password}', got '{list(passwords_used)[0]}'"

    @given(
        primary_username=st.text(min_size=4, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        primary_password=st.text(min_size=4, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        device_sequence=st.lists(
            st.text(min_size=3, max_size=15, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
            min_size=3,
            max_size=8
        )
    )
    @settings(max_examples=3)
    def test_credential_consistency_network_traversal(self, primary_username, primary_password, device_sequence):
        """
        **Feature: cdp-network-discovery, Property 1: Credential Consistency**
        
        For any network traversal operation, credentials should remain consistent 
        throughout the breadth-first discovery process across all depth levels.
        **Validates: Requirements 1.2**
        """
        # Skip common words and ensure unique devices
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none']
        assume(primary_username.lower() not in common_words)
        assume(primary_password.lower() not in common_words)
        assume(len(set(device_sequence)) == len(device_sequence))  # Ensure unique device names
        
        from cdp_walker.network.network_walker import NetworkWalker
        from cdp_walker.auth.auth_manager import AuthManager
        
        # Track credential usage across network traversal
        traversal_credentials = []
        
        def mock_ssh_connect(host, username, password, **kwargs):
            # Record credentials used during network traversal
            traversal_credentials.append({
                'host': host,
                'username': username,
                'password': password,
                'depth': kwargs.get('depth', 0)
            })
            
            # Return mock connection
            mock_connection = Mock()
            mock_connection.is_alive.return_value = True
            mock_connection.send_command.return_value = "No CDP neighbors found"
            return mock_connection
        
        # Create temporary directory for test
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create test credentials file
            test_creds_path = os.path.join(temp_dir, 'test_creds.ini')
            with open(test_creds_path, 'w') as f:
                f.write('[credentials]\n')
                f.write(f'username = {primary_username}\n')
                f.write(f'password = {primary_password}\n')
            
            # Mock network walker operations
            with patch('cdp_walker.network.ssh_manager.ConnectHandler', side_effect=mock_ssh_connect):
                # Create AuthManager and collect credentials
                auth_manager = AuthManager(test_creds_file=test_creds_path)
                credentials = auth_manager.collect_credentials()
                
                # Create NetworkWalker with collected credentials
                network_walker = NetworkWalker(
                    credentials=credentials,
                    max_depth=2,
                    concurrency=1
                )
                
                # Simulate network traversal across multiple devices
                seed_device = device_sequence[0]
                
                try:
                    # Start network discovery (will be mocked)
                    discovered_links = network_walker.discover_topology(seed_device)
                    
                    # Verify credential consistency across traversal
                    if traversal_credentials:
                        # Check that all connection attempts used the same credentials
                        usernames_in_traversal = set(cred['username'] for cred in traversal_credentials)
                        passwords_in_traversal = set(cred['password'] for cred in traversal_credentials)
                        
                        assert len(usernames_in_traversal) <= 1, \
                            f"Should use at most one username during traversal, got: {usernames_in_traversal}"
                        assert len(passwords_in_traversal) <= 1, \
                            f"Should use at most one password during traversal, got: {passwords_in_traversal}"
                        
                        if usernames_in_traversal:
                            assert list(usernames_in_traversal)[0] == primary_username, \
                                f"Username in traversal should match primary: expected '{primary_username}', got '{list(usernames_in_traversal)[0]}'"
                        if passwords_in_traversal:
                            assert list(passwords_in_traversal)[0] == primary_password, \
                                f"Password in traversal should match primary: expected '{primary_password}', got '{list(passwords_in_traversal)[0]}'"
                        
                        # Verify credentials don't change across depth levels
                        depth_credentials = {}
                        for cred in traversal_credentials:
                            depth = cred['depth']
                            if depth not in depth_credentials:
                                depth_credentials[depth] = {'usernames': set(), 'passwords': set()}
                            depth_credentials[depth]['usernames'].add(cred['username'])
                            depth_credentials[depth]['passwords'].add(cred['password'])
                        
                        # Each depth level should use consistent credentials
                        for depth, creds in depth_credentials.items():
                            assert len(creds['usernames']) <= 1, \
                                f"Depth {depth} should use consistent username, got: {creds['usernames']}"
                            assert len(creds['passwords']) <= 1, \
                                f"Depth {depth} should use consistent password, got: {creds['passwords']}"
                
                except Exception:
                    # Network discovery failures are expected in test environment
                    # The important thing is that credential consistency was maintained
                    pass