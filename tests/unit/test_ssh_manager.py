#!/usr/bin/env python3
"""
Unit tests for SSH Manager Module

Tests SSH connection management functionality including platform detection,
connection failures, and command execution with mocked netmiko connections.

Author: Mark Oldham
Version: 1.0.0
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from cdp_walker.network.ssh_manager import SSHManager
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException


class TestSSHManager(unittest.TestCase):
    """Test cases for SSH Manager functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.ssh_manager = SSHManager()
        self.auth_params = {
            'username': 'testuser',
            'password': 'testpass',
            'timeout': 30,
            'session_timeout': 60,
            'banner_timeout': 15,
            'conn_timeout': 10
        }

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_success_ios(self, mock_connect_handler):
        """Test successful connection to IOS device."""
        # Requirements: 2.1, 4.2
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        result = self.ssh_manager.connect_device('192.168.1.1', 'ios', self.auth_params)
        
        # Verify connection was established
        self.assertIsNotNone(result)
        self.assertEqual(result[0], mock_connection)  # First element is the connection
        self.assertEqual(result[1], 'ssh')  # Second element is the connection type
        
        # Verify correct parameters were passed to ConnectHandler
        mock_connect_handler.assert_called_once()
        call_args = mock_connect_handler.call_args[1]
        self.assertEqual(call_args['device_type'], 'cisco_ios')
        self.assertEqual(call_args['host'], '192.168.1.1')
        self.assertEqual(call_args['username'], 'testuser')
        self.assertEqual(call_args['password'], 'testpass')
        self.assertEqual(call_args['timeout'], 30)

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_success_iosxe(self, mock_connect_handler):
        """Test successful connection to IOS-XE device."""
        # Requirements: 2.1, 4.2
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        result = self.ssh_manager.connect_device('10.0.0.1', 'iosxe', self.auth_params)
        
        self.assertIsNotNone(result)
        call_args = mock_connect_handler.call_args[1]
        self.assertEqual(call_args['device_type'], 'cisco_xe')

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_success_nxos(self, mock_connect_handler):
        """Test successful connection to NX-OS device."""
        # Requirements: 2.1, 4.2
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        result = self.ssh_manager.connect_device('172.16.1.1', 'nxos', self.auth_params)
        
        self.assertIsNotNone(result)
        call_args = mock_connect_handler.call_args[1]
        self.assertEqual(call_args['device_type'], 'cisco_nxos')

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_with_ssh_key(self, mock_connect_handler):
        """Test connection with SSH key authentication."""
        # Requirements: 2.1, 4.2
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        auth_params_with_key = self.auth_params.copy()
        auth_params_with_key['ssh_key_file'] = '/path/to/key.pem'
        
        result = self.ssh_manager.connect_device('192.168.1.1', 'ios', auth_params_with_key)
        
        self.assertIsNotNone(result)
        call_args = mock_connect_handler.call_args[1]
        self.assertTrue(call_args['use_keys'])
        self.assertEqual(call_args['key_file'], '/path/to/key.pem')

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_with_strict_host_key_check(self, mock_connect_handler):
        """Test connection with strict host key checking."""
        # Requirements: 2.1, 4.2
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        auth_params_strict = self.auth_params.copy()
        auth_params_strict['strict_host_key_check'] = True
        
        result = self.ssh_manager.connect_device('192.168.1.1', 'ios', auth_params_strict)
        
        self.assertIsNotNone(result)
        call_args = mock_connect_handler.call_args[1]
        self.assertFalse(call_args['allow_agent'])
        self.assertFalse(call_args['look_for_keys'])

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_with_session_logging(self, mock_connect_handler):
        """Test connection with session logging enabled."""
        # Requirements: 2.1, 4.2
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        auth_params_log = self.auth_params.copy()
        auth_params_log['log_file'] = '/path/to/debug.log'
        
        result = self.ssh_manager.connect_device('192.168.1.1', 'ios', auth_params_log)
        
        self.assertIsNotNone(result)
        call_args = mock_connect_handler.call_args[1]
        self.assertIn('session_log', call_args)
        self.assertIn('netmiko_session_192.168.1.1.log', call_args['session_log'])

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_authentication_failure(self, mock_connect_handler):
        """Test connection failure due to authentication error."""
        # Requirements: 4.2
        mock_connect_handler.side_effect = NetmikoAuthenticationException("Authentication failed")
        
        with self.assertRaises(NetmikoAuthenticationException):
            self.ssh_manager.connect_device('192.168.1.1', 'ios', self.auth_params)

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_timeout_failure(self, mock_connect_handler):
        """Test connection failure due to timeout."""
        # Requirements: 4.2
        mock_connect_handler.side_effect = NetmikoTimeoutException("Connection timed out")
        
        with self.assertRaises(NetmikoTimeoutException):
            self.ssh_manager.connect_device('192.168.1.1', 'ios', self.auth_params)

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_general_failure(self, mock_connect_handler):
        """Test connection failure due to general error."""
        # Requirements: 4.2
        mock_connect_handler.side_effect = Exception("Network unreachable")
        
        result = self.ssh_manager.connect_device('192.168.1.1', 'ios', self.auth_params)
        
        # Should return (None, None) for general failures
        self.assertEqual(result, (None, None))

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_auto_platform_detection(self, mock_connect_handler):
        """Test connection with automatic platform detection."""
        # Requirements: 4.1, 4.3
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        # Mock the detect_platform method to return cisco_xe
        with patch.object(self.ssh_manager, 'detect_platform', return_value='cisco_xe'):
            # Mock disconnect and reconnect for platform change
            mock_connection.disconnect = Mock()
            
            # First call returns initial connection, second call returns reconnected
            mock_connect_handler.side_effect = [mock_connection, mock_connection]
            
            result = self.ssh_manager.connect_device('192.168.1.1', 'auto', self.auth_params)
            
            self.assertIsNotNone(result)
            # Should be called twice - initial connection and reconnection with detected platform
            self.assertEqual(mock_connect_handler.call_count, 2)
            
            # Second call should use detected platform
            second_call_args = mock_connect_handler.call_args_list[1][1]
            self.assertEqual(second_call_args['device_type'], 'cisco_xe')

    def test_detect_platform_ios(self):
        """Test platform detection for IOS devices."""
        # Requirements: 4.1, 4.3
        mock_connection = Mock()
        ios_version_output = """
Cisco IOS Software, C2960X Software (C2960X-UNIVERSALK9-M), Version 15.2(4)E7
Technical Support: http://www.cisco.com/techsupport
Copyright (c) 1986-2018 by Cisco Systems, Inc.
Compiled Tue 18-Sep-18 13:20 by prod_rel_team
        """
        mock_connection.send_command.return_value = ios_version_output
        
        result = self.ssh_manager.detect_platform(mock_connection)
        
        self.assertEqual(result, 'cisco_ios')
        mock_connection.send_command.assert_called_once_with('show version', expect_string=r'#')

    def test_detect_platform_iosxe(self):
        """Test platform detection for IOS-XE devices."""
        # Requirements: 4.1, 4.3
        mock_connection = Mock()
        # Use output that clearly identifies IOS-XE without IOS patterns
        iosxe_version_output = """
Cisco IOS XE Software, Version 16.09.04
Cisco IOS-XE Software [Fuji], Catalyst L3 Switch Software (CAT9K_LITE_IOSXE)
Technical Support: http://www.cisco.com/techsupport
Copyright (c) 1986-2019 by Cisco Systems, Inc.
        """
        mock_connection.send_command.return_value = iosxe_version_output
        
        result = self.ssh_manager.detect_platform(mock_connection)
        
        self.assertEqual(result, 'cisco_xe')

    def test_detect_platform_nxos(self):
        """Test platform detection for NX-OS devices."""
        # Requirements: 4.1, 4.3
        mock_connection = Mock()
        nxos_version_output = """
Cisco Nexus Operating System (NX-OS) Software
TAC support: http://www.cisco.com/tac
Copyright (C) 2002-2019, Cisco and/or its affiliates.
All rights reserved.
        """
        mock_connection.send_command.return_value = nxos_version_output
        
        result = self.ssh_manager.detect_platform(mock_connection)
        
        self.assertEqual(result, 'cisco_nxos')

    def test_detect_platform_unknown_defaults_to_ios(self):
        """Test platform detection defaults to IOS for unknown platforms."""
        # Requirements: 4.1, 4.3
        mock_connection = Mock()
        unknown_version_output = """
Some Unknown Network Operating System
Version 1.0.0
        """
        mock_connection.send_command.return_value = unknown_version_output
        
        result = self.ssh_manager.detect_platform(mock_connection)
        
        self.assertEqual(result, 'cisco_ios')

    def test_detect_platform_command_failure(self):
        """Test platform detection when show version command fails."""
        # Requirements: 4.1, 4.3
        mock_connection = Mock()
        mock_connection.send_command.side_effect = Exception("Command failed")
        
        result = self.ssh_manager.detect_platform(mock_connection)
        
        self.assertIsNone(result)

    def test_execute_command_success(self):
        """Test successful command execution."""
        # Requirements: 3.1
        mock_connection = Mock()
        expected_output = "Device ID: SWITCH-01\nIP address: 192.168.1.10"
        mock_connection.send_command.return_value = expected_output
        
        result = self.ssh_manager.execute_command(mock_connection, 'show cdp neighbors detail')
        
        self.assertEqual(result, expected_output)
        mock_connection.send_command.assert_called_once_with(
            'show cdp neighbors detail',
            read_timeout=30,
            cmd_verify=False
        )

    def test_execute_command_with_custom_timeout(self):
        """Test command execution with custom timeout."""
        # Requirements: 3.1
        mock_connection = Mock()
        expected_output = "Command output"
        mock_connection.send_command.return_value = expected_output
        
        result = self.ssh_manager.execute_command(mock_connection, 'show processes memory', timeout=60)
        
        self.assertEqual(result, expected_output)
        mock_connection.send_command.assert_called_once_with(
            'show processes memory',
            read_timeout=60,
            cmd_verify=False
        )

    def test_execute_command_timeout_failure(self):
        """Test command execution timeout (non-critical failure)."""
        # Requirements: 3.1
        mock_connection = Mock()
        mock_connection.send_command.side_effect = Exception("Pattern not detected")
        
        result = self.ssh_manager.execute_command(mock_connection, 'show cdp neighbors detail')
        
        # Should return None for timeouts but not raise exception
        self.assertIsNone(result)

    def test_execute_command_general_failure(self):
        """Test command execution with general failure."""
        # Requirements: 3.1
        mock_connection = Mock()
        mock_connection.send_command.side_effect = Exception("Connection lost")
        
        result = self.ssh_manager.execute_command(mock_connection, 'show cdp neighbors detail')
        
        # Should return None for failures
        self.assertIsNone(result)

    def test_disconnect_success(self):
        """Test successful disconnection."""
        # Requirements: 2.1
        mock_connection = Mock()
        mock_connection.is_alive.return_value = True
        mock_connection.disconnect = Mock()
        
        self.ssh_manager.disconnect(mock_connection)
        
        mock_connection.disconnect.assert_called_once()

    def test_disconnect_already_disconnected(self):
        """Test disconnection when connection is already closed."""
        # Requirements: 2.1
        mock_connection = Mock()
        mock_connection.is_alive.return_value = False
        mock_connection.disconnect = Mock()
        
        self.ssh_manager.disconnect(mock_connection)
        
        # Should not call disconnect if connection is not alive
        mock_connection.disconnect.assert_not_called()

    def test_disconnect_no_is_alive_method(self):
        """Test disconnection when connection doesn't have is_alive method."""
        # Requirements: 2.1
        mock_connection = Mock()
        # Remove is_alive method to simulate older netmiko versions
        del mock_connection.is_alive
        mock_connection.disconnect = Mock()
        
        self.ssh_manager.disconnect(mock_connection)
        
        # Should not call disconnect if is_alive method doesn't exist
        mock_connection.disconnect.assert_not_called()

    def test_disconnect_failure(self):
        """Test disconnection failure handling."""
        # Requirements: 2.1
        mock_connection = Mock()
        mock_connection.is_alive.return_value = True
        mock_connection.disconnect.side_effect = Exception("Disconnect failed")
        
        # Should not raise exception, just log warning
        self.ssh_manager.disconnect(mock_connection)

    def test_disconnect_none_connection(self):
        """Test disconnection with None connection."""
        # Requirements: 2.1
        # Should handle None gracefully without errors
        self.ssh_manager.disconnect(None)

    def test_platform_map_coverage(self):
        """Test that all supported platforms are mapped correctly."""
        # Requirements: 4.1, 4.3
        expected_mappings = {
            'ios': 'cisco_ios',
            'iosxe': 'cisco_xe',
            'nxos': 'cisco_nxos'
        }
        
        self.assertEqual(self.ssh_manager.PLATFORM_MAP, expected_mappings)

    def test_platform_patterns_coverage(self):
        """Test that platform detection patterns are comprehensive."""
        # Requirements: 4.1, 4.3
        # Verify all netmiko device types have detection patterns
        expected_platforms = ['cisco_ios', 'cisco_xe', 'cisco_nxos']
        
        for platform in expected_platforms:
            self.assertIn(platform, self.ssh_manager.PLATFORM_PATTERNS)
            self.assertIsInstance(self.ssh_manager.PLATFORM_PATTERNS[platform], list)
            self.assertGreater(len(self.ssh_manager.PLATFORM_PATTERNS[platform]), 0)

    @patch('cdp_walker.network.ssh_manager.ConnectHandler')
    def test_connect_device_unknown_platform_defaults_to_ios(self, mock_connect_handler):
        """Test connection with unknown platform defaults to cisco_ios."""
        # Requirements: 4.1, 4.3
        mock_connection = Mock()
        mock_connect_handler.return_value = mock_connection
        
        result = self.ssh_manager.connect_device('192.168.1.1', 'unknown_platform', self.auth_params)
        
        self.assertIsNotNone(result)
        call_args = mock_connect_handler.call_args[1]
        self.assertEqual(call_args['device_type'], 'cisco_ios')


if __name__ == '__main__':
    unittest.main()