"""
Authentication Manager for CDP Network Discovery Tool.

Handles secure credential collection and SSH parameter setup.
Author: Mark Oldham
"""

import getpass
import os
from pathlib import Path
from typing import Dict, Tuple, Optional
import logging
import configparser

from ..version import get_version_info
from ..logging_config import get_credential_filter

logger = logging.getLogger(__name__)


class AuthManager:
    """Manages authentication credentials and SSH parameters for network device connections."""
    
    def __init__(self, config_manager=None):
        """Initialize the AuthManager."""
        self._username: Optional[str] = None
        self._password: Optional[str] = None
        self.config_manager = config_manager
    
    def collect_credentials(self) -> Tuple[str, str]:
        """
        Securely collect username and password from user input.
        
        Uses getpass for masked password input to prevent credential exposure.
        Checks for test credentials in test_creds.ini file first, then config if save_test_credentials is enabled.
        
        Returns:
            Tuple[str, str]: Username and password pair
            
        Requirements: 1.1, 1.6, 1.7 - Prompt for username and password using masked input, support test_creds.ini
        """
        try:
            # First check for test_creds.ini file
            test_creds_file = Path("test_creds.ini")
            if test_creds_file.exists():
                username, password = self._load_test_credentials(test_creds_file)
                if username and password:
                    logger.warning("USING TEST CREDENTIALS FROM test_creds.ini - INSECURE!")
                    logger.warning("Remove test_creds.ini before distribution!")
                    self._username = username
                    self._password = password
                    # Register credentials with the filter
                    credential_filter = get_credential_filter()
                    credential_filter.add_credential_value(username)
                    credential_filter.add_credential_value(password)
                    return username, password
            
            # Check for test credentials in config file
            if self.config_manager:
                config = self.config_manager.load_config()
                logger.debug(f"Config loaded: save_test_credentials={config.get('save_test_credentials', False)}")
                
                if config.get('save_test_credentials', False):
                    test_username = config.get('test_username', '')
                    test_password = config.get('test_password', '')
                    
                    logger.debug(f"Test credentials found: username='{test_username}', password_length={len(test_password) if test_password else 0}")
                    
                    if test_username and test_password:
                        logger.warning("USING TEST CREDENTIALS FROM CONFIG FILE - INSECURE!")
                        logger.warning("Remove test credentials before distribution!")
                        self._username = test_username
                        self._password = test_password
                        # Register credentials with the filter
                        credential_filter = get_credential_filter()
                        credential_filter.add_credential_value(test_username)
                        credential_filter.add_credential_value(test_password)
                        return test_username, test_password
            
            # Prompt for username
            username = input("Username: ").strip()
            if not username:
                raise ValueError("Username cannot be empty")
            
            # Prompt for password using getpass for masked input
            password = getpass.getpass("Password: ")
            if not password:
                raise ValueError("Password cannot be empty")
            
            # Store credentials for reuse across connections
            self._username = username
            self._password = password
            
            # Register credentials with the filter to prevent them from appearing in logs
            credential_filter = get_credential_filter()
            credential_filter.add_credential_value(username)
            credential_filter.add_credential_value(password)
            
            # Save to config if test mode is enabled
            if self.config_manager:
                config = self.config_manager.load_config()
                if config.get('save_test_credentials', False):
                    logger.warning("SAVING CREDENTIALS TO CONFIG FILE - INSECURE!")
                    logger.warning("This is for testing only - remove before distribution!")
                    config_updates = {
                        'save_test_credentials': True,
                        'test_username': username,
                        'test_password': password
                    }
                    self.config_manager.save_config(config_updates)
            
            logger.info("Credentials collected successfully")
            return username, password
            
        except KeyboardInterrupt:
            logger.info("Credential collection cancelled by user")
            raise
        except Exception as e:
            logger.error(f"Failed to collect credentials: {e}")
            raise
    
    def setup_ssh_params(self, args) -> Dict[str, any]:
        """
        Set up SSH connection parameters based on command line arguments.
        
        Args:
            args: Parsed command line arguments containing SSH options
            
        Returns:
            Dict[str, any]: SSH parameters for netmiko connection
            
        Requirements: 1.4, 1.5 - Support SSH key authentication and host key checking
        """
        ssh_params = {
            'device_type': 'autodetect',  # Will be overridden with specific platform
            'timeout': 30,
            'banner_timeout': 15,
            'conn_timeout': 10,
        }
        
        # Add credentials if collected
        if self._username and self._password:
            ssh_params['username'] = self._username
            ssh_params['password'] = self._password
        
        # Handle SSH key authentication if specified
        if hasattr(args, 'key') and args.key:
            key_path = args.key
            if self.validate_ssh_key(key_path):
                ssh_params['use_keys'] = True
                ssh_params['key_file'] = key_path
                logger.info(f"Using SSH key authentication: {key_path}")
                # Register key path with credential filter
                credential_filter = get_credential_filter()
                credential_filter.add_credential_value(key_path)
            else:
                logger.warning(f"Invalid SSH key file: {key_path}, falling back to password auth")
        
        # Handle strict host key checking
        if hasattr(args, 'strict_hostkey_check') and args.strict_hostkey_check:
            ssh_params['allow_agent'] = False
            ssh_params['look_for_keys'] = False
            logger.info("Strict host key checking enabled")
        else:
            # Disable strict host key checking by default for network discovery
            ssh_params['allow_agent'] = False
            ssh_params['look_for_keys'] = False
            logger.debug("Strict host key checking disabled")
        
        return ssh_params
    
    def validate_ssh_key(self, key_path: str) -> bool:
        """
        Validate that the specified SSH key file exists and is readable.
        
        Args:
            key_path: Path to the SSH private key file
            
        Returns:
            bool: True if key file is valid, False otherwise
            
        Requirements: 1.5 - Validate SSH host keys
        """
        try:
            key_file = Path(key_path)
            
            # Check if file exists
            if not key_file.exists():
                logger.error(f"SSH key file does not exist: {key_path}")
                return False
            
            # Check if file is readable
            if not os.access(key_path, os.R_OK):
                logger.error(f"SSH key file is not readable: {key_path}")
                return False
            
            # Basic validation - check if it looks like a private key
            try:
                with open(key_path, 'r') as f:
                    content = f.read(100)  # Read first 100 chars
                    if not any(header in content for header in [
                        '-----BEGIN', 'ssh-rsa', 'ssh-dss', 'ssh-ed25519', 'ecdsa-sha2'
                    ]):
                        logger.error(f"File does not appear to be a valid SSH key: {key_path}")
                        return False
            except Exception as e:
                logger.error(f"Failed to read SSH key file {key_path}: {e}")
                return False
            
            logger.debug(f"SSH key file validated successfully: {key_path}")
            return True
            
        except Exception as e:
            logger.error(f"SSH key validation failed for {key_path}: {e}")
            return False
    
    def get_credentials(self) -> Tuple[Optional[str], Optional[str]]:
        """
        Get the currently stored credentials.
        
        Returns:
            Tuple[Optional[str], Optional[str]]: Username and password if available
        """
        return self._username, self._password
    
    def clear_credentials(self) -> None:
        """Clear stored credentials from memory."""
        # Remove credentials from the filter
        if self._username or self._password:
            credential_filter = get_credential_filter()
            if self._username:
                credential_filter.remove_credential_value(self._username)
            if self._password:
                credential_filter.remove_credential_value(self._password)
        
        self._username = None
        self._password = None
        logger.debug("Credentials cleared from memory")
    
    def _load_test_credentials(self, test_creds_file: Path) -> Tuple[Optional[str], Optional[str]]:
        """
        Load test credentials from test_creds.ini file.
        
        Args:
            test_creds_file: Path to the test credentials file
            
        Returns:
            Tuple[Optional[str], Optional[str]]: Username and password if found
            
        Requirements: 1.6, 1.7 - Support test_creds.ini format with [credentials] section
        """
        try:
            config = configparser.ConfigParser()
            config.read(test_creds_file)
            
            if 'credentials' in config:
                username = config['credentials'].get('username', '').strip()
                password = config['credentials'].get('password', '').strip()
                
                if username and password:
                    logger.info(f"Test credentials loaded from {test_creds_file}")
                    return username, password
                else:
                    logger.warning(f"Incomplete credentials in {test_creds_file}")
            else:
                logger.warning(f"No [credentials] section found in {test_creds_file}")
                
        except Exception as e:
            logger.error(f"Failed to load test credentials from {test_creds_file}: {e}")
        
        return None, None