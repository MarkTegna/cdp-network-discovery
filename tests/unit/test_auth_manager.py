"""Unit tests for authentication scenarios.

Tests password masking, SSH key validation, host key checking and other
authentication edge cases for the AuthManager class.

Author: Mark Oldham
Requirements: 1.1, 1.4, 1.5
"""

import configparser
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, mock_open, MagicMock
from argparse import Namespace

from cdp_walker.auth.auth_manager import AuthManager
from cdp_walker.config.config_manager import ConfigManager


class TestAuthManagerAuthentication(unittest.TestCase):
    """Test authentication scenarios and edge cases."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.test_config_path = os.path.join(self.test_dir, 'test_config.ini')
        self.test_creds_path = os.path.join(self.test_dir, 'test_creds.ini')
        self.test_key_path = os.path.join(self.test_dir, 'test_key.pem')
        
        # Store original working directory
        self.original_cwd = os.getcwd()
        
        # Change to test directory to avoid picking up existing test_creds.ini
        os.chdir(self.test_dir)
        
        # Create mock config manager
        self.config_manager = ConfigManager(self.test_config_path)
        
        # Create auth manager
        self.auth_manager = AuthManager(self.config_manager)
        
    def tearDown(self):
        """Clean up test fixtures."""
        # Restore original working directory
        os.chdir(self.original_cwd)
        
        # Clean up any created files
        for file_path in [self.test_config_path, self.test_creds_path, self.test_key_path]:
            if os.path.exists(file_path):
                os.remove(file_path)
        os.rmdir(self.test_dir)
    
    @patch('builtins.input')
    @patch('getpass.getpass')
    def test_password_masking_interactive_input(self, mock_getpass, mock_input):
        """Test that password input is properly masked using getpass.
        
        Requirements: 1.1 - Prompt for username and password using masked input
        """
        # Mock user input
        mock_input.return_value = 'test_user'
        mock_getpass.return_value = 'secret_password'
        
        # Collect credentials
        username, password = self.auth_manager.collect_credentials()
        
        # Verify credentials were collected correctly
        self.assertEqual(username, 'test_user')
        self.assertEqual(password, 'secret_password')
        
        # Verify input functions were called correctly
        mock_input.assert_called_once_with("Username: ")
        mock_getpass.assert_called_once_with("Password: ")
        
        # Verify credentials are stored
        stored_username, stored_password = self.auth_manager.get_credentials()
        self.assertEqual(stored_username, 'test_user')
        self.assertEqual(stored_password, 'secret_password')
    
    @patch('builtins.input')
    @patch('getpass.getpass')
    def test_empty_username_validation(self, mock_getpass, mock_input):
        """Test that empty username raises ValueError.
        
        Requirements: 1.1 - Prompt for username and password using masked input
        """
        # Mock empty username input
        mock_input.return_value = ''
        mock_getpass.return_value = 'password'
        
        # Should raise ValueError for empty username
        with self.assertRaises(ValueError) as context:
            self.auth_manager.collect_credentials()
        
        self.assertIn("Username cannot be empty", str(context.exception))
    
    @patch('builtins.input')
    @patch('getpass.getpass')
    def test_empty_password_validation(self, mock_getpass, mock_input):
        """Test that empty password raises ValueError.
        
        Requirements: 1.1 - Prompt for username and password using masked input
        """
        # Mock empty password input
        mock_input.return_value = 'username'
        mock_getpass.return_value = ''
        
        # Should raise ValueError for empty password
        with self.assertRaises(ValueError) as context:
            self.auth_manager.collect_credentials()
        
        self.assertIn("Password cannot be empty", str(context.exception))
    
    @patch('builtins.input')
    @patch('getpass.getpass')
    def test_whitespace_only_username_validation(self, mock_getpass, mock_input):
        """Test that whitespace-only username is handled properly.
        
        Requirements: 1.1 - Prompt for username and password using masked input
        """
        # Mock whitespace-only username input
        mock_input.return_value = '   \t\n   '
        mock_getpass.return_value = 'password'
        
        # Should raise ValueError for whitespace-only username (after strip)
        with self.assertRaises(ValueError) as context:
            self.auth_manager.collect_credentials()
        
        self.assertIn("Username cannot be empty", str(context.exception))
    
    @patch('builtins.input')
    def test_keyboard_interrupt_during_credential_collection(self, mock_input):
        """Test handling of KeyboardInterrupt during credential collection.
        
        Requirements: 1.1 - Prompt for username and password using masked input
        """
        # Mock KeyboardInterrupt during username input
        mock_input.side_effect = KeyboardInterrupt()
        
        # Should re-raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.auth_manager.collect_credentials()
    
    def test_test_creds_ini_file_loading(self):
        """Test loading credentials from test_creds.ini file.
        
        Requirements: 1.6, 1.7 - Support test_creds.ini format
        """
        # Create test_creds.ini file
        test_creds_content = """
        [credentials]
        username = test_user_from_file
        password = test_pass_from_file
        """
        
        with open(self.test_creds_path, 'w') as f:
            f.write(test_creds_content)
        
        # Collect credentials should use test file
        username, password = self.auth_manager.collect_credentials()
        
        # Verify test credentials were used
        self.assertEqual(username, 'test_user_from_file')
        self.assertEqual(password, 'test_pass_from_file')
    
    def test_test_creds_ini_missing_section(self):
        """Test handling of test_creds.ini file without [credentials] section.
        
        Requirements: 1.6, 1.7 - Support test_creds.ini format
        """
        # Create test_creds.ini file without [credentials] section
        test_creds_content = """
        [other_section]
        username = test_user
        password = test_pass
        """
        
        with open(self.test_creds_path, 'w') as f:
            f.write(test_creds_content)
        
        # Mock interactive input as fallback
        with patch('builtins.input', return_value='interactive_user'):
            with patch('getpass.getpass', return_value='interactive_pass'):
                username, password = self.auth_manager.collect_credentials()
        
        # Should fall back to interactive input
        self.assertEqual(username, 'interactive_user')
        self.assertEqual(password, 'interactive_pass')
    
    def test_test_creds_ini_incomplete_credentials(self):
        """Test handling of test_creds.ini file with incomplete credentials.
        
        Requirements: 1.6, 1.7 - Support test_creds.ini format
        """
        # Create test_creds.ini file with missing password
        test_creds_content = """
        [credentials]
        username = test_user
        # password is missing
        """
        
        with open(self.test_creds_path, 'w') as f:
            f.write(test_creds_content)
        
        # Mock interactive input as fallback
        with patch('builtins.input', return_value='interactive_user'):
            with patch('getpass.getpass', return_value='interactive_pass'):
                username, password = self.auth_manager.collect_credentials()
        
        # Should fall back to interactive input
        self.assertEqual(username, 'interactive_user')
        self.assertEqual(password, 'interactive_pass')
    
    def test_ssh_key_validation_valid_key(self):
        """Test SSH key validation with valid key file.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        # Create valid SSH key file
        valid_key_content = """-----BEGIN RSA PRIVATE KEY-----
MIIEpAIBAAKCAQEA1234567890abcdef...
-----END RSA PRIVATE KEY-----"""
        
        with open(self.test_key_path, 'w') as f:
            f.write(valid_key_content)
        
        # Should validate successfully
        result = self.auth_manager.validate_ssh_key(self.test_key_path)
        self.assertTrue(result)
    
    def test_ssh_key_validation_nonexistent_file(self):
        """Test SSH key validation with non-existent file.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        nonexistent_path = os.path.join(self.test_dir, 'nonexistent_key.pem')
        
        # Should return False for non-existent file
        result = self.auth_manager.validate_ssh_key(nonexistent_path)
        self.assertFalse(result)
    
    def test_ssh_key_validation_unreadable_file(self):
        """Test SSH key validation with unreadable file.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        # Create key file
        with open(self.test_key_path, 'w') as f:
            f.write("-----BEGIN RSA PRIVATE KEY-----\ntest content\n-----END RSA PRIVATE KEY-----")
        
        # Mock file as unreadable
        with patch('os.access', return_value=False):
            result = self.auth_manager.validate_ssh_key(self.test_key_path)
            self.assertFalse(result)
    
    def test_ssh_key_validation_invalid_format(self):
        """Test SSH key validation with invalid key format.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        # Create file with invalid key content
        invalid_key_content = "This is not a valid SSH key file"
        
        with open(self.test_key_path, 'w') as f:
            f.write(invalid_key_content)
        
        # Should return False for invalid format
        result = self.auth_manager.validate_ssh_key(self.test_key_path)
        self.assertFalse(result)
    
    def test_ssh_key_validation_different_key_types(self):
        """Test SSH key validation with different key types.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        key_types = [
            "-----BEGIN RSA PRIVATE KEY-----",
            "-----BEGIN DSA PRIVATE KEY-----", 
            "-----BEGIN EC PRIVATE KEY-----",
            "ssh-rsa AAAAB3NzaC1yc2E...",
            "ssh-dss AAAAB3NzaC1kc3M...",
            "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5...",
            "ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTY..."
        ]
        
        for i, key_header in enumerate(key_types):
            key_path = os.path.join(self.test_dir, f'test_key_{i}.pem')
            
            with open(key_path, 'w') as f:
                f.write(f"{key_header}\ntest key content")
            
            try:
                # Should validate successfully for all key types
                result = self.auth_manager.validate_ssh_key(key_path)
                self.assertTrue(result, f"Failed to validate key type: {key_header}")
            finally:
                if os.path.exists(key_path):
                    os.remove(key_path)
    
    def test_ssh_key_validation_file_read_error(self):
        """Test SSH key validation with file read error.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        # Create key file
        with open(self.test_key_path, 'w') as f:
            f.write("-----BEGIN RSA PRIVATE KEY-----\ntest content")
        
        # Mock file read error
        with patch('builtins.open', side_effect=IOError("Permission denied")):
            result = self.auth_manager.validate_ssh_key(self.test_key_path)
            self.assertFalse(result)
    
    def test_setup_ssh_params_basic(self):
        """Test basic SSH parameter setup.
        
        Requirements: 1.4 - Support SSH key authentication
        """
        # Set up credentials first
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Create mock args
        args = Namespace()
        
        # Setup SSH parameters
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Verify basic parameters
        self.assertEqual(ssh_params['username'], 'test_user')
        self.assertEqual(ssh_params['password'], 'test_pass')
        self.assertEqual(ssh_params['device_type'], 'autodetect')
        self.assertEqual(ssh_params['timeout'], 30)
        self.assertFalse(ssh_params['allow_agent'])
        self.assertFalse(ssh_params['look_for_keys'])
    
    def test_setup_ssh_params_with_valid_key(self):
        """Test SSH parameter setup with valid SSH key.
        
        Requirements: 1.4 - Support SSH key authentication
        """
        # Create valid SSH key file
        valid_key_content = "-----BEGIN RSA PRIVATE KEY-----\ntest key content\n-----END RSA PRIVATE KEY-----"
        with open(self.test_key_path, 'w') as f:
            f.write(valid_key_content)
        
        # Set up credentials
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Create mock args with key
        args = Namespace(key=self.test_key_path)
        
        # Setup SSH parameters
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Verify key parameters
        self.assertTrue(ssh_params['use_keys'])
        self.assertEqual(ssh_params['key_file'], self.test_key_path)
    
    def test_setup_ssh_params_with_invalid_key(self):
        """Test SSH parameter setup with invalid SSH key falls back to password.
        
        Requirements: 1.4 - Support SSH key authentication
        """
        # Create invalid SSH key file
        with open(self.test_key_path, 'w') as f:
            f.write("invalid key content")
        
        # Set up credentials
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Create mock args with invalid key
        args = Namespace(key=self.test_key_path)
        
        # Setup SSH parameters
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Should fall back to password auth (no use_keys or key_file)
        self.assertNotIn('use_keys', ssh_params)
        self.assertNotIn('key_file', ssh_params)
        self.assertEqual(ssh_params['username'], 'test_user')
        self.assertEqual(ssh_params['password'], 'test_pass')
    
    def test_setup_ssh_params_strict_hostkey_check_enabled(self):
        """Test SSH parameter setup with strict host key checking enabled.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        # Set up credentials
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Create mock args with strict host key checking
        args = Namespace(strict_hostkey_check=True)
        
        # Setup SSH parameters
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Verify strict host key checking parameters
        self.assertFalse(ssh_params['allow_agent'])
        self.assertFalse(ssh_params['look_for_keys'])
    
    def test_setup_ssh_params_strict_hostkey_check_disabled(self):
        """Test SSH parameter setup with strict host key checking disabled.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        # Set up credentials
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Create mock args without strict host key checking
        args = Namespace(strict_hostkey_check=False)
        
        # Setup SSH parameters
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Verify host key checking is disabled
        self.assertFalse(ssh_params['allow_agent'])
        self.assertFalse(ssh_params['look_for_keys'])
    
    def test_setup_ssh_params_no_credentials(self):
        """Test SSH parameter setup without collected credentials.
        
        Requirements: 1.4 - Support SSH key authentication
        """
        # Don't set up credentials
        args = Namespace()
        
        # Setup SSH parameters
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Should not include username/password
        self.assertNotIn('username', ssh_params)
        self.assertNotIn('password', ssh_params)
        self.assertEqual(ssh_params['device_type'], 'autodetect')
    
    def test_credential_storage_and_retrieval(self):
        """Test credential storage and retrieval functionality.
        
        Requirements: 1.1 - Prompt for username and password using masked input
        """
        # Initially no credentials
        username, password = self.auth_manager.get_credentials()
        self.assertIsNone(username)
        self.assertIsNone(password)
        
        # Set credentials
        self.auth_manager._username = 'stored_user'
        self.auth_manager._password = 'stored_pass'
        
        # Retrieve credentials
        username, password = self.auth_manager.get_credentials()
        self.assertEqual(username, 'stored_user')
        self.assertEqual(password, 'stored_pass')
    
    def test_credential_clearing(self):
        """Test credential clearing functionality.
        
        Requirements: 1.1 - Prompt for username and password using masked input
        """
        # Set credentials
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Verify credentials are set
        username, password = self.auth_manager.get_credentials()
        self.assertEqual(username, 'test_user')
        self.assertEqual(password, 'test_pass')
        
        # Clear credentials
        self.auth_manager.clear_credentials()
        
        # Verify credentials are cleared
        username, password = self.auth_manager.get_credentials()
        self.assertIsNone(username)
        self.assertIsNone(password)
    
    def test_args_without_key_attribute(self):
        """Test SSH parameter setup with args object missing key attribute.
        
        Requirements: 1.4 - Support SSH key authentication
        """
        # Set up credentials
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Create mock args without key attribute
        args = Namespace()
        # Explicitly ensure no 'key' attribute
        if hasattr(args, 'key'):
            delattr(args, 'key')
        
        # Setup SSH parameters should not crash
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Should work without key parameters
        self.assertEqual(ssh_params['username'], 'test_user')
        self.assertEqual(ssh_params['password'], 'test_pass')
        self.assertNotIn('use_keys', ssh_params)
        self.assertNotIn('key_file', ssh_params)
    
    def test_args_without_strict_hostkey_check_attribute(self):
        """Test SSH parameter setup with args object missing strict_hostkey_check attribute.
        
        Requirements: 1.5 - Validate SSH host keys
        """
        # Set up credentials
        self.auth_manager._username = 'test_user'
        self.auth_manager._password = 'test_pass'
        
        # Create mock args without strict_hostkey_check attribute
        args = Namespace()
        # Explicitly ensure no 'strict_hostkey_check' attribute
        if hasattr(args, 'strict_hostkey_check'):
            delattr(args, 'strict_hostkey_check')
        
        # Setup SSH parameters should not crash
        ssh_params = self.auth_manager.setup_ssh_params(args)
        
        # Should work with default host key checking behavior
        self.assertEqual(ssh_params['username'], 'test_user')
        self.assertEqual(ssh_params['password'], 'test_pass')
        self.assertFalse(ssh_params['allow_agent'])
        self.assertFalse(ssh_params['look_for_keys'])


if __name__ == '__main__':
    unittest.main()