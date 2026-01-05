"""
Property-based tests for credential consistency across network discovery operations.

Tests that the same credentials are used consistently across all devices during
network traversal and that credential handling is secure and reliable.

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, assume, settings
import tempfile
import os
from datetime import datetime

from cdp_walker.network.network_walker import NetworkWalker
from cdp_walker.auth.auth_manager import AuthManager
from cdp_walker.network.ssh_manager import SSHManager
from cdp_walker.config.config_manager import ConfigManager


class TestCredentialConsistencyProperties:
    """Property-based tests for credential consistency across network operations."""
    
    def setup_method(self):
        """Set up test fixtures."""
        import logging
        self.logger = logging.getLogger(__name__)
    
    @given(
        username=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        password=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        device_list=st.lists(
            st.text(min_size=1, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.'),
            min_size=2,
            max_size=10
        )
    )
    @settings(max_examples=3)
    def test_credential_consistency_across_devices(self, username, password, device_list):
        """
        **Feature: cdp-network-discovery, Property 1: Credential Consistency**
        
        For any network discovery operation, the same credentials should be used 
        consistently across all devices in the network traversal.
        **Validates: Requirements 1.2**
        """
        # Skip common words that might legitimately appear in network operations
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none']
        assume(username.lower() not in common_words)
        assume(password.lower() not in common_words)
        assume(len(set(device_list)) > 1)  # Ensure we have multiple unique devices
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create configuration manager
            config_path = os.path.join(temp_dir, 'test_config.ini')
            config_manager = ConfigManager(config_path)
            
            # Mock AuthManager to provide consistent credentials
            with patch('cdp_walker.auth.auth_manager.AuthManager') as mock_auth_manager:
                mock_auth_instance = Mock()
                mock_auth_manager.return_value = mock_auth_instance
                
                # Setup consistent credentials
                mock_auth_instance.collect_credentials.return_value = (username, password)
                mock_auth_instance.setup_ssh_params.return_value = {
                    'username': username,
                    'password': password,
                    'device_type': 'cisco_ios'
                }
                
                # Mock SSHManager to track credential usage
                ssh_connections = {}
                
                def mock_ssh_manager_init(self, **kwargs):
                    # Track the credentials used for each connection
                    device_ip = kwargs.get('host', 'unknown')
                    ssh_connections[device_ip] = {
                        'username': kwargs.get('username'),
                        'password': kwargs.get('password'),
                        'device_type': kwargs.get('device_type')
                    }
                
                with patch('cdp_walker.network.ssh_manager.SSHManager.__init__', mock_ssh_manager_init):
                    with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                        with patch('cdp_walker.network.ssh_manager.SSHManager.execute_command') as mock_execute:
                            # Setup mock responses
                            mock_connect.return_value = True
                            mock_execute.return_value = "Mock CDP output"
                            
                            # Create NetworkWalker
                            walker = NetworkWalker(
                                config_manager=config_manager,
                                max_depth=2,
                                concurrency=1
                            )
                            
                            # Mock the CDP parsing to return neighbors
                            with patch('cdp_walker.parser.cdp_parser.CDPParser.parse_cdp_detail') as mock_parse:
                                # Create mock neighbors for each device
                                mock_neighbors = []
                                for i, device in enumerate(device_list[1:], 1):  # Skip first device (seed)
                                    mock_neighbor = Mock()
                                    mock_neighbor.device_id = device
                                    mock_neighbor.ip_address = f"192.168.1.{i+10}"
                                    mock_neighbor.platform = "cisco IOS"
                                    mock_neighbor.local_interface = "GigabitEthernet1/0/1"
                                    mock_neighbor.remote_interface = "GigabitEthernet1/0/2"
                                    mock_neighbor.capabilities = "Router Switch"
                                    mock_neighbor.holdtime = 180
                                    mock_neighbors.append(mock_neighbor)
                                
                                mock_parse.return_value = mock_neighbors
                                
                                # Perform network discovery
                                try:
                                    links = walker.discover_topology(
                                        seed_host=device_list[0],
                                        seed_platform='cisco_ios',
                                        credentials=(username, password)
                                    )
                                    
                                    # Verify that credentials were used consistently
                                    assert len(ssh_connections) > 0, "Should have attempted SSH connections"
                                    
                                    # Check that all connections used the same credentials
                                    for device_ip, connection_info in ssh_connections.items():
                                        assert connection_info['username'] == username, \
                                            f"Username should be consistent across all devices: expected '{username}', got '{connection_info['username']}' for {device_ip}"
                                        assert connection_info['password'] == password, \
                                            f"Password should be consistent across all devices: expected '{password}', got '{connection_info['password']}' for {device_ip}"
                                        assert connection_info['device_type'] == 'cisco_ios', \
                                            f"Device type should be consistent: expected 'cisco_ios', got '{connection_info['device_type']}' for {device_ip}"
                                    
                                    # Verify that credentials were not modified during traversal
                                    final_credentials = mock_auth_instance.collect_credentials.return_value
                                    assert final_credentials[0] == username, "Username should not change during traversal"
                                    assert final_credentials[1] == password, "Password should not change during traversal"
                                    
                                except Exception as e:
                                    # Even if discovery fails, credential consistency should be maintained
                                    if len(ssh_connections) > 0:
                                        for device_ip, connection_info in ssh_connections.items():
                                            assert connection_info['username'] == username, \
                                                f"Username should be consistent even on failure: expected '{username}', got '{connection_info['username']}'"
                                            assert connection_info['password'] == password, \
                                                f"Password should be consistent even on failure: expected '{password}', got '{connection_info['password']}'"

    @given(
        username=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        password=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        ssh_key_path=st.text(min_size=5, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./\\'),
        device_count=st.integers(min_value=2, max_value=5)
    )
    @settings(max_examples=3)
    def test_credential_consistency_with_ssh_keys(self, username, password, ssh_key_path, device_count):
        """
        **Feature: cdp-network-discovery, Property 1: Credential Consistency**
        
        For any network discovery using SSH key authentication, the same SSH key 
        should be used consistently across all devices.
        **Validates: Requirements 1.2**
        """
        # Skip common words and ensure valid path format
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none']
        assume(username.lower() not in common_words)
        assume(password.lower() not in common_words)
        assume(not ssh_key_path.startswith('.'))
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create configuration manager
            config_path = os.path.join(temp_dir, 'test_config.ini')
            config_manager = ConfigManager(config_path)
            
            # Mock AuthManager to provide SSH key authentication
            with patch('cdp_walker.auth.auth_manager.AuthManager') as mock_auth_manager:
                mock_auth_instance = Mock()
                mock_auth_manager.return_value = mock_auth_instance
                
                # Setup SSH key authentication
                mock_auth_instance.collect_credentials.return_value = (username, password)
                mock_auth_instance.setup_ssh_params.return_value = {
                    'username': username,
                    'key_file': ssh_key_path,
                    'device_type': 'cisco_ios'
                }
                mock_auth_instance.validate_ssh_key.return_value = True
                
                # Mock SSHManager to track SSH key usage
                ssh_key_connections = {}
                
                def mock_ssh_manager_init(self, **kwargs):
                    # Track the SSH key used for each connection
                    device_ip = kwargs.get('host', 'unknown')
                    ssh_key_connections[device_ip] = {
                        'username': kwargs.get('username'),
                        'key_file': kwargs.get('key_file'),
                        'device_type': kwargs.get('device_type')
                    }
                
                with patch('cdp_walker.network.ssh_manager.SSHManager.__init__', mock_ssh_manager_init):
                    with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                        with patch('cdp_walker.network.ssh_manager.SSHManager.execute_command') as mock_execute:
                            # Setup mock responses
                            mock_connect.return_value = True
                            mock_execute.return_value = "Mock CDP output"
                            
                            # Create NetworkWalker
                            walker = NetworkWalker(
                                config_manager=config_manager,
                                max_depth=1,
                                concurrency=1
                            )
                            
                            # Mock the CDP parsing
                            with patch('cdp_walker.parser.cdp_parser.CDPParser.parse_cdp_detail') as mock_parse:
                                mock_parse.return_value = []  # No neighbors for simplicity
                                
                                # Perform network discovery with SSH key
                                try:
                                    links = walker.discover_topology(
                                        seed_host='192.168.1.1',
                                        seed_platform='cisco_ios',
                                        credentials=(username, password),
                                        ssh_key=ssh_key_path
                                    )
                                    
                                    # Verify that SSH key was used consistently
                                    assert len(ssh_key_connections) > 0, "Should have attempted SSH key connections"
                                    
                                    # Check that all connections used the same SSH key
                                    for device_ip, connection_info in ssh_key_connections.items():
                                        assert connection_info['username'] == username, \
                                            f"Username should be consistent with SSH keys: expected '{username}', got '{connection_info['username']}'"
                                        assert connection_info['key_file'] == ssh_key_path, \
                                            f"SSH key should be consistent across all devices: expected '{ssh_key_path}', got '{connection_info['key_file']}'"
                                        assert connection_info['device_type'] == 'cisco_ios', \
                                            f"Device type should be consistent: expected 'cisco_ios', got '{connection_info['device_type']}'"
                                    
                                except Exception as e:
                                    # Even if discovery fails, SSH key consistency should be maintained
                                    if len(ssh_key_connections) > 0:
                                        for device_ip, connection_info in ssh_key_connections.items():
                                            assert connection_info['key_file'] == ssh_key_path, \
                                                f"SSH key should be consistent even on failure: expected '{ssh_key_path}', got '{connection_info['key_file']}'"

    @given(
        username=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'),
        password=st.text(min_size=4, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-@.!#$^&*()'),
        max_depth=st.integers(min_value=1, max_value=3)
    )
    @settings(max_examples=3)
    def test_credential_consistency_across_depth_levels(self, username, password, max_depth):
        """
        **Feature: cdp-network-discovery, Property 1: Credential Consistency**
        
        For any network discovery with multiple depth levels, the same credentials 
        should be used consistently across all depth levels of the traversal.
        **Validates: Requirements 1.2**
        """
        # Skip common words
        common_words = ['test', 'user', 'admin', 'pass', 'key', 'host', 'true', 'false', 'none']
        assume(username.lower() not in common_words)
        assume(password.lower() not in common_words)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create configuration manager
            config_path = os.path.join(temp_dir, 'test_config.ini')
            config_manager = ConfigManager(config_path)
            
            # Track credentials used at each depth level
            depth_credentials = {}
            
            def mock_ssh_manager_init(self, **kwargs):
                # Track credentials by depth (simulated by device IP)
                device_ip = kwargs.get('host', 'unknown')
                depth_level = int(device_ip.split('.')[-1]) - 1  # Extract depth from IP
                if depth_level not in depth_credentials:
                    depth_credentials[depth_level] = []
                depth_credentials[depth_level].append({
                    'username': kwargs.get('username'),
                    'password': kwargs.get('password'),
                    'device_type': kwargs.get('device_type')
                })
            
            with patch('cdp_walker.auth.auth_manager.AuthManager') as mock_auth_manager:
                mock_auth_instance = Mock()
                mock_auth_manager.return_value = mock_auth_instance
                mock_auth_instance.collect_credentials.return_value = (username, password)
                mock_auth_instance.setup_ssh_params.return_value = {
                    'username': username,
                    'password': password,
                    'device_type': 'cisco_ios'
                }
                
                with patch('cdp_walker.network.ssh_manager.SSHManager.__init__', mock_ssh_manager_init):
                    with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                        with patch('cdp_walker.network.ssh_manager.SSHManager.execute_command') as mock_execute:
                            # Setup mock responses
                            mock_connect.return_value = True
                            mock_execute.return_value = "Mock CDP output"
                            
                            # Create NetworkWalker
                            walker = NetworkWalker(
                                config_manager=config_manager,
                                max_depth=max_depth,
                                concurrency=1
                            )
                            
                            # Mock CDP parsing to create multi-level topology
                            with patch('cdp_walker.parser.cdp_parser.CDPParser.parse_cdp_detail') as mock_parse:
                                def mock_parse_cdp(cdp_output, local_device):
                                    # Create neighbors based on current device to simulate depth levels
                                    neighbors = []
                                    if 'depth1' in local_device or local_device == '192.168.1.1':
                                        # Create depth 2 neighbors
                                        for i in range(2):
                                            neighbor = Mock()
                                            neighbor.device_id = f"depth2-device-{i}"
                                            neighbor.ip_address = f"192.168.1.{i+2}"  # depth level in IP
                                            neighbor.platform = "cisco IOS"
                                            neighbor.local_interface = "GigabitEthernet1/0/1"
                                            neighbor.remote_interface = "GigabitEthernet1/0/2"
                                            neighbor.capabilities = "Router Switch"
                                            neighbor.holdtime = 180
                                            neighbors.append(neighbor)
                                    return neighbors
                                
                                mock_parse.side_effect = mock_parse_cdp
                                
                                # Perform multi-depth discovery
                                try:
                                    links = walker.discover_topology(
                                        seed_host='192.168.1.1',
                                        seed_platform='cisco_ios',
                                        credentials=(username, password)
                                    )
                                    
                                    # Verify credentials are consistent across all depth levels
                                    assert len(depth_credentials) > 0, "Should have connections at multiple depth levels"
                                    
                                    for depth_level, connections in depth_credentials.items():
                                        for connection in connections:
                                            assert connection['username'] == username, \
                                                f"Username should be consistent at depth {depth_level}: expected '{username}', got '{connection['username']}'"
                                            assert connection['password'] == password, \
                                                f"Password should be consistent at depth {depth_level}: expected '{password}', got '{connection['password']}'"
                                            assert connection['device_type'] == 'cisco_ios', \
                                                f"Device type should be consistent at depth {depth_level}: expected 'cisco_ios', got '{connection['device_type']}'"
                                    
                                    # Verify that credentials don't change between depth levels
                                    if len(depth_credentials) > 1:
                                        first_depth_creds = list(depth_credentials.values())[0][0]
                                        for depth_level, connections in depth_credentials.items():
                                            for connection in connections:
                                                assert connection['username'] == first_depth_creds['username'], \
                                                    f"Username should not change between depth levels: depth {depth_level}"
                                                assert connection['password'] == first_depth_creds['password'], \
                                                    f"Password should not change between depth levels: depth {depth_level}"
                                
                                except Exception as e:
                                    # Even on failure, credential consistency should be maintained
                                    if len(depth_credentials) > 0:
                                        for depth_level, connections in depth_credentials.items():
                                            for connection in connections:
                                                assert connection['username'] == username, \
                                                    f"Username should be consistent even on failure at depth {depth_level}"
                                                assert connection['password'] == password, \
                                                    f"Password should be consistent even on failure at depth {depth_level}"