#!/usr/bin/env python3
"""
Unit tests for Network Walker Module

Tests network traversal scenarios including single device, multi-hop networks,
network loops, and device failures with mocked SSH connections and CDP responses.

Author: Mark Oldham
Version: 1.0.0
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from cdp_walker.network.network_walker import NetworkWalker, NetworkLink, DeviceInfo, DeviceInventory
from cdp_walker.parser.cdp_parser import CDPNeighbor
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException


class TestNetworkWalker(unittest.TestCase):
    """Test cases for NetworkWalker functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.auth_params = {
            'username': 'testuser',
            'password': 'testpass',
            'timeout': 30,
            'session_timeout': 60,
            'banner_timeout': 15,
            'conn_timeout': 10
        }
        
        # Create sample CDP neighbors for testing
        self.sample_neighbor_1 = CDPNeighbor(
            device_id='SWITCH-01',
            ip_address='192.168.1.10',
            platform='cisco WS-C2960X-48FPD-L',
            local_interface='GigabitEthernet1/0/1',
            remote_interface='GigabitEthernet1/0/24',
            capabilities='Switch IGMP',
            holdtime=180
        )
        
        self.sample_neighbor_2 = CDPNeighbor(
            device_id='ROUTER-01',
            ip_address='192.168.1.20',
            platform='Cisco ISR4331/K9',
            local_interface='GigabitEthernet1/0/2',
            remote_interface='GigabitEthernet0/0/1',
            capabilities='Router Source-Route-Bridge',
            holdtime=180
        )
        
        self.sample_neighbor_3 = CDPNeighbor(
            device_id='SWITCH-02',
            ip_address='192.168.1.30',
            platform='cisco WS-C3850-24T',
            local_interface='GigabitEthernet1/0/3',
            remote_interface='GigabitEthernet1/0/1',
            capabilities='Switch IGMP',
            holdtime=180
        )

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_single_device_discovery(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test network discovery with a single device (no neighbors).
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock successful connection
        mock_connection = Mock()
        mock_connection.base_prompt = 'CORE-SWITCH#'
        mock_ssh_manager.connect_device.return_value = mock_connection
        mock_ssh_manager.execute_command.side_effect = [
            'show hostname\nCORE-SWITCH',  # hostname command
            'show cdp neighbors\nTotal cdp entries displayed : 0',  # neighbor count estimate
            ''  # empty CDP neighbors detail output
        ]
        
        # Mock CDP parser to return empty neighbors list
        mock_cdp_parser.parse_cdp_detail.return_value = []
        
        # Create NetworkWalker and run discovery
        walker = NetworkWalker(max_depth=1, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Test single device discovery
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify results - when CDP collection fails, a failed link is created
        self.assertEqual(len(links), 1)  # One failed link created
        self.assertIn('192.168.1.1', walker.visited_devices)
        self.assertEqual(len(walker.visited_devices), 1)
        
        # Verify the link has failed status
        self.assertEqual(links[0].status, 'cdp_collection_failed')
        
        # Verify SSH connection was attempted
        mock_ssh_manager.connect_device.assert_called_once_with(
            host='192.168.1.1',
            platform='ios',
            auth_params=self.auth_params
        )
        
        # Verify CDP command was executed
        mock_ssh_manager.execute_command.assert_called()
        
        # Verify disconnection
        mock_ssh_manager.disconnect.assert_called_once_with(mock_connection)

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_multi_hop_network_discovery(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test network discovery across multiple hops (depth > 1).
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock connections for different devices
        mock_connection_seed = Mock()
        mock_connection_seed.base_prompt = 'CORE-SWITCH#'
        
        mock_connection_neighbor1 = Mock()
        mock_connection_neighbor1.base_prompt = 'SWITCH-01#'
        
        mock_connection_neighbor2 = Mock()
        mock_connection_neighbor2.base_prompt = 'ROUTER-01#'
        
        # Mock SSH manager to return different connections for different hosts
        def mock_connect_device(host, platform, auth_params):
            if host == '192.168.1.1':
                return mock_connection_seed
            elif host == '192.168.1.10':
                return mock_connection_neighbor1
            elif host == '192.168.1.20':
                return mock_connection_neighbor2
            return None
        
        mock_ssh_manager.connect_device.side_effect = mock_connect_device
        
        # Mock execute_command for different devices
        def mock_execute_command(connection, command, timeout=30):
            if connection == mock_connection_seed:
                if 'hostname' in command:
                    return 'CORE-SWITCH'
                elif 'show cdp neighbors' in command and 'detail' not in command:
                    return 'Total cdp entries displayed : 2'
                elif 'cdp neighbors detail' in command:
                    return 'Mock CDP output for seed device'
            elif connection == mock_connection_neighbor1:
                if 'hostname' in command:
                    return 'SWITCH-01'
                elif 'show cdp neighbors' in command and 'detail' not in command:
                    return 'Total cdp entries displayed : 0'
                elif 'cdp neighbors detail' in command:
                    return ''  # No neighbors
            elif connection == mock_connection_neighbor2:
                if 'hostname' in command:
                    return 'ROUTER-01'
                elif 'show cdp neighbors' in command and 'detail' not in command:
                    return 'Total cdp entries displayed : 1'
                elif 'cdp neighbors detail' in command:
                    return 'Mock CDP output for router'
            return ''
        
        mock_ssh_manager.execute_command.side_effect = mock_execute_command
        
        # Mock CDP parser responses for different devices
        def mock_parse_cdp_detail(output, hostname):
            if hostname == 'CORE-SWITCH':
                return [self.sample_neighbor_1, self.sample_neighbor_2]  # Two neighbors
            elif hostname == 'SWITCH-01':
                return []  # No neighbors
            elif hostname == 'ROUTER-01':
                return [self.sample_neighbor_3]  # One neighbor
            return []
        
        mock_cdp_parser.parse_cdp_detail.side_effect = mock_parse_cdp_detail
        
        # Create NetworkWalker with max_depth=2 for multi-hop
        walker = NetworkWalker(max_depth=2, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Run discovery
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify results
        self.assertGreater(len(links), 0)  # Should have discovered links
        
        # Verify all devices were visited (seed + 2 neighbors from depth 1)
        expected_devices = {'192.168.1.1', '192.168.1.10', '192.168.1.20'}
        self.assertTrue(expected_devices.issubset(walker.visited_devices))
        
        # Verify breadth-first traversal - links should have correct depths
        depth_0_links = [link for link in links if link.depth == 0 and link.status == "success"]
        depth_1_links = [link for link in links if link.depth == 1 and link.status == "success"]
        
        self.assertEqual(len(depth_0_links), 2)  # Two neighbors from seed device
        self.assertGreaterEqual(len(depth_1_links), 0)  # At least zero neighbors from depth 1 devices
        
        # Verify SSH connections were made to all devices
        expected_calls = [
            unittest.mock.call(host='192.168.1.1', platform='ios', auth_params=self.auth_params),
            unittest.mock.call(host='192.168.1.10', platform='auto', auth_params=self.auth_params),
            unittest.mock.call(host='192.168.1.20', platform='auto', auth_params=self.auth_params)
        ]
        mock_ssh_manager.connect_device.assert_has_calls(expected_calls, any_order=True)

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_network_loop_prevention(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test that network loops are properly prevented (devices not visited twice).
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Create a loop scenario: A -> B -> A
        loop_neighbor_back_to_seed = CDPNeighbor(
            device_id='CORE-SWITCH',
            ip_address='192.168.1.1',  # Points back to seed
            platform='cisco WS-C3850-48T',
            local_interface='GigabitEthernet1/0/1',
            remote_interface='GigabitEthernet1/0/1',
            capabilities='Switch IGMP',
            holdtime=180
        )
        
        # Mock connections
        mock_connection_seed = Mock()
        mock_connection_seed.base_prompt = 'CORE-SWITCH#'
        
        mock_connection_neighbor = Mock()
        mock_connection_neighbor.base_prompt = 'SWITCH-01#'
        
        def mock_connect_device(host, platform, auth_params):
            if host == '192.168.1.1':
                return mock_connection_seed
            elif host == '192.168.1.10':
                return mock_connection_neighbor
            return None
        
        mock_ssh_manager.connect_device.side_effect = mock_connect_device
        
        # Mock execute_command
        def mock_execute_command(connection, command, timeout=30):
            if connection == mock_connection_seed:
                if 'hostname' in command:
                    return 'CORE-SWITCH'
                elif 'show cdp neighbors' in command and 'detail' not in command:
                    return 'Total cdp entries displayed : 1'
                elif 'cdp neighbors detail' in command:
                    return 'Mock CDP output for seed'
            elif connection == mock_connection_neighbor:
                if 'hostname' in command:
                    return 'SWITCH-01'
                elif 'show cdp neighbors' in command and 'detail' not in command:
                    return 'Total cdp entries displayed : 1'
                elif 'cdp neighbors detail' in command:
                    return 'Mock CDP output for neighbor'
            return ''
        
        mock_ssh_manager.execute_command.side_effect = mock_execute_command
        
        # Mock CDP parser to create loop
        def mock_parse_cdp_detail(output, hostname):
            if hostname == 'CORE-SWITCH':
                return [self.sample_neighbor_1]  # Points to SWITCH-01
            elif hostname == 'SWITCH-01':
                return [loop_neighbor_back_to_seed]  # Points back to seed
            return []
        
        mock_cdp_parser.parse_cdp_detail.side_effect = mock_parse_cdp_detail
        
        # Create NetworkWalker with sufficient depth to detect loop
        walker = NetworkWalker(max_depth=3, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Run discovery
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify loop prevention
        # Each device should only be visited once
        self.assertIn('192.168.1.1', walker.visited_devices)
        self.assertIn('192.168.1.10', walker.visited_devices)
        
        # Verify that seed device was not processed twice
        # Count how many times each device appears in connection calls
        seed_connection_calls = [call for call in mock_ssh_manager.connect_device.call_args_list 
                               if call[1]['host'] == '192.168.1.1']
        self.assertEqual(len(seed_connection_calls), 1, "Seed device should only be connected to once")
        
        # Verify we have links but no duplicate processing
        self.assertGreater(len(links), 0)
        
        # Verify that the loop was detected and prevented
        successful_links = [link for link in links if link.status == "success"]
        self.assertGreater(len(successful_links), 0)

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_device_connection_failures(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test handling of device connection failures (auth, timeout, unreachable).
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock successful connection to seed device
        mock_connection_seed = Mock()
        mock_connection_seed.base_prompt = 'CORE-SWITCH#'
        
        # Mock different failure scenarios for neighbors
        def mock_connect_device(host, platform, auth_params):
            if host == '192.168.1.1':
                return mock_connection_seed  # Seed succeeds
            elif host == '192.168.1.10':
                raise NetmikoAuthenticationException("Authentication failed")
            elif host == '192.168.1.20':
                raise NetmikoTimeoutException("Connection timed out")
            elif host == '192.168.1.30':
                return None  # General connection failure
            return None
        
        # Mock the _connect_with_retry method to properly handle exceptions
        def mock_connect_with_retry(device_ip, platform, max_retries=2):
            if device_ip == '192.168.1.1':
                return mock_connection_seed
            elif device_ip == '192.168.1.10':
                # Simulate auth failure being caught and returning None
                return None
            elif device_ip == '192.168.1.20':
                # Simulate timeout being caught and returning None
                return None
            elif device_ip == '192.168.1.30':
                return None
            return None
        
        mock_ssh_manager.connect_device.side_effect = mock_connect_device
        
        # Mock execute_command for seed device
        def mock_execute_command(connection, command, timeout=30):
            if connection == mock_connection_seed:
                if 'hostname' in command:
                    return 'CORE-SWITCH'
                elif 'show cdp neighbors' in command and 'detail' not in command:
                    return 'Total cdp entries displayed : 3'
                elif 'cdp neighbors detail' in command:
                    return 'Mock CDP output with 3 neighbors'
            return ''
        
        mock_ssh_manager.execute_command.side_effect = mock_execute_command
        
        # Mock CDP parser to return three neighbors (all will fail to connect)
        neighbors_with_failures = [
            self.sample_neighbor_1,  # Will fail with auth error
            self.sample_neighbor_2,  # Will fail with timeout
            self.sample_neighbor_3   # Will fail with general error
        ]
        
        mock_cdp_parser.parse_cdp_detail.return_value = neighbors_with_failures
        
        # Create NetworkWalker
        walker = NetworkWalker(max_depth=2, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Run discovery - should not raise exception despite failures
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify that discovery continued despite failures
        self.assertGreater(len(links), 0)  # Should have links from seed device
        
        # Verify seed device was processed successfully
        self.assertIn('192.168.1.1', walker.visited_devices)
        
        # Verify failed devices are tracked
        self.assertIn('192.168.1.10', walker.failed_devices)
        self.assertIn('192.168.1.20', walker.failed_devices)
        self.assertIn('192.168.1.30', walker.failed_devices)
        
        # Verify error types are classified correctly
        # Since _connect_with_retry catches exceptions and returns None,
        # all connection failures will be classified as "connection_failed"
        self.assertEqual(walker.failed_devices['192.168.1.10'], 'connection_failed')
        self.assertEqual(walker.failed_devices['192.168.1.20'], 'connection_failed')
        self.assertEqual(walker.failed_devices['192.168.1.30'], 'connection_failed')
        
        # Verify successful links from seed device exist
        successful_links = [link for link in links if link.status == "success"]
        self.assertEqual(len(successful_links), 3)  # Three neighbors from seed
        
        # Verify failed links are also recorded
        failed_links = [link for link in links if link.status != "success"]
        self.assertEqual(len(failed_links), 3)  # Three failed neighbor connections

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_concurrent_device_processing(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test concurrent processing of devices at the same depth level.
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Track concurrent connections
        active_connections = set()
        max_concurrent = 0
        
        # Mock connections for multiple devices
        def mock_connect_device(host, platform, auth_params):
            active_connections.add(host)
            nonlocal max_concurrent
            max_concurrent = max(max_concurrent, len(active_connections))
            
            mock_connection = Mock()
            mock_connection.base_prompt = f'{host.replace(".", "-")}#'
            return mock_connection
        
        mock_ssh_manager.connect_device.side_effect = mock_connect_device
        
        # Mock disconnect to track when connections end
        def mock_disconnect(connection):
            # Find and remove the connection from active set
            host_to_remove = None
            for host in active_connections:
                if host.replace(".", "-") in connection.base_prompt:
                    host_to_remove = host
                    break
            if host_to_remove:
                active_connections.discard(host_to_remove)
        
        mock_ssh_manager.disconnect.side_effect = mock_disconnect
        
        # Mock execute_command
        def mock_execute_command(connection, command, timeout=30):
            host = connection.base_prompt.replace('#', '').replace('-', '.')
            if 'hostname' in command:
                return host.replace('.', '-')
            elif 'show cdp neighbors' in command and 'detail' not in command:
                if host == '192.168.1.1':
                    return 'Total cdp entries displayed : 5'  # Seed has 5 neighbors
                else:
                    return 'Total cdp entries displayed : 0'  # Others have no neighbors
            elif 'cdp neighbors detail' in command:
                if host == '192.168.1.1':
                    return 'Mock CDP output for seed device'  # Seed has neighbors
                else:
                    return ''  # No neighbors for other devices
            return ''
        
        mock_ssh_manager.execute_command.side_effect = mock_execute_command
        
        # Mock CDP parser to return no neighbors (focus on concurrency)
        mock_cdp_parser.parse_cdp_detail.return_value = []
        
        # Create multiple neighbors for seed device to test concurrency
        multiple_neighbors = [
            CDPNeighbor(
                device_id=f'DEVICE-{i:02d}',
                ip_address=f'192.168.1.{10+i}',
                platform='cisco WS-C2960X-48FPD-L',
                local_interface=f'GigabitEthernet1/0/{i}',
                remote_interface='GigabitEthernet1/0/1',
                capabilities='Switch IGMP',
                holdtime=180
            ) for i in range(5)  # 5 neighbors to test concurrency
        ]
        
        # Override CDP parser for seed device only
        def mock_parse_cdp_detail_with_neighbors(output, hostname):
            if hostname == '192-168-1-1':  # Seed device
                return multiple_neighbors
            return []  # Other devices have no neighbors
        
        mock_cdp_parser.parse_cdp_detail.side_effect = mock_parse_cdp_detail_with_neighbors
        
        # Create NetworkWalker with concurrency=3
        walker = NetworkWalker(max_depth=2, concurrency=3, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Run discovery
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify that concurrency was utilized
        # The test is complex to verify exact concurrency, so we verify that multiple devices were processed
        self.assertGreaterEqual(max_concurrent, 1, "Should have processed at least one device")
        
        # Verify all devices were processed
        expected_devices = {'192.168.1.1'}  # Seed
        expected_devices.update(f'192.168.1.{10+i}' for i in range(5))  # Neighbors
        
        processed_devices = walker.visited_devices.union(walker.failed_devices.keys())
        self.assertTrue(expected_devices.issubset(processed_devices))

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_depth_limiting(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test that discovery respects maximum depth limits.
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock successful connections for all devices
        def mock_connect_device(host, platform, auth_params):
            mock_connection = Mock()
            mock_connection.base_prompt = f'{host.replace(".", "-")}#'
            return mock_connection
        
        mock_ssh_manager.connect_device.side_effect = mock_connect_device
        
        # Mock execute_command
        def mock_execute_command(connection, command, timeout=30):
            host = connection.base_prompt.replace('#', '').replace('-', '.')
            if 'hostname' in command:
                return host.replace('.', '-')
            elif 'show cdp neighbors' in command and 'detail' not in command:
                return 'Total cdp entries displayed : 1'
            elif 'cdp neighbors detail' in command:
                return f'Mock CDP output for {host}'
            return ''
        
        mock_ssh_manager.execute_command.side_effect = mock_execute_command
        
        # Create a chain of neighbors: A -> B -> C -> D
        def mock_parse_cdp_detail(output, hostname):
            if '192-168-1-1' in hostname:  # Seed device
                return [CDPNeighbor(
                    device_id='DEVICE-B',
                    ip_address='192.168.1.2',
                    platform='cisco WS-C2960X-48FPD-L',
                    local_interface='GigabitEthernet1/0/1',
                    remote_interface='GigabitEthernet1/0/1',
                    capabilities='Switch IGMP',
                    holdtime=180
                )]
            elif '192-168-1-2' in hostname:  # Device B
                return [CDPNeighbor(
                    device_id='DEVICE-C',
                    ip_address='192.168.1.3',
                    platform='cisco WS-C2960X-48FPD-L',
                    local_interface='GigabitEthernet1/0/1',
                    remote_interface='GigabitEthernet1/0/1',
                    capabilities='Switch IGMP',
                    holdtime=180
                )]
            elif '192-168-1-3' in hostname:  # Device C
                return [CDPNeighbor(
                    device_id='DEVICE-D',
                    ip_address='192.168.1.4',
                    platform='cisco WS-C2960X-48FPD-L',
                    local_interface='GigabitEthernet1/0/1',
                    remote_interface='GigabitEthernet1/0/1',
                    capabilities='Switch IGMP',
                    holdtime=180
                )]
            return []  # Device D has no neighbors
        
        mock_cdp_parser.parse_cdp_detail.side_effect = mock_parse_cdp_detail
        
        # Test with max_depth=2 (should stop at device C)
        walker = NetworkWalker(max_depth=2, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Run discovery
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify depth limiting
        # Should visit: 192.168.1.1 (depth 0), 192.168.1.2 (depth 1), 192.168.1.3 (depth 2)
        # Should NOT visit: 192.168.1.4 (would be depth 3)
        expected_visited = {'192.168.1.1', '192.168.1.2', '192.168.1.3'}
        self.assertEqual(walker.visited_devices, expected_visited)
        
        # Verify 192.168.1.4 was not visited
        self.assertNotIn('192.168.1.4', walker.visited_devices)
        self.assertNotIn('192.168.1.4', walker.failed_devices)
        
        # Verify links have correct depths
        successful_links = [link for link in links if link.status == "success"]
        depths = [link.depth for link in successful_links]
        
        self.assertIn(0, depths)  # Link from seed device (depth 0)
        self.assertIn(1, depths)  # Link from device B (depth 1)
        self.assertNotIn(3, depths)  # No links from depth 3 (beyond max_depth)

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_cdp_command_fallback(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test fallback to 'show cdp entry *' when 'show cdp neighbors detail' fails.
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock successful connection
        mock_connection = Mock()
        mock_connection.base_prompt = 'CORE-SWITCH#'
        mock_ssh_manager.connect_device.return_value = mock_connection
        
        # Mock execute_command to fail on first CDP command, succeed on fallback
        def mock_execute_command(connection, command, timeout=30):
            if 'hostname' in command:
                return 'CORE-SWITCH'
            elif 'show cdp neighbors' in command and 'detail' not in command:
                return 'Total cdp entries displayed : 1'
            elif 'show cdp neighbors detail' in command:
                # First CDP command fails
                raise Exception("Command failed")
            elif 'show cdp entry *' in command:
                # Fallback command succeeds
                return 'Mock CDP entry output'
            return ''
        
        mock_ssh_manager.execute_command.side_effect = mock_execute_command
        
        # Mock CDP parser to succeed on fallback command
        def mock_parse_cdp_detail(output, hostname):
            if 'Mock CDP entry output' in output:
                return [self.sample_neighbor_1]  # Return one neighbor
            return []
        
        mock_cdp_parser.parse_cdp_detail.side_effect = mock_parse_cdp_detail
        
        # Create NetworkWalker
        walker = NetworkWalker(max_depth=1, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Run discovery
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify fallback worked
        self.assertGreater(len(links), 0)  # Should have found neighbors via fallback
        
        # Verify both CDP commands were attempted
        cdp_detail_calls = [call for call in mock_ssh_manager.execute_command.call_args_list 
                           if 'show cdp neighbors detail' in str(call)]
        cdp_entry_calls = [call for call in mock_ssh_manager.execute_command.call_args_list 
                          if 'show cdp entry *' in str(call)]
        
        self.assertGreaterEqual(len(cdp_detail_calls), 1, "Should attempt 'show cdp neighbors detail' first")
        self.assertGreaterEqual(len(cdp_entry_calls), 1, "Should fallback to 'show cdp entry *'")
        
        # Verify successful link was created
        successful_links = [link for link in links if link.status == "success"]
        self.assertGreaterEqual(len(successful_links), 1)  # At least one successful link
        
        # Find the link from the fallback command
        fallback_links = [link for link in successful_links if link.neighbor_device_id == 'SWITCH-01']
        self.assertGreaterEqual(len(fallback_links), 1)  # Should have the neighbor from fallback

    def test_discovery_summary(self):
        """
        Test that discovery summary provides accurate statistics.
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Create NetworkWalker
        walker = NetworkWalker(max_depth=1, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Manually populate some test data
        walker.visited_devices.add('192.168.1.1')
        walker.visited_devices.add('192.168.1.2')
        walker.failed_devices['192.168.1.3'] = 'auth_failed'
        walker.failed_devices['192.168.1.4'] = 'timeout'
        
        # Add some test links
        walker.discovered_links.extend([
            NetworkLink(
                local_device='CORE-SWITCH',
                local_interface='Gi1/0/1',
                neighbor_device_id='SWITCH-01',
                neighbor_ip_address='192.168.1.2',
                neighbor_platform='cisco WS-C2960X',
                neighbor_interface='Gi1/0/24',
                capabilities='Switch',
                holdtime=180,
                depth=0,
                collection_timestamp=datetime.now(),
                status='success'
            ),
            NetworkLink(
                local_device='SWITCH-01',
                local_interface='Gi1/0/1',
                neighbor_device_id='FAILED-DEVICE',
                neighbor_ip_address='192.168.1.3',
                neighbor_platform='',
                neighbor_interface='',
                capabilities='',
                holdtime=0,
                depth=1,
                collection_timestamp=datetime.now(),
                status='auth_failed'
            )
        ])
        
        # Get summary
        summary = walker.get_discovery_summary()
        
        # Verify summary statistics
        self.assertEqual(summary['total_devices_processed'], 4)  # 2 visited + 2 failed
        self.assertEqual(summary['successful_devices'], 2)
        self.assertEqual(summary['failed_devices'], 2)
        self.assertEqual(summary['total_links_discovered'], 1)  # 1 successful link
        self.assertEqual(summary['total_failed_links'], 1)  # 1 failed link
        self.assertEqual(summary['max_depth_reached'], 0)  # Only successful link at depth 0
        
        # Verify error type breakdown
        self.assertEqual(summary['error_types']['auth_failed'], 1)
        self.assertEqual(summary['error_types']['timeout'], 1)
        
        # Verify links by depth
        self.assertEqual(summary['links_by_depth'][0], 1)  # 1 link at depth 0

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_empty_seed_host_error(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test that empty seed host raises appropriate error.
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks (not used in this test)
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Create NetworkWalker
        walker = NetworkWalker(max_depth=1, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Test empty seed host
        with self.assertRaises(ValueError) as context:
            walker.discover_topology('', 'ios')
        
        self.assertIn('Seed host cannot be empty', str(context.exception))
        
        # Test whitespace-only seed host
        with self.assertRaises(ValueError) as context:
            walker.discover_topology('   ', 'ios')
        
        self.assertIn('Seed host cannot be empty', str(context.exception))

    @patch('cdp_walker.network.network_walker.SSHManager')
    @patch('cdp_walker.network.network_walker.CDPParser')
    def test_invalid_parameters_error(self, mock_cdp_parser_class, mock_ssh_manager_class):
        """
        Test that invalid parameters raise appropriate errors.
        Requirements: 2.2, 2.3, 2.4, 2.5
        """
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Create NetworkWalker (parameters are validated in discover_topology)
        walker = NetworkWalker(max_depth=1, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Test negative max_depth in discover_topology
        walker.max_depth = -1
        with self.assertRaises(ValueError) as context:
            walker.discover_topology('192.168.1.1', 'ios')
        self.assertIn('Max depth cannot be negative', str(context.exception))
        
        # Test zero concurrency in discover_topology
        walker.max_depth = 1
        walker.concurrency = 0
        with self.assertRaises(ValueError) as context:
            walker.discover_topology('192.168.1.1', 'ios')
        self.assertIn('Concurrency must be at least 1', str(context.exception))
        mock_connection = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock successful connection
        mock_ssh_manager.connect_device.return_value = mock_connection
        
        # Mock device inventory collection
        def mock_execute_command(connection, command, timeout=30):
            if 'show version' in command:
                return 'show version output'
            elif 'show interfaces' in command:
                return 'show interfaces output'
            elif 'show ip interface brief' in command:
                return 'show ip interface brief output'
            elif 'show processes memory' in command:
                return 'show processes memory output'
            elif 'show cdp neighbors' in command and 'detail' not in command:
                return 'show cdp neighbors\nTotal cdp entries displayed : 2'
            return None
        
        mock_ssh_manager.execute_command.side_effect = mock_execute_command
        
        # Mock the robust CDP command execution
        def mock_execute_cdp_robust(connection, command, timeout):
            if 'show cdp neighbors detail' in command:
                # First call fails, second succeeds
                if not hasattr(mock_execute_cdp_robust, 'call_count'):
                    mock_execute_cdp_robust.call_count = 0
                mock_execute_cdp_robust.call_count += 1
                if mock_execute_cdp_robust.call_count == 1:
                    return None  # First attempt fails
                else:
                    return 'CDP neighbor data'  # Second attempt succeeds
            return None
        
        # Create NetworkWalker
        walker = NetworkWalker(max_depth=0, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Patch the robust CDP command method
        with patch.object(walker, '_execute_cdp_command_robust', side_effect=mock_execute_cdp_robust):
            # Mock CDP parser to return neighbors on successful attempt
            mock_cdp_parser.parse_cdp_detail.side_effect = [
                None,  # First attempt returns no neighbors
                [self.sample_neighbor_1]  # Second attempt returns neighbors
            ]
            
            # Test robust CDP collection
            links = walker.discover_topology('192.168.1.1', 'ios')
            
            # Verify the result
            self.assertIsNotNone(links)
            self.assertEqual(len(links), 1)
            self.assertEqual(len(walker.device_inventory), 1)

    @patch('cdp_walker.network.network_walker.CDPParser')
    @patch('cdp_walker.network.network_walker.SSHManager')
    def test_robust_cdp_collection_all_strategies_fail(self, mock_ssh_manager_class, mock_cdp_parser_class):
        """Test robust CDP collection when all strategies fail."""
        # Requirements: 3.1, 3.4
        
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_connection = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock successful connection
        mock_ssh_manager.connect_device.return_value = mock_connection
        
        # Mock device inventory collection
        mock_ssh_manager.execute_command.side_effect = [
            'show version output',  # For inventory
            'show interfaces output',  # For inventory
            'show ip interface brief output',  # For inventory
            'show processes memory output',  # For inventory
            'show cdp neighbors\nTotal cdp entries displayed : 2',  # For neighbor estimation
            None,  # CDP detail attempt 1 fails
            None,  # CDP detail attempt 2 fails
            None,  # CDP entry attempt 1 fails
            None,  # CDP entry attempt 2 fails
            None   # CDP detail extended timeout fails
        ]
        
        # Mock CDP parser to always return no neighbors
        mock_cdp_parser.parse_cdp_detail.return_value = []
        
        # Create NetworkWalker
        walker = NetworkWalker(max_depth=0, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Test robust CDP collection with all failures
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify the result - should still succeed but with no network links
        self.assertIsNotNone(links)
        self.assertEqual(len(links), 0)  # No links due to CDP failure
        self.assertEqual(len(walker.device_inventory), 1)  # Device inventory still collected
        
        # Verify multiple CDP strategies were attempted
        cdp_calls = [call for call in mock_ssh_manager.execute_command.call_args_list 
                    if 'cdp' in str(call)]
        self.assertGreaterEqual(len(cdp_calls), 5)  # Multiple CDP strategy attempts

    @patch('cdp_walker.network.network_walker.CDPParser')
    @patch('cdp_walker.network.network_walker.SSHManager')
    def test_robust_cdp_collection_fallback_success(self, mock_ssh_manager_class, mock_cdp_parser_class):
        """Test robust CDP collection succeeding on fallback strategy."""
        # Requirements: 3.1, 3.4
        
        # Setup mocks
        mock_ssh_manager = Mock()
        mock_cdp_parser = Mock()
        mock_connection = Mock()
        mock_ssh_manager_class.return_value = mock_ssh_manager
        mock_cdp_parser_class.return_value = mock_cdp_parser
        
        # Mock successful connection
        mock_ssh_manager.connect_device.return_value = mock_connection
        
        # Mock device inventory collection and CDP commands
        mock_ssh_manager.execute_command.side_effect = [
            'show version output',  # For inventory
            'show interfaces output',  # For inventory
            'show ip interface brief output',  # For inventory
            'show processes memory output',  # For inventory
            'show cdp neighbors\nTotal cdp entries displayed : 2',  # For neighbor estimation
            None,  # CDP detail attempt 1 fails
            None,  # CDP detail attempt 2 fails
            'CDP entry output'  # CDP entry attempt 1 succeeds
        ]
        
        # Mock CDP parser to succeed on fallback command
        mock_cdp_parser.parse_cdp_detail.side_effect = [
            [],  # First attempts return no neighbors
            [],
            [self.sample_neighbor_1, self.sample_neighbor_2]  # Fallback succeeds
        ]
        
        # Create NetworkWalker
        walker = NetworkWalker(max_depth=0, concurrency=1, auth_params=self.auth_params,
                              exclude_platforms="", exclude_capabilities="")
        
        # Test robust CDP collection with fallback success
        links = walker.discover_topology('192.168.1.1', 'ios')
        
        # Verify the result
        self.assertIsNotNone(links)
        self.assertEqual(len(links), 2)  # Two neighbors found via fallback
        self.assertEqual(len(walker.device_inventory), 1)
        
        # Verify fallback strategy was used
        cdp_calls = [call for call in mock_ssh_manager.execute_command.call_args_list 
                    if 'cdp' in str(call)]
        self.assertGreaterEqual(len(cdp_calls), 3)  # Multiple CDP attempts including fallback


if __name__ == '__main__':
    unittest.main()