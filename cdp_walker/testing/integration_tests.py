"""
Integration Testing Framework for CDP Network Discovery Tool.

This module provides comprehensive integration tests that validate end-to-end
functionality across multiple components and simulate real network scenarios.

Author: Mark Oldham
"""

import unittest
import tempfile
import shutil
import json
import time
import threading
from pathlib import Path
from typing import Dict, List, Any, Optional
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

from ..network.network_walker import NetworkWalker, NetworkLink, DeviceInfo, DeviceInventory
from ..auth.auth_manager import AuthManager
from ..config.config_manager import ConfigManager
from ..export.excel_exporter import ExcelExporter
from ..utils.performance_profiler import get_profiler, PerformanceContext
from ..utils.memory_monitor import get_memory_monitor


class MockNetworkDevice:
    """Mock network device for integration testing."""
    
    def __init__(self, hostname: str, ip_address: str, platform: str = "cisco_ios",
                 neighbors: List[Dict] = None, version_info: Dict = None):
        self.hostname = hostname
        self.ip_address = ip_address
        self.platform = platform
        self.neighbors = neighbors or []
        self.version_info = version_info or {}
        self.connection_delay = 0.1  # Simulate network delay
        self.failure_rate = 0.0  # Probability of connection failure (0.0 = never fail)
        
    def get_cdp_neighbors_output(self) -> str:
        """Generate mock CDP neighbors detail output."""
        if not self.neighbors:
            return "No CDP neighbors found"
        
        output_lines = []
        for neighbor in self.neighbors:
            output_lines.extend([
                "-------------------------",
                f"Device ID: {neighbor['device_id']}",
                f"Entry address(es): ",
                f"  IP address: {neighbor['ip_address']}",
                f"Platform: {neighbor['platform']},  Capabilities: {neighbor.get('capabilities', 'Router Switch')}",
                f"Interface: {neighbor['local_interface']},  Port ID (outgoing port): {neighbor['remote_interface']}",
                f"Holdtime : {neighbor.get('holdtime', 180)} sec",
                "",
                "Version :",
                f"Cisco IOS Software, {neighbor['platform']} Software",
                ""
            ])
        
        return "\n".join(output_lines)
    
    def get_version_output(self) -> str:
        """Generate mock show version output."""
        return f"""
Cisco IOS Software, {self.platform} Software (C2960-LANBASEK9-M), Version 15.2(4)E7, RELEASE SOFTWARE (fc1)
Technical Support: http://www.cisco.com/techsupport
Copyright (c) 1986-2018 by Cisco Systems, Inc.
Compiled Tue 18-Sep-18 13:20 by prod_rel_team

ROM: Bootstrap program is C2960 boot loader
BOOTLDR: C2960 Boot Loader (C2960-HBOOT-M) Version 12.2(58r)SE, RELEASE SOFTWARE (fc1)

{self.hostname} uptime is 45 weeks, 2 days, 14 hours, 23 minutes
System returned to ROM by power-on
System restarted at 09:15:32 UTC Mon Mar 15 2021
System image file is "flash:/c2960-lanbasek9-mz.152-4.E7.bin"
Last reload reason: power-on

cisco WS-C2960-24TT-L (PowerPC405) processor (revision B0) with 65536K bytes of memory.
Processor board ID FCW1234A5BC
Last reset from power-on
1 Virtual Ethernet interface
24 FastEthernet interfaces
2 Gigabit Ethernet interfaces
The password-recovery mechanism is enabled.

512K bytes of flash-simulated non-volatile configuration memory.
Base ethernet MAC Address       : 00:1E:BD:12:34:56
Motherboard assembly number     : 73-10390-03
Power supply part number        : 341-0097-02
Motherboard serial number       : FCW1234A5BC
Power supply serial number      : AZS1234567A
Model revision number           : B0
Motherboard revision number     : B0
Model number                    : WS-C2960-24TT-L
System serial number            : FCW1234A5BC
Top Assembly Part Number        : 800-27221-02
Top Assembly Revision Number    : A0
Version ID                      : V02
CLEI Code Number                : COM3L00BRA
Hardware Board Revision Number  : 0x01

Switch Ports Model              SW Version            SW Image                 
------ ----- -----              ----------            ----------               
*    1 26    WS-C2960-24TT-L    15.2(4)E7             C2960-LANBASEK9-M        

Configuration register is 0xF
"""


class NetworkTopologySimulator:
    """Simulates network topologies for integration testing."""
    
    def __init__(self):
        self.devices: Dict[str, MockNetworkDevice] = {}
        self.topology_connections: List[Dict] = []
        
    def create_linear_topology(self, device_count: int = 5) -> Dict[str, str]:
        """Create a linear network topology (A -> B -> C -> D -> E)."""
        self.devices.clear()
        self.topology_connections.clear()
        
        device_ips = {}
        
        # Create devices
        for i in range(device_count):
            hostname = f"switch-{i+1:02d}"
            ip_address = f"192.168.1.{i+1}"
            device_ips[hostname] = ip_address
            
            neighbors = []
            
            # Add previous device as neighbor (except for first device)
            if i > 0:
                prev_hostname = f"switch-{i:02d}"
                prev_ip = f"192.168.1.{i}"
                neighbors.append({
                    'device_id': prev_hostname,
                    'ip_address': prev_ip,
                    'platform': 'cisco WS-C2960-24TT-L',
                    'local_interface': 'GigabitEthernet0/1',
                    'remote_interface': 'GigabitEthernet0/2',
                    'capabilities': 'Switch',
                    'holdtime': 180
                })
            
            # Add next device as neighbor (except for last device)
            if i < device_count - 1:
                next_hostname = f"switch-{i+2:02d}"
                next_ip = f"192.168.1.{i+2}"
                neighbors.append({
                    'device_id': next_hostname,
                    'ip_address': next_ip,
                    'platform': 'cisco WS-C2960-24TT-L',
                    'local_interface': 'GigabitEthernet0/2',
                    'remote_interface': 'GigabitEthernet0/1',
                    'capabilities': 'Switch',
                    'holdtime': 180
                })
            
            device = MockNetworkDevice(
                hostname=hostname,
                ip_address=ip_address,
                platform='cisco WS-C2960-24TT-L',
                neighbors=neighbors
            )
            
            self.devices[ip_address] = device
        
        return device_ips
    
    def create_star_topology(self, spoke_count: int = 4) -> Dict[str, str]:
        """Create a star network topology (central hub with spokes)."""
        self.devices.clear()
        self.topology_connections.clear()
        
        device_ips = {}
        
        # Create central hub
        hub_hostname = "hub-switch"
        hub_ip = "192.168.1.1"
        device_ips[hub_hostname] = hub_ip
        
        hub_neighbors = []
        
        # Create spoke devices
        for i in range(spoke_count):
            spoke_hostname = f"spoke-{i+1:02d}"
            spoke_ip = f"192.168.1.{i+2}"
            device_ips[spoke_hostname] = spoke_ip
            
            # Hub neighbor for spoke
            hub_neighbors.append({
                'device_id': spoke_hostname,
                'ip_address': spoke_ip,
                'platform': 'cisco WS-C2960-24TT-L',
                'local_interface': f'GigabitEthernet0/{i+1}',
                'remote_interface': 'GigabitEthernet0/1',
                'capabilities': 'Switch',
                'holdtime': 180
            })
            
            # Spoke device with hub as neighbor
            spoke_neighbors = [{
                'device_id': hub_hostname,
                'ip_address': hub_ip,
                'platform': 'cisco WS-C3750-24TS',
                'local_interface': 'GigabitEthernet0/1',
                'remote_interface': f'GigabitEthernet0/{i+1}',
                'capabilities': 'Switch',
                'holdtime': 180
            }]
            
            spoke_device = MockNetworkDevice(
                hostname=spoke_hostname,
                ip_address=spoke_ip,
                platform='cisco WS-C2960-24TT-L',
                neighbors=spoke_neighbors
            )
            
            self.devices[spoke_ip] = spoke_device
        
        # Create hub device
        hub_device = MockNetworkDevice(
            hostname=hub_hostname,
            ip_address=hub_ip,
            platform='cisco WS-C3750-24TS',
            neighbors=hub_neighbors
        )
        
        self.devices[hub_ip] = hub_device
        
        return device_ips
    
    def create_mesh_topology(self, device_count: int = 4) -> Dict[str, str]:
        """Create a partial mesh topology."""
        self.devices.clear()
        self.topology_connections.clear()
        
        device_ips = {}
        
        # Create devices with full mesh connectivity
        for i in range(device_count):
            hostname = f"mesh-{i+1:02d}"
            ip_address = f"192.168.1.{i+1}"
            device_ips[hostname] = ip_address
            
            neighbors = []
            
            # Connect to all other devices
            for j in range(device_count):
                if i != j:  # Don't connect to self
                    neighbor_hostname = f"mesh-{j+1:02d}"
                    neighbor_ip = f"192.168.1.{j+1}"
                    
                    neighbors.append({
                        'device_id': neighbor_hostname,
                        'ip_address': neighbor_ip,
                        'platform': 'cisco WS-C3750-24TS',
                        'local_interface': f'GigabitEthernet0/{j+1}',
                        'remote_interface': f'GigabitEthernet0/{i+1}',
                        'capabilities': 'Switch',
                        'holdtime': 180
                    })
            
            device = MockNetworkDevice(
                hostname=hostname,
                ip_address=ip_address,
                platform='cisco WS-C3750-24TS',
                neighbors=neighbors
            )
            
            self.devices[ip_address] = device
        
        return device_ips
    
    def add_failure_scenarios(self, failure_devices: List[str], failure_rate: float = 1.0):
        """Add failure scenarios to specific devices."""
        for device_ip in failure_devices:
            if device_ip in self.devices:
                self.devices[device_ip].failure_rate = failure_rate
    
    def add_network_delays(self, delay_devices: List[str], delay_seconds: float = 2.0):
        """Add network delays to specific devices."""
        for device_ip in delay_devices:
            if device_ip in self.devices:
                self.devices[device_ip].connection_delay = delay_seconds


class IntegrationTestBase(unittest.TestCase):
    """Base class for integration tests with common setup and utilities."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.config_manager = ConfigManager()
        self.simulator = NetworkTopologySimulator()
        self.profiler = get_profiler()
        self.memory_monitor = get_memory_monitor()
        
        # Start monitoring if not already active
        if not self.memory_monitor.monitoring_active:
            self.memory_monitor.start_monitoring()
    
    def tearDown(self):
        """Clean up test environment."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def create_mock_ssh_connection(self, device_ip: str):
        """Create a mock SSH connection for a device."""
        if device_ip not in self.simulator.devices:
            return None
        
        device = self.simulator.devices[device_ip]
        
        # Simulate connection failure
        if device.failure_rate > 0 and time.time() % 1 < device.failure_rate:
            raise Exception("Connection failed")
        
        # Simulate network delay
        time.sleep(device.connection_delay)
        
        # Create mock connection
        mock_connection = Mock()
        mock_connection.base_prompt = f"{device.hostname}#"
        
        def mock_send_command(command, **kwargs):
            if "show cdp neighbors detail" in command:
                return device.get_cdp_neighbors_output()
            elif "show version" in command:
                return device.get_version_output()
            elif "show hostname" in command:
                return device.hostname
            else:
                return ""
        
        mock_connection.send_command = mock_send_command
        mock_connection.find_prompt.return_value = f"{device.hostname}#"
        
        return mock_connection


class NetworkDiscoveryIntegrationTests(IntegrationTestBase):
    """Integration tests for network discovery functionality."""
    
    def test_linear_topology_discovery(self):
        """Test discovery of a linear network topology."""
        # Create linear topology
        device_ips = self.simulator.create_linear_topology(5)
        seed_ip = "192.168.1.1"
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                connection = self.create_mock_ssh_connection(host)
                return connection, 'ssh'
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=5,
                concurrency=2,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Perform discovery
            with PerformanceContext("linear_topology_discovery"):
                discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Validate results
            self.assertGreater(len(discovered_links), 0, "Should discover network links")
            
            # Check that we discovered the expected number of links
            # Linear topology with 5 devices should have 4 bidirectional connections = 8 links
            successful_links = [link for link in discovered_links if link.status == "success"]
            self.assertEqual(len(successful_links), 8, f"Expected 8 links, got {len(successful_links)}")
            
            # Verify device inventory was collected
            self.assertGreater(len(walker.device_inventory), 0, "Should collect device inventory")
            self.assertEqual(len(walker.device_inventory), 5, "Should have inventory for all 5 devices")
    
    def test_star_topology_discovery(self):
        """Test discovery of a star network topology."""
        # Create star topology
        device_ips = self.simulator.create_star_topology(4)
        seed_ip = "192.168.1.1"  # Hub device
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                connection = self.create_mock_ssh_connection(host)
                return connection, 'ssh'
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=2,
                concurrency=3,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Perform discovery
            with PerformanceContext("star_topology_discovery"):
                discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Validate results
            successful_links = [link for link in discovered_links if link.status == "success"]
            
            # Star topology: hub has 4 connections to spokes, spokes each have 1 connection to hub = 8 links
            self.assertEqual(len(successful_links), 8, f"Expected 8 links, got {len(successful_links)}")
            
            # Verify all devices were discovered
            self.assertEqual(len(walker.device_inventory), 5, "Should discover all 5 devices (hub + 4 spokes)")
    
    def test_mesh_topology_discovery(self):
        """Test discovery of a mesh network topology."""
        # Create mesh topology
        device_ips = self.simulator.create_mesh_topology(4)
        seed_ip = "192.168.1.1"
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                connection = self.create_mock_ssh_connection(host)
                return connection, 'ssh'
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=3,
                concurrency=2,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Perform discovery
            with PerformanceContext("mesh_topology_discovery"):
                discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Validate results
            successful_links = [link for link in discovered_links if link.status == "success"]
            
            # Full mesh with 4 devices: each device connects to 3 others = 4 * 3 = 12 links
            self.assertEqual(len(successful_links), 12, f"Expected 12 links, got {len(successful_links)}")
            
            # Verify all devices were discovered
            self.assertEqual(len(walker.device_inventory), 4, "Should discover all 4 mesh devices")
    
    def test_discovery_with_failures(self):
        """Test network discovery resilience with device failures."""
        # Create linear topology
        device_ips = self.simulator.create_linear_topology(5)
        
        # Add failure to middle device
        self.simulator.add_failure_scenarios(["192.168.1.3"], failure_rate=1.0)
        
        seed_ip = "192.168.1.1"
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                try:
                    connection = self.create_mock_ssh_connection(host)
                    return connection, 'ssh'
                except Exception as e:
                    raise e
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=5,
                concurrency=2,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Perform discovery
            discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Validate results - should have partial discovery
            self.assertGreater(len(discovered_links), 0, "Should discover some network links despite failures")
            
            # Check that failure was recorded
            self.assertIn("192.168.1.3", walker.failed_devices, "Failed device should be recorded")
            
            # Should still discover devices 1 and 2 (before the failure)
            successful_devices = len(walker.visited_devices)
            self.assertGreaterEqual(successful_devices, 2, "Should discover at least 2 devices before failure")
    
    def test_discovery_with_network_delays(self):
        """Test network discovery performance with network delays."""
        # Create small topology
        device_ips = self.simulator.create_linear_topology(3)
        
        # Add delays to all devices
        self.simulator.add_network_delays(list(device_ips.values()), delay_seconds=0.5)
        
        seed_ip = "192.168.1.1"
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                connection = self.create_mock_ssh_connection(host)
                return connection, 'ssh'
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=3,
                concurrency=2,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Measure discovery time
            start_time = time.time()
            discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            end_time = time.time()
            
            discovery_duration = end_time - start_time
            
            # Validate results
            successful_links = [link for link in discovered_links if link.status == "success"]
            self.assertEqual(len(successful_links), 4, "Should discover all links despite delays")
            
            # Check that discovery took reasonable time (should be faster than sequential due to concurrency)
            # With 0.5s delay per device and 3 devices, sequential would take ~1.5s
            # With concurrency=2, should be faster
            self.assertLess(discovery_duration, 2.0, "Discovery should benefit from concurrency")


class ExportIntegrationTests(IntegrationTestBase):
    """Integration tests for export functionality."""
    
    def test_end_to_end_discovery_and_export(self):
        """Test complete end-to-end discovery and Excel export."""
        # Create test topology
        device_ips = self.simulator.create_star_topology(3)
        seed_ip = "192.168.1.1"
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                connection = self.create_mock_ssh_connection(host)
                return connection, 'ssh'
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=2,
                concurrency=2,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Perform discovery
            discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Export to Excel
            excel_exporter = ExcelExporter(output_dir=self.temp_dir)
            excel_file = excel_exporter.export_topology(
                discovered_links, 
                seed_ip, 
                walker.device_inventory
            )
            
            # Validate export
            self.assertTrue(Path(excel_file).exists(), "Excel file should be created")
            self.assertGreater(Path(excel_file).stat().st_size, 1000, "Excel file should have content")
    
    def test_export_with_large_dataset(self):
        """Test export performance with larger dataset."""
        # Create larger topology
        device_ips = self.simulator.create_mesh_topology(6)
        seed_ip = "192.168.1.1"
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                connection = self.create_mock_ssh_connection(host)
                return connection, 'ssh'
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=3,
                concurrency=3,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Perform discovery
            with PerformanceContext("large_dataset_discovery"):
                discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Export to Excel
            with PerformanceContext("large_dataset_export"):
                excel_exporter = ExcelExporter(output_dir=self.temp_dir)
                excel_file = excel_exporter.export_topology(
                    discovered_links, 
                    seed_ip, 
                    walker.device_inventory
                )
            
            # Validate results
            self.assertTrue(Path(excel_file).exists(), "Excel file should be created")
            
            # Check performance metrics
            discovery_stats = self.profiler.get_operation_stats("large_dataset_discovery")
            export_stats = self.profiler.get_operation_stats("large_dataset_export")
            
            self.assertIsNotNone(discovery_stats, "Discovery performance should be measured")
            self.assertIsNotNone(export_stats, "Export performance should be measured")


class PerformanceIntegrationTests(IntegrationTestBase):
    """Integration tests focused on performance characteristics."""
    
    def test_concurrent_discovery_performance(self):
        """Test performance scaling with different concurrency levels."""
        # Create test topology
        device_ips = self.simulator.create_linear_topology(8)
        seed_ip = "192.168.1.1"
        
        # Add small delays to simulate real network conditions
        self.simulator.add_network_delays(list(device_ips.values()), delay_seconds=0.2)
        
        concurrency_levels = [1, 2, 4]
        performance_results = {}
        
        for concurrency in concurrency_levels:
            # Mock SSH connections
            with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                def mock_connect_side_effect(host, platform, auth_params):
                    connection = self.create_mock_ssh_connection(host)
                    return connection, 'ssh'
                
                mock_connect.side_effect = mock_connect_side_effect
                
                # Create network walker
                auth_params = {
                    'username': 'test_user',
                    'password': 'test_pass',
                    'enable_password': 'test_enable'
                }
                
                walker = NetworkWalker(
                    max_depth=8,
                    concurrency=concurrency,
                    auth_params=auth_params,
                    dns_lookup=False
                )
                
                # Measure discovery time
                start_time = time.time()
                discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
                end_time = time.time()
                
                discovery_duration = end_time - start_time
                performance_results[concurrency] = {
                    'duration': discovery_duration,
                    'links_discovered': len([l for l in discovered_links if l.status == "success"]),
                    'devices_discovered': len(walker.device_inventory)
                }
        
        # Validate performance scaling
        # Higher concurrency should generally be faster (though not always linear)
        self.assertLess(
            performance_results[4]['duration'],
            performance_results[1]['duration'],
            "Higher concurrency should improve performance"
        )
        
        # All concurrency levels should discover the same topology
        for concurrency in concurrency_levels:
            self.assertEqual(
                performance_results[concurrency]['links_discovered'],
                14,  # 8 devices in linear topology = 7 bidirectional connections = 14 links
                f"Concurrency {concurrency} should discover all links"
            )
    
    def test_memory_usage_monitoring(self):
        """Test memory usage monitoring during discovery."""
        # Create test topology
        device_ips = self.simulator.create_mesh_topology(5)
        seed_ip = "192.168.1.1"
        
        # Mock SSH connections
        with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
            def mock_connect_side_effect(host, platform, auth_params):
                connection = self.create_mock_ssh_connection(host)
                return connection, 'ssh'
            
            mock_connect.side_effect = mock_connect_side_effect
            
            # Create network walker
            auth_params = {
                'username': 'test_user',
                'password': 'test_pass',
                'enable_password': 'test_enable'
            }
            
            walker = NetworkWalker(
                max_depth=3,
                concurrency=2,
                auth_params=auth_params,
                dns_lookup=False
            )
            
            # Take memory snapshot before discovery
            memory_before = self.memory_monitor.take_snapshot()
            
            # Perform discovery
            discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Take memory snapshot after discovery
            memory_after = self.memory_monitor.take_snapshot()
            
            # Get memory usage statistics from walker
            memory_stats = walker.get_memory_usage_stats()
            
            # Validate memory monitoring
            self.assertIsNotNone(memory_before, "Should capture memory before discovery")
            self.assertIsNotNone(memory_after, "Should capture memory after discovery")
            self.assertIsInstance(memory_stats, dict, "Should provide memory statistics")
            
            # Check that memory usage is reasonable
            memory_delta = memory_after.rss_mb - memory_before.rss_mb
            self.assertLess(memory_delta, 100, "Memory usage should be reasonable for small topology")


if __name__ == '__main__':
    # Run integration tests
    unittest.main(verbosity=2)