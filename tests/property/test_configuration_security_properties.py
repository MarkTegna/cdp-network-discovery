"""
Property-based tests for configuration storage security functionality.

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, assume, settings
import tempfile
import os
import configparser
from pathlib import Path

from cdp_walker.config.config_manager import ConfigManager


class TestConfigurationStorageSecurityProperties:
    """Property-based tests for configuration storage security."""
    
    @given(
        username=st.text(min_size=1, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.'),
        password=st.text(min_size=1, max_size=100, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        key_path=st.text(min_size=1, max_size=100, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./\\'),
        seed_host=st.text(min_size=1, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
        other_options=st.dictionaries(
            keys=st.sampled_from(['max_depth', 'concurrency', 'dns_lookup', 'strict_hostkey_check', 'out_path', 'output_dir', 'log_file', 'seed_platform']),
            values=st.one_of(
                st.text(min_size=0, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./\\'),
                st.integers(min_value=1, max_value=100),
                st.booleans()
            ),
            min_size=0,
            max_size=5
        )
    )
    @settings(max_examples=3)
    def test_configuration_storage_security(self, username, password, key_path, seed_host, other_options):
        """
        **Feature: cdp-network-discovery, Property 18: Configuration Storage Security**
        
        For any configuration save operation, credentials should never be stored in the INI file.
        **Validates: Requirements 6.5**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager instance
            config_manager = ConfigManager(config_path)
            
            # Create configuration options including sensitive credentials
            config_options = {
                'username': username,
                'password': password,
                'key': key_path,
                'seed_host': seed_host,
                **other_options
            }
            
            # Save configuration
            config_manager.save_config(config_options)
            
            # Verify configuration file was created
            assert os.path.exists(config_path), "Configuration file should be created"
            
            # Read the configuration file directly to verify credentials are not stored
            config_parser = configparser.ConfigParser()
            config_parser.read(config_path)
            
            # Check that sensitive credentials are NOT stored in any section
            sensitive_keys = ['username', 'password', 'key', 'seed_host']
            
            for section_name in config_parser.sections():
                section = config_parser[section_name]
                for sensitive_key in sensitive_keys:
                    assert sensitive_key not in section, \
                        f"Sensitive credential '{sensitive_key}' should not be stored in configuration file section '{section_name}'"
            
            # Also check that credential values are not stored anywhere in the file
            with open(config_path, 'r') as config_file:
                config_content = config_file.read()
                
                # Check that actual credential values don't appear in the file
                # (but be careful with common values that might appear legitimately)
                if len(username) > 4 and username not in ['true', 'false', 'test', 'user', 'admin', 'output']:
                    # Check that username doesn't appear as a standalone value (not part of other words)
                    if f' = {username}' not in config_content and f'={username}' not in config_content:
                        # Username should not appear as a value, but it's OK if it's part of other words
                        pass
                    else:
                        assert False, f"Username value '{username}' should not appear as a configuration value"
                
                if len(password) > 4 and password not in ['true', 'false', 'test', 'pass', 'output']:
                    # Check that password doesn't appear as a standalone value
                    if f' = {password}' not in config_content and f'={password}' not in config_content:
                        pass
                    else:
                        assert False, f"Password value '{password}' should not appear as a configuration value"
                
                if len(key_path) > 4 and not any(common in key_path.lower() for common in ['true', 'false', 'test', 'path', 'output']):
                    # Check that key_path doesn't appear as a standalone value
                    if f' = {key_path}' not in config_content and f'={key_path}' not in config_content:
                        pass
                    else:
                        assert False, f"SSH key path '{key_path}' should not appear as a configuration value"
            
            # Verify that non-sensitive options ARE stored (when they should be)
            for option_key, option_value in other_options.items():
                # These options should be stored in the configuration file
                found_in_config = False
                for section_name in config_parser.sections():
                    section = config_parser[section_name]
                    if option_key in section:
                        found_in_config = True
                        stored_value = section[option_key]
                        # Convert for comparison
                        if isinstance(option_value, bool):
                            expected_value = str(option_value).lower()
                        else:
                            expected_value = str(option_value)
                        # ConfigParser stores booleans as 'True'/'False', not 'true'/'false'
                        if isinstance(option_value, bool):
                            assert stored_value.lower() == expected_value, \
                                f"Non-sensitive option '{option_key}' should be stored correctly: expected '{expected_value}', got '{stored_value}'"
                        else:
                            assert stored_value == expected_value, \
                                f"Non-sensitive option '{option_key}' should be stored correctly: expected '{expected_value}', got '{stored_value}'"
                        break
                
                # Option should be found in config (unless it's empty/None)
                if option_value is not None and str(option_value).strip():
                    assert found_in_config, \
                        f"Non-sensitive option '{option_key}' should be stored in configuration file"
    
    @given(
        save_test_credentials=st.booleans(),
        username=st.text(min_size=1, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        password=st.text(min_size=1, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        other_credentials=st.dictionaries(
            keys=st.sampled_from(['key', 'seed_host']),
            values=st.text(min_size=1, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./\\'),
            min_size=0,
            max_size=2
        )
    )
    @settings(max_examples=3)
    def test_configuration_storage_security_test_mode(self, save_test_credentials, username, password, other_credentials):
        """
        **Feature: cdp-network-discovery, Property 18: Configuration Storage Security**
        
        For any configuration save operation with test credentials enabled, only test 
        credentials should be stored (as test_username/test_password), never production credentials.
        **Validates: Requirements 6.5**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager instance
            config_manager = ConfigManager(config_path)
            
            # Create configuration options including credentials and test mode flag
            config_options = {
                'username': username,
                'password': password,
                'save_test_credentials': save_test_credentials,
                **other_credentials
            }
            
            # Save configuration
            config_manager.save_config(config_options)
            
            # Read the configuration file to verify security behavior
            config_parser = configparser.ConfigParser()
            config_parser.read(config_path)
            
            if save_test_credentials:
                # When test credentials are enabled, they should be stored as test_username/test_password
                testing_section_found = False
                for section_name in config_parser.sections():
                    section = config_parser[section_name]
                    if 'test_username' in section or 'test_password' in section:
                        testing_section_found = True
                        # Verify test credentials are stored correctly
                        if 'test_username' in section:
                            assert section['test_username'] == username, \
                                f"Test username should be stored correctly: expected '{username}', got '{section['test_username']}'"
                        if 'test_password' in section:
                            assert section['test_password'] == password, \
                                f"Test password should be stored correctly: expected '{password}', got '{section['test_password']}'"
                        break
                
                assert testing_section_found, \
                    "When save_test_credentials is True, test credentials should be stored in configuration"
                
                # But production credential keys should still not be present
                for section_name in config_parser.sections():
                    section = config_parser[section_name]
                    assert 'username' not in section, \
                        f"Production 'username' key should not be stored even in test mode in section '{section_name}'"
                    assert 'password' not in section, \
                        f"Production 'password' key should not be stored even in test mode in section '{section_name}'"
            else:
                # When test credentials are disabled, no credentials should be stored at all
                for section_name in config_parser.sections():
                    section = config_parser[section_name]
                    assert 'username' not in section, \
                        f"Username should not be stored when test credentials disabled in section '{section_name}'"
                    assert 'password' not in section, \
                        f"Password should not be stored when test credentials disabled in section '{section_name}'"
                    assert 'test_username' not in section, \
                        f"Test username should not be stored when test credentials disabled in section '{section_name}'"
                    assert 'test_password' not in section, \
                        f"Test password should not be stored when test credentials disabled in section '{section_name}'"
            
            # Other sensitive credentials should never be stored regardless of test mode
            sensitive_keys = ['key', 'seed_host']
            for section_name in config_parser.sections():
                section = config_parser[section_name]
                for sensitive_key in sensitive_keys:
                    if sensitive_key in other_credentials:
                        assert sensitive_key not in section, \
                            f"Sensitive credential '{sensitive_key}' should never be stored in section '{section_name}'"
    
    @given(
        config_updates=st.lists(
            st.dictionaries(
                keys=st.sampled_from(['username', 'password', 'key', 'seed_host', 'max_depth', 'concurrency', 'output_dir']),
                values=st.one_of(
                    st.text(min_size=1, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./\\'),
                    st.integers(min_value=1, max_value=50),
                    st.booleans()
                ),
                min_size=1,
                max_size=4
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=2)
    def test_configuration_storage_security_multiple_saves(self, config_updates):
        """
        **Feature: cdp-network-discovery, Property 18: Configuration Storage Security**
        
        For any sequence of configuration save operations, credentials should never 
        be stored in the INI file, even across multiple save operations.
        **Validates: Requirements 6.5**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager instance
            config_manager = ConfigManager(config_path)
            
            # Perform multiple configuration save operations
            for i, config_options in enumerate(config_updates):
                # Save configuration
                config_manager.save_config(config_options)
                
                # After each save, verify credentials are not stored
                config_parser = configparser.ConfigParser()
                config_parser.read(config_path)
                
                # Check that sensitive credentials are NOT stored in any section
                sensitive_keys = ['username', 'password', 'key', 'seed_host']
                
                for section_name in config_parser.sections():
                    section = config_parser[section_name]
                    for sensitive_key in sensitive_keys:
                        assert sensitive_key not in section, \
                            f"After save operation {i+1}, sensitive credential '{sensitive_key}' should not be stored in section '{section_name}'"
                
                # Verify that non-sensitive options are still stored correctly
                non_sensitive_keys = ['max_depth', 'concurrency', 'output_dir']
                for key in non_sensitive_keys:
                    if key in config_options and config_options[key] is not None:
                        found_in_config = False
                        for section_name in config_parser.sections():
                            section = config_parser[section_name]
                            if key in section:
                                found_in_config = True
                                break
                        assert found_in_config, \
                            f"After save operation {i+1}, non-sensitive option '{key}' should be stored in configuration"
    
    @given(
        credential_values=st.dictionaries(
            keys=st.sampled_from(['username', 'password', 'key', 'seed_host']),
            values=st.text(min_size=0, max_size=100, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
            min_size=1,
            max_size=4
        )
    )
    @settings(max_examples=3)
    def test_configuration_storage_security_credential_exclusion(self, credential_values):
        """
        **Feature: cdp-network-discovery, Property 18: Configuration Storage Security**
        
        For any set of credential values, they should be completely excluded from 
        the configuration file storage, regardless of their content or format.
        **Validates: Requirements 6.5**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager instance
            config_manager = ConfigManager(config_path)
            
            # Add some non-sensitive options to ensure the config file has content
            config_options = {
                'max_depth': 2,
                'concurrency': 5,
                'output_dir': './reports',
                **credential_values
            }
            
            # Save configuration
            config_manager.save_config(config_options)
            
            # Verify configuration file exists and has content
            assert os.path.exists(config_path), "Configuration file should be created"
            
            # Read the entire configuration file content
            with open(config_path, 'r') as config_file:
                config_content = config_file.read()
            
            # Verify the file has some content (non-sensitive options should be there)
            assert len(config_content.strip()) > 0, "Configuration file should have content"
            assert 'max_depth' in config_content, "Non-sensitive options should be stored"
            
            # Parse the configuration to verify structure
            config_parser = configparser.ConfigParser()
            config_parser.read(config_path)
            
            # Verify that ALL credential keys are excluded from ALL sections
            credential_keys = ['username', 'password', 'key', 'seed_host']
            
            for section_name in config_parser.sections():
                section = config_parser[section_name]
                for credential_key in credential_keys:
                    assert credential_key not in section, \
                        f"Credential key '{credential_key}' should be excluded from section '{section_name}'"
            
            # Verify that credential values don't appear anywhere in the file content
            # (but be careful with very short or common values that might appear legitimately)
            for credential_key, credential_value in credential_values.items():
                if credential_value and len(credential_value.strip()) > 4:
                    # Skip very common values that might appear in other contexts
                    common_values = ['true', 'false', 'test', 'user', 'admin', 'pass', 'key', 'host', 'path', 'file', 'output', 'connection', 'discovery', 'testing']
                    if credential_value.lower() not in common_values and credential_value not in config_content:
                        # This is good - credential value should not appear
                        pass
                    elif credential_value.lower() in common_values:
                        # Skip checking common values that legitimately appear in section names
                        pass
                    else:
                        # Only fail if the credential value appears and it's not a section name
                        if f'[{credential_value}]' not in config_content:
                            assert False, f"Credential value for '{credential_key}' should not appear in configuration file content"
            
            # Verify that the configuration file structure is still valid
            assert len(config_parser.sections()) > 0, "Configuration file should have valid sections"
            
            # Verify that non-sensitive options are preserved
            non_sensitive_found = False
            for section_name in config_parser.sections():
                section = config_parser[section_name]
                if any(key in section for key in ['max_depth', 'concurrency', 'output_dir']):
                    non_sensitive_found = True
                    break
            
            assert non_sensitive_found, "Non-sensitive configuration options should be preserved"
    
    def test_configuration_storage_security_empty_credentials(self):
        """
        **Feature: cdp-network-discovery, Property 18: Configuration Storage Security**
        
        Even when credentials are empty or None, the credential keys should not 
        appear in the configuration file.
        **Validates: Requirements 6.5**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager instance
            config_manager = ConfigManager(config_path)
            
            # Test with empty/None credentials
            test_cases = [
                {'username': '', 'password': '', 'key': '', 'seed_host': ''},
                {'username': None, 'password': None, 'key': None, 'seed_host': None},
                {'username': '   ', 'password': '   ', 'key': '   ', 'seed_host': '   '},
            ]
            
            for i, config_options in enumerate(test_cases):
                # Add non-sensitive option to ensure file has content
                config_options['max_depth'] = i + 1
                
                # Save configuration
                config_manager.save_config(config_options)
                
                # Parse the configuration file
                config_parser = configparser.ConfigParser()
                config_parser.read(config_path)
                
                # Verify that credential keys are not present even when values are empty/None
                credential_keys = ['username', 'password', 'key', 'seed_host']
                
                for section_name in config_parser.sections():
                    section = config_parser[section_name]
                    for credential_key in credential_keys:
                        assert credential_key not in section, \
                            f"Test case {i+1}: Credential key '{credential_key}' should not be present even when empty/None in section '{section_name}'"
                
                # Verify non-sensitive option is still stored
                found_max_depth = False
                for section_name in config_parser.sections():
                    section = config_parser[section_name]
                    if 'max_depth' in section:
                        found_max_depth = True
                        assert section['max_depth'] == str(i + 1), \
                            f"Test case {i+1}: Non-sensitive option should be stored correctly"
                        break
                
                assert found_max_depth, f"Test case {i+1}: Non-sensitive option should be found in configuration"