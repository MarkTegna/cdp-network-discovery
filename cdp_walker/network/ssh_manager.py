"""SSH connection management for Cisco network devices.

This module provides the SSHManager class for establishing and managing SSH connections
to Cisco devices using netmiko, with platform detection and error handling.

Author: Mark Oldham
"""

import logging
import re
from typing import Optional, Dict, Any
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException

from ..version import get_version_info


logger = logging.getLogger(__name__)


class SSHManager:
    """Manages SSH connections to Cisco network devices using netmiko.
    
    Provides methods for connecting to devices, detecting platforms, executing commands,
    and managing connection lifecycle with proper error handling.
    """
    
    # Platform mapping for netmiko device types
    PLATFORM_MAP = {
        'ios': 'cisco_ios',
        'iosxe': 'cisco_xe', 
        'nxos': 'cisco_nxos'
    }
    
    # Platform detection patterns from "show version" output
    PLATFORM_PATTERNS = {
        'cisco_ios': [
            r'Cisco IOS Software',
            r'IOS \(tm\)',
            r'Cisco Internetwork Operating System Software'
        ],
        'cisco_xe': [
            r'Cisco IOS XE Software',
            r'IOS-XE',
            r'Cisco IOS-XE'
        ],
        'cisco_nxos': [
            r'Cisco Nexus Operating System',
            r'NX-OS',
            r'system:\s+version\s+\d+\.\d+'
        ]
    }
    
    def __init__(self):
        """Initialize the SSH Manager."""
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    def connect_device(self, host: str, platform: str, auth_params: dict) -> tuple:
        """Establish SSH connection to a network device with telnet fallback.
        
        Args:
            host: IP address or hostname of the device
            platform: Platform type (ios, iosxe, nxos) or 'auto' for detection
            auth_params: Dictionary containing authentication parameters
                        (username, password, ssh_key_file, etc.)
        
        Returns:
            Tuple of (ConnectHandler, connection_type) if successful, (None, None) if both fail
            connection_type is either 'ssh' or 'telnet'
            
        Raises:
            NetmikoAuthenticationException: If authentication fails on both SSH and telnet
            NetmikoTimeoutException: If both SSH and telnet connections time out
        """
        # First try SSH connection
        ssh_connection, ssh_error = self._try_ssh_connection(host, platform, auth_params)
        if ssh_connection:
            return ssh_connection, 'ssh'
        
        # If SSH fails, try telnet fallback
        self.logger.info(f"SSH connection failed for {host}, attempting telnet fallback...")
        telnet_connection, telnet_error = self._try_telnet_connection(host, platform, auth_params)
        if telnet_connection:
            return telnet_connection, 'telnet'
        
        # Both connections failed
        self.logger.error(f"Both SSH and telnet connections failed for {host}")
        self.logger.error(f"SSH error: {ssh_error}")
        self.logger.error(f"Telnet error: {telnet_error}")
        
        # Raise the more specific error (prefer authentication over timeout)
        if isinstance(ssh_error, NetmikoAuthenticationException) or isinstance(telnet_error, NetmikoAuthenticationException):
            raise NetmikoAuthenticationException(f"Authentication failed on both SSH and telnet for {host}")
        elif isinstance(ssh_error, NetmikoTimeoutException) or isinstance(telnet_error, NetmikoTimeoutException):
            raise NetmikoTimeoutException(f"Connection timeout on both SSH and telnet for {host}")
        else:
            return None, None
    
    def _try_ssh_connection(self, host: str, platform: str, auth_params: dict) -> tuple:
        """Attempt SSH connection to device.
        
        Returns:
            Tuple of (connection, error) - connection is None if failed
        """
        try:
            # Prepare connection parameters
            device_params = {
                'device_type': self.PLATFORM_MAP.get(platform, 'cisco_ios'),
                'host': host,
                'username': auth_params.get('username'),
                'password': auth_params.get('password'),
                'timeout': auth_params.get('timeout', 30),
                'session_timeout': auth_params.get('session_timeout', 60),
                'banner_timeout': auth_params.get('banner_timeout', 15),
                'conn_timeout': auth_params.get('conn_timeout', 10)
            }
            
            # Add SSH key if provided
            if auth_params.get('ssh_key_file'):
                device_params['use_keys'] = True
                device_params['key_file'] = auth_params['ssh_key_file']
            
            # Add host key checking settings
            if 'strict_host_key_check' in auth_params:
                device_params['allow_agent'] = not auth_params['strict_host_key_check']
                device_params['look_for_keys'] = not auth_params['strict_host_key_check']
            
            # Enable session logging if log file is configured
            log_file = auth_params.get('log_file')
            if log_file:
                # Create netmiko session log filename
                session_log_file = log_file.replace('.log', f'_netmiko_session_{host}.log')
                device_params['session_log'] = session_log_file
                self.logger.debug(f"Netmiko session logging enabled for {host}: {session_log_file}")
            
            self.logger.debug(f"Attempting SSH connection to {host} with platform {platform}")
            
            # Establish connection
            connection = ConnectHandler(**device_params)
            
            # If platform is auto, detect the actual platform
            if platform == 'auto':
                detected_platform = self.detect_platform(connection)
                if detected_platform and detected_platform != device_params['device_type']:
                    self.logger.info(f"Detected platform {detected_platform} for {host}, reconnecting...")
                    connection.disconnect()
                    device_params['device_type'] = detected_platform
                    connection = ConnectHandler(**device_params)
            
            self.logger.info(f"Successfully connected to {host} via SSH")
            return connection, None
            
        except Exception as e:
            self.logger.debug(f"SSH connection failed for {host}: {str(e)}")
            return None, e
    
    def _try_telnet_connection(self, host: str, platform: str, auth_params: dict) -> tuple:
        """Attempt telnet connection to device.
        
        Returns:
            Tuple of (connection, error) - connection is None if failed
        """
        try:
            # Map platform to telnet device type
            platform_telnet_map = {
                'ios': 'cisco_ios_telnet',
                'iosxe': 'cisco_xe_telnet', 
                'nxos': 'cisco_nxos_telnet',
                'auto': 'cisco_ios_telnet'  # Default for auto-detection
            }
            
            # Prepare telnet connection parameters
            device_params = {
                'device_type': platform_telnet_map.get(platform, 'cisco_ios_telnet'),
                'host': host,
                'username': auth_params.get('username'),
                'password': auth_params.get('password'),
                'timeout': auth_params.get('timeout', 30),
                'session_timeout': auth_params.get('session_timeout', 60),
                'banner_timeout': auth_params.get('banner_timeout', 15),
                'conn_timeout': auth_params.get('conn_timeout', 10)
            }
            
            # Enable session logging if log file is configured
            log_file = auth_params.get('log_file')
            if log_file:
                # Create netmiko session log filename
                session_log_file = log_file.replace('.log', f'_netmiko_telnet_session_{host}.log')
                device_params['session_log'] = session_log_file
                self.logger.debug(f"Netmiko telnet session logging enabled for {host}: {session_log_file}")
            
            self.logger.debug(f"Attempting telnet connection to {host}")
            
            # Establish telnet connection
            connection = ConnectHandler(**device_params)
            
            # If platform is auto, detect the actual platform
            if platform == 'auto':
                detected_platform = self.detect_platform(connection)
                if detected_platform:
                    # Convert detected platform to telnet equivalent
                    telnet_platform = detected_platform.replace('cisco_', 'cisco_').replace('_ios', '_ios_telnet').replace('_xe', '_xe_telnet').replace('_nxos', '_nxos_telnet')
                    if telnet_platform != device_params['device_type']:
                        self.logger.info(f"Detected platform {detected_platform} for {host}, reconnecting with telnet...")
                        connection.disconnect()
                        device_params['device_type'] = telnet_platform
                        connection = ConnectHandler(**device_params)
            
            self.logger.info(f"Successfully connected to {host} via telnet")
            return connection, None
            
        except Exception as e:
            self.logger.debug(f"Telnet connection failed for {host}: {str(e)}")
            return None, e
    
    def detect_platform(self, connection: ConnectHandler) -> Optional[str]:
        """Detect the platform type of a connected device.
        
        Args:
            connection: Active netmiko connection
            
        Returns:
            Detected platform string (cisco_ios, cisco_xe, cisco_nxos) or None
        """
        try:
            self.logger.debug("Detecting platform using 'show version' command")
            version_output = connection.send_command('show version', expect_string=r'#')
            
            # Check each platform pattern
            for platform, patterns in self.PLATFORM_PATTERNS.items():
                for pattern in patterns:
                    if re.search(pattern, version_output, re.IGNORECASE):
                        self.logger.info(f"Detected platform: {platform}")
                        return platform
            
            # Default to cisco_ios if no specific pattern matches
            self.logger.warning("Could not detect specific platform, defaulting to cisco_ios")
            return 'cisco_ios'
            
        except Exception as e:
            self.logger.error(f"Platform detection failed: {str(e)}")
            return None
    
    def execute_command(self, connection: ConnectHandler, command: str, timeout: int = 30) -> Optional[str]:
        """Execute a command on the connected device.
        
        Args:
            connection: Active netmiko connection
            command: Command to execute
            timeout: Command timeout in seconds (default: 30)
            
        Returns:
            Command output as string, or None if execution fails
        """
        try:
            self.logger.debug(f"Executing command: {command}")
            
            # Use send_command with configurable timeout
            # Some commands like 'show processes memory' can take longer
            output = connection.send_command(
                command, 
                read_timeout=timeout,
                cmd_verify=False  # Disable command verification for faster execution
            )
            
            self.logger.debug(f"Command executed successfully, output length: {len(output)} characters")
            return output
            
        except Exception as e:
            # Log the specific error but don't treat it as fatal for inventory collection
            error_msg = str(e)
            if "Pattern not detected" in error_msg:
                self.logger.debug(f"Command '{command}' timed out or pattern not detected - this is non-critical for inventory")
            else:
                self.logger.warning(f"Command execution failed for '{command}': {error_msg}")
            return None
    
    def disconnect(self, connection: ConnectHandler) -> None:
        """Disconnect from the device.
        
        Args:
            connection: Active netmiko connection to disconnect
        """
        try:
            if connection and hasattr(connection, 'is_alive') and connection.is_alive():
                connection.disconnect()
                self.logger.debug("Connection disconnected successfully")
        except Exception as e:
            self.logger.warning(f"Error during disconnect: {str(e)}")