"""
Performance Testing Suite for CDP Network Discovery Tool.

This module provides comprehensive performance tests including scalability tests,
load testing, memory usage regression tests, and performance benchmarking.

Author: Mark Oldham
"""

import unittest
import time
import threading
import multiprocessing
import psutil
import gc
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from unittest.mock import Mock, patch
import statistics

from ..network.network_walker import NetworkWalker, NetworkLink, DeviceInfo, DeviceInventory
from ..utils.performance_profiler import get_profiler, PerformanceContext
from ..utils.memory_monitor import get_memory_monitor
from ..export.excel_exporter import ExcelExporter
from ..testing.integration_tests import NetworkTopologySimulator, MockNetworkDevice


@dataclass
class PerformanceMetrics:
    """Data class for storing performance test results."""
    test_name: str
    execution_time: float
    memory_usage_mb: float
    cpu_usage_percent: float
    throughput: float  # operations per second
    peak_memory_mb: float
    memory_growth_mb: float
    success_rate: float
    error_count: int
    timestamp: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'test_name': self.test_name,
            'execution_time': self.execution_time,
            'memory_usage_mb': self.memory_usage_mb,
            'cpu_usage_percent': self.cpu_usage_percent,
            'throughput': self.throughput,
            'peak_memory_mb': self.peak_memory_mb,
            'memory_growth_mb': self.memory_growth_mb,
            'success_rate': self.success_rate,
            'error_count': self.error_count,
            'timestamp': self.timestamp.isoformat()
        }


class PerformanceTestBase(unittest.TestCase):
    """Base class for performance tests with common utilities."""
    
    def setUp(self):
        """Set up performance testing environment."""
        self.profiler = get_profiler()
        self.memory_monitor = get_memory_monitor()
        self.simulator = NetworkTopologySimulator()
        
        # Start monitoring if not already active
        if not self.memory_monitor.monitoring_active:
            self.memory_monitor.start_monitoring()
        
        # Clear any existing performance data
        self.profiler.clear_metrics()
        
        # Force garbage collection before tests
        gc.collect()
    
    def tearDown(self):
        """Clean up after performance tests."""
        # Force garbage collection after tests
        gc.collect()
    
    def measure_performance(self, test_function: Callable, *args, **kwargs) -> PerformanceMetrics:
        """Measure performance metrics for a test function."""
        # Take initial measurements
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        initial_cpu_times = process.cpu_times()
        
        # Start timing
        start_time = time.time()
        
        # Execute test function
        try:
            result = test_function(*args, **kwargs)
            success_rate = 1.0
            error_count = 0
        except Exception as e:
            result = None
            success_rate = 0.0
            error_count = 1
        
        # End timing
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Take final measurements
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        final_cpu_times = process.cpu_times()
        
        # Calculate metrics
        memory_usage = final_memory - initial_memory
        cpu_usage = ((final_cpu_times.user - initial_cpu_times.user) + 
                    (final_cpu_times.system - initial_cpu_times.system)) / execution_time * 100
        
        # Calculate throughput (operations per second)
        throughput = 1.0 / execution_time if execution_time > 0 else 0
        
        return PerformanceMetrics(
            test_name=test_function.__name__,
            execution_time=execution_time,
            memory_usage_mb=memory_usage,
            cpu_usage_percent=cpu_usage,
            throughput=throughput,
            peak_memory_mb=final_memory,
            memory_growth_mb=memory_usage,
            success_rate=success_rate,
            error_count=error_count,
            timestamp=datetime.now()
        )
    
    def create_large_topology(self, device_count: int) -> Dict[str, str]:
        """Create a large network topology for performance testing."""
        if device_count <= 10:
            return self.simulator.create_linear_topology(device_count)
        elif device_count <= 50:
            return self.simulator.create_star_topology(device_count - 1)
        else:
            # For very large topologies, create a hierarchical structure
            return self.create_hierarchical_topology(device_count)
    
    def create_hierarchical_topology(self, device_count: int) -> Dict[str, str]:
        """Create a hierarchical network topology for large-scale testing."""
        self.simulator.devices.clear()
        device_ips = {}
        
        # Create core switches (10% of devices)
        core_count = max(2, device_count // 10)
        distribution_count = max(4, device_count // 5)
        access_count = device_count - core_count - distribution_count
        
        # Core layer
        core_devices = []
        for i in range(core_count):
            hostname = f"core-{i+1:02d}"
            ip_address = f"10.0.1.{i+1}"
            device_ips[hostname] = ip_address
            core_devices.append((hostname, ip_address))
        
        # Distribution layer
        distribution_devices = []
        for i in range(distribution_count):
            hostname = f"dist-{i+1:02d}"
            ip_address = f"10.0.2.{i+1}"
            device_ips[hostname] = ip_address
            distribution_devices.append((hostname, ip_address))
        
        # Access layer
        access_devices = []
        for i in range(access_count):
            hostname = f"access-{i+1:03d}"
            ip_address = f"10.0.3.{i+1}"
            device_ips[hostname] = ip_address
            access_devices.append((hostname, ip_address))
        
        # Create devices with appropriate connections
        all_devices = core_devices + distribution_devices + access_devices
        
        for hostname, ip_address in all_devices:
            neighbors = []
            
            # Determine device type and create appropriate connections
            if hostname.startswith('core-'):
                # Core devices connect to all distribution devices
                for dist_hostname, dist_ip in distribution_devices:
                    if dist_hostname != hostname:
                        neighbors.append({
                            'device_id': dist_hostname,
                            'ip_address': dist_ip,
                            'platform': 'cisco WS-C6509-E',
                            'local_interface': f'GigabitEthernet1/{len(neighbors)+1}',
                            'remote_interface': 'GigabitEthernet1/1',
                            'capabilities': 'Switch',
                            'holdtime': 180
                        })
            
            elif hostname.startswith('dist-'):
                # Distribution devices connect to core and some access devices
                for core_hostname, core_ip in core_devices:
                    neighbors.append({
                        'device_id': core_hostname,
                        'ip_address': core_ip,
                        'platform': 'cisco WS-C6509-E',
                        'local_interface': 'GigabitEthernet1/1',
                        'remote_interface': f'GigabitEthernet1/{distribution_devices.index((hostname, ip_address))+1}',
                        'capabilities': 'Switch',
                        'holdtime': 180
                    })
                
                # Connect to access devices (each dist connects to ~10 access devices)
                dist_index = distribution_devices.index((hostname, ip_address))
                access_per_dist = len(access_devices) // len(distribution_devices)
                start_idx = dist_index * access_per_dist
                end_idx = min(start_idx + access_per_dist, len(access_devices))
                
                for access_hostname, access_ip in access_devices[start_idx:end_idx]:
                    neighbors.append({
                        'device_id': access_hostname,
                        'ip_address': access_ip,
                        'platform': 'cisco WS-C2960X-24TS-L',
                        'local_interface': f'GigabitEthernet1/{len(neighbors)+1}',
                        'remote_interface': 'GigabitEthernet0/24',
                        'capabilities': 'Switch',
                        'holdtime': 180
                    })
            
            elif hostname.startswith('access-'):
                # Access devices connect to their distribution device
                access_index = access_devices.index((hostname, ip_address))
                dist_index = access_index // (len(access_devices) // len(distribution_devices))
                dist_index = min(dist_index, len(distribution_devices) - 1)
                
                dist_hostname, dist_ip = distribution_devices[dist_index]
                neighbors.append({
                    'device_id': dist_hostname,
                    'ip_address': dist_ip,
                    'platform': 'cisco WS-C3750X-24T',
                    'local_interface': 'GigabitEthernet0/24',
                    'remote_interface': f'GigabitEthernet1/{(access_index % 10) + 2}',
                    'capabilities': 'Switch',
                    'holdtime': 180
                })
            
            # Create device
            device = MockNetworkDevice(
                hostname=hostname,
                ip_address=ip_address,
                platform='cisco WS-C3750X-24T' if hostname.startswith('access-') else 'cisco WS-C6509-E',
                neighbors=neighbors
            )
            
            self.simulator.devices[ip_address] = device
        
        return device_ips


class ScalabilityTests(PerformanceTestBase):
    """Tests for network discovery scalability."""
    
    def test_small_network_performance(self):
        """Test performance with small network (5-10 devices)."""
        device_counts = [5, 10]
        results = []
        
        for device_count in device_counts:
            device_ips = self.create_large_topology(device_count)
            seed_ip = list(device_ips.values())[0]
            
            def discovery_test():
                with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                    def mock_connect_side_effect(host, platform, auth_params):
                        if host in self.simulator.devices:
                            device = self.simulator.devices[host]
                            mock_connection = Mock()
                            mock_connection.base_prompt = f"{device.hostname}#"
                            mock_connection.send_command.side_effect = lambda cmd, **kwargs: (
                                device.get_cdp_neighbors_output() if "cdp neighbors detail" in cmd
                                else device.get_version_output() if "version" in cmd
                                else device.hostname if "hostname" in cmd
                                else ""
                            )
                            mock_connection.find_prompt.return_value = f"{device.hostname}#"
                            return mock_connection, 'ssh'
                        return None, None
                    
                    mock_connect.side_effect = mock_connect_side_effect
                    
                    walker = NetworkWalker(
                        max_depth=10,
                        concurrency=3,
                        auth_params={'username': 'test', 'password': 'test'},
                        dns_lookup=False
                    )
                    
                    return walker.discover_topology(seed_ip, 'cisco_ios')
            
            metrics = self.measure_performance(discovery_test)
            metrics.test_name = f"small_network_{device_count}_devices"
            results.append(metrics)
            
            # Validate performance expectations for small networks
            self.assertLess(metrics.execution_time, 30.0, 
                          f"Small network ({device_count} devices) should complete within 30 seconds")
            self.assertLess(metrics.memory_usage_mb, 100.0,
                          f"Small network should use less than 100MB memory")
        
        # Performance should scale reasonably
        if len(results) >= 2:
            time_ratio = results[1].execution_time / results[0].execution_time
            self.assertLess(time_ratio, 3.0, "Performance should scale reasonably with network size")
    
    def test_medium_network_performance(self):
        """Test performance with medium network (50-100 devices)."""
        device_counts = [50, 100]
        results = []
        
        for device_count in device_counts:
            device_ips = self.create_large_topology(device_count)
            seed_ip = list(device_ips.values())[0]
            
            def discovery_test():
                with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                    def mock_connect_side_effect(host, platform, auth_params):
                        if host in self.simulator.devices:
                            device = self.simulator.devices[host]
                            # Add small delay to simulate real network conditions
                            time.sleep(0.01)
                            
                            mock_connection = Mock()
                            mock_connection.base_prompt = f"{device.hostname}#"
                            mock_connection.send_command.side_effect = lambda cmd, **kwargs: (
                                device.get_cdp_neighbors_output() if "cdp neighbors detail" in cmd
                                else device.get_version_output() if "version" in cmd
                                else device.hostname if "hostname" in cmd
                                else ""
                            )
                            mock_connection.find_prompt.return_value = f"{device.hostname}#"
                            return mock_connection, 'ssh'
                        return None, None
                    
                    mock_connect.side_effect = mock_connect_side_effect
                    
                    walker = NetworkWalker(
                        max_depth=10,
                        concurrency=5,
                        auth_params={'username': 'test', 'password': 'test'},
                        dns_lookup=False
                    )
                    
                    return walker.discover_topology(seed_ip, 'cisco_ios')
            
            metrics = self.measure_performance(discovery_test)
            metrics.test_name = f"medium_network_{device_count}_devices"
            results.append(metrics)
            
            # Validate performance expectations for medium networks
            self.assertLess(metrics.execution_time, 300.0,  # 5 minutes
                          f"Medium network ({device_count} devices) should complete within 5 minutes")
            self.assertLess(metrics.memory_usage_mb, 500.0,
                          f"Medium network should use less than 500MB memory")
    
    def test_large_network_performance(self):
        """Test performance with large network (500+ devices)."""
        device_count = 500
        device_ips = self.create_large_topology(device_count)
        seed_ip = list(device_ips.values())[0]
        
        def discovery_test():
            with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                def mock_connect_side_effect(host, platform, auth_params):
                    if host in self.simulator.devices:
                        device = self.simulator.devices[host]
                        # Add realistic delay
                        time.sleep(0.02)
                        
                        mock_connection = Mock()
                        mock_connection.base_prompt = f"{device.hostname}#"
                        mock_connection.send_command.side_effect = lambda cmd, **kwargs: (
                            device.get_cdp_neighbors_output() if "cdp neighbors detail" in cmd
                            else device.get_version_output() if "version" in cmd
                            else device.hostname if "hostname" in cmd
                            else ""
                        )
                        mock_connection.find_prompt.return_value = f"{device.hostname}#"
                        return mock_connection, 'ssh'
                    return None, None
                
                mock_connect.side_effect = mock_connect_side_effect
                
                walker = NetworkWalker(
                    max_depth=10,
                    concurrency=10,
                    auth_params={'username': 'test', 'password': 'test'},
                    dns_lookup=False
                )
                
                return walker.discover_topology(seed_ip, 'cisco_ios')
        
        metrics = self.measure_performance(discovery_test)
        metrics.test_name = f"large_network_{device_count}_devices"
        
        # Validate performance expectations for large networks
        self.assertLess(metrics.execution_time, 1800.0,  # 30 minutes
                      f"Large network ({device_count} devices) should complete within 30 minutes")
        self.assertLess(metrics.memory_usage_mb, 2000.0,  # 2GB
                      f"Large network should use less than 2GB memory")


class ConcurrencyPerformanceTests(PerformanceTestBase):
    """Tests for concurrent connection performance."""
    
    def test_concurrency_scaling(self):
        """Test how performance scales with different concurrency levels."""
        device_count = 50
        device_ips = self.create_large_topology(device_count)
        seed_ip = list(device_ips.values())[0]
        
        concurrency_levels = [1, 2, 5, 10, 20]
        results = []
        
        for concurrency in concurrency_levels:
            def discovery_test():
                with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                    def mock_connect_side_effect(host, platform, auth_params):
                        if host in self.simulator.devices:
                            device = self.simulator.devices[host]
                            # Simulate network delay
                            time.sleep(0.1)
                            
                            mock_connection = Mock()
                            mock_connection.base_prompt = f"{device.hostname}#"
                            mock_connection.send_command.side_effect = lambda cmd, **kwargs: (
                                device.get_cdp_neighbors_output() if "cdp neighbors detail" in cmd
                                else device.get_version_output() if "version" in cmd
                                else device.hostname if "hostname" in cmd
                                else ""
                            )
                            mock_connection.find_prompt.return_value = f"{device.hostname}#"
                            return mock_connection, 'ssh'
                        return None, None
                    
                    mock_connect.side_effect = mock_connect_side_effect
                    
                    walker = NetworkWalker(
                        max_depth=10,
                        concurrency=concurrency,
                        auth_params={'username': 'test', 'password': 'test'},
                        dns_lookup=False
                    )
                    
                    return walker.discover_topology(seed_ip, 'cisco_ios')
            
            metrics = self.measure_performance(discovery_test)
            metrics.test_name = f"concurrency_{concurrency}"
            results.append(metrics)
        
        # Validate concurrency scaling
        # Higher concurrency should generally improve performance up to a point
        sequential_time = results[0].execution_time
        best_concurrent_time = min(result.execution_time for result in results[1:])
        
        improvement_ratio = sequential_time / best_concurrent_time
        self.assertGreater(improvement_ratio, 1.5, 
                         "Concurrency should provide significant performance improvement")
        
        # Very high concurrency shouldn't degrade performance too much
        highest_concurrency_time = results[-1].execution_time
        degradation_ratio = highest_concurrency_time / best_concurrent_time
        self.assertLess(degradation_ratio, 2.0,
                       "Very high concurrency shouldn't cause severe performance degradation")


class MemoryPerformanceTests(PerformanceTestBase):
    """Tests for memory usage and memory leak detection."""
    
    def test_memory_usage_scaling(self):
        """Test how memory usage scales with network size."""
        device_counts = [10, 50, 100, 200]
        memory_usage_results = []
        
        for device_count in device_counts:
            # Force garbage collection before test
            gc.collect()
            
            device_ips = self.create_large_topology(device_count)
            seed_ip = list(device_ips.values())[0]
            
            def discovery_test():
                with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                    def mock_connect_side_effect(host, platform, auth_params):
                        if host in self.simulator.devices:
                            device = self.simulator.devices[host]
                            mock_connection = Mock()
                            mock_connection.base_prompt = f"{device.hostname}#"
                            mock_connection.send_command.side_effect = lambda cmd, **kwargs: (
                                device.get_cdp_neighbors_output() if "cdp neighbors detail" in cmd
                                else device.get_version_output() if "version" in cmd
                                else device.hostname if "hostname" in cmd
                                else ""
                            )
                            mock_connection.find_prompt.return_value = f"{device.hostname}#"
                            return mock_connection, 'ssh'
                        return None, None
                    
                    mock_connect.side_effect = mock_connect_side_effect
                    
                    walker = NetworkWalker(
                        max_depth=10,
                        concurrency=5,
                        auth_params={'username': 'test', 'password': 'test'},
                        dns_lookup=False
                    )
                    
                    discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
                    
                    # Test memory optimization
                    walker.optimize_memory_usage()
                    
                    return discovered_links
            
            metrics = self.measure_performance(discovery_test)
            memory_usage_results.append((device_count, metrics.memory_usage_mb))
            
            # Memory usage should be reasonable for network size
            memory_per_device = metrics.memory_usage_mb / device_count
            self.assertLess(memory_per_device, 5.0,  # 5MB per device max
                          f"Memory usage per device should be reasonable: {memory_per_device:.2f}MB")
        
        # Check memory scaling is reasonable (should be roughly linear)
        if len(memory_usage_results) >= 2:
            # Calculate memory growth rate
            small_devices, small_memory = memory_usage_results[0]
            large_devices, large_memory = memory_usage_results[-1]
            
            device_ratio = large_devices / small_devices
            memory_ratio = large_memory / small_memory if small_memory > 0 else float('inf')
            
            # Memory growth should be roughly proportional to device count
            # Allow for some overhead, so memory ratio should be less than 2x device ratio
            self.assertLess(memory_ratio, device_ratio * 2,
                          f"Memory scaling should be reasonable: {memory_ratio:.2f}x for {device_ratio:.2f}x devices")
    
    def test_memory_leak_detection(self):
        """Test for memory leaks during repeated discoveries."""
        device_count = 20
        iterations = 5
        memory_measurements = []
        
        for iteration in range(iterations):
            # Force garbage collection before each iteration
            gc.collect()
            
            # Measure memory before discovery
            process = psutil.Process()
            memory_before = process.memory_info().rss / 1024 / 1024  # MB
            
            device_ips = self.create_large_topology(device_count)
            seed_ip = list(device_ips.values())[0]
            
            with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                def mock_connect_side_effect(host, platform, auth_params):
                    if host in self.simulator.devices:
                        device = self.simulator.devices[host]
                        mock_connection = Mock()
                        mock_connection.base_prompt = f"{device.hostname}#"
                        mock_connection.send_command.side_effect = lambda cmd, **kwargs: (
                            device.get_cdp_neighbors_output() if "cdp neighbors detail" in cmd
                            else device.get_version_output() if "version" in cmd
                            else device.hostname if "hostname" in cmd
                            else ""
                        )
                        mock_connection.find_prompt.return_value = f"{device.hostname}#"
                        return mock_connection, 'ssh'
                    return None, None
                
                mock_connect.side_effect = mock_connect_side_effect
                
                walker = NetworkWalker(
                    max_depth=10,
                    concurrency=3,
                    auth_params={'username': 'test', 'password': 'test'},
                    dns_lookup=False
                )
                
                discovered_links = walker.discover_topology(seed_ip, 'cisco_ios')
                
                # Optimize memory after discovery
                walker.optimize_memory_usage()
            
            # Measure memory after discovery and cleanup
            gc.collect()
            memory_after = process.memory_info().rss / 1024 / 1024  # MB
            memory_measurements.append(memory_after - memory_before)
        
        # Check for memory leaks
        if len(memory_measurements) >= 3:
            # Calculate trend in memory usage
            early_avg = statistics.mean(memory_measurements[:2])
            late_avg = statistics.mean(memory_measurements[-2:])
            
            memory_growth = late_avg - early_avg
            
            # Memory growth should be minimal (less than 50MB over iterations)
            self.assertLess(memory_growth, 50.0,
                          f"Potential memory leak detected: {memory_growth:.2f}MB growth over iterations")


class ExportPerformanceTests(PerformanceTestBase):
    """Tests for export functionality performance."""
    
    def test_excel_export_performance(self):
        """Test Excel export performance with different data sizes."""
        link_counts = [100, 500, 1000, 2000]
        results = []
        
        for link_count in link_counts:
            # Create test data
            test_links = []
            test_inventory = []
            
            for i in range(link_count):
                link = NetworkLink(
                    local_device=f"device-{i//10:03d}",
                    local_interface=f"GigabitEthernet0/{i%24+1}",
                    neighbor_device_id=f"device-{(i+1)//10:03d}",
                    neighbor_ip_address=f"192.168.{i//254+1}.{i%254+1}",
                    neighbor_platform="cisco WS-C3750X-24T",
                    neighbor_interface=f"GigabitEthernet0/{(i+1)%24+1}",
                    capabilities="Switch",
                    holdtime=180,
                    depth=i//100,
                    collection_timestamp=datetime.now(),
                    status="success"
                )
                test_links.append(link)
                
                # Add inventory for every 10th link
                if i % 10 == 0:
                    inventory = DeviceInventory(
                        hostname=f"device-{i//10:03d}",
                        ip_address=f"192.168.{i//254+1}.{i%254+1}",
                        platform="cisco WS-C3750X-24T",
                        capabilities="Switch",
                        ios_version="15.2(4)E7",
                        hardware_model="WS-C3750X-24T",
                        serial_number=f"FCW{i:08d}",
                        collection_timestamp=datetime.now(),
                        depth=i//100,
                        status="success"
                    )
                    test_inventory.append(inventory)
            
            def export_test():
                import tempfile
                with tempfile.TemporaryDirectory() as temp_dir:
                    exporter = ExcelExporter(output_dir=temp_dir)
                    return exporter.export_topology(test_links, "192.168.1.1", test_inventory)
            
            metrics = self.measure_performance(export_test)
            metrics.test_name = f"excel_export_{link_count}_links"
            results.append(metrics)
            
            # Export should complete in reasonable time
            max_time = 60 + (link_count / 100)  # Base 60s + 1s per 100 links
            self.assertLess(metrics.execution_time, max_time,
                          f"Excel export of {link_count} links should complete within {max_time}s")
        
        # Performance should scale reasonably with data size
        if len(results) >= 2:
            small_result = results[0]
            large_result = results[-1]
            
            data_ratio = link_counts[-1] / link_counts[0]
            time_ratio = large_result.execution_time / small_result.execution_time
            
            # Time scaling should be reasonable (less than quadratic)
            self.assertLess(time_ratio, data_ratio ** 1.5,
                          f"Export time scaling should be reasonable: {time_ratio:.2f}x for {data_ratio:.2f}x data")


class BenchmarkTests(PerformanceTestBase):
    """Comprehensive benchmark tests for performance regression detection."""
    
    def test_discovery_benchmark_suite(self):
        """Run comprehensive discovery benchmarks."""
        benchmark_scenarios = [
            ("linear_10", lambda: self.simulator.create_linear_topology(10)),
            ("star_20", lambda: self.simulator.create_star_topology(20)),
            ("mesh_8", lambda: self.simulator.create_mesh_topology(8)),
            ("hierarchical_50", lambda: self.create_hierarchical_topology(50))
        ]
        
        benchmark_results = {}
        
        for scenario_name, topology_creator in benchmark_scenarios:
            device_ips = topology_creator()
            seed_ip = list(device_ips.values())[0]
            
            def benchmark_discovery():
                with patch('cdp_walker.network.ssh_manager.SSHManager.connect_device') as mock_connect:
                    def mock_connect_side_effect(host, platform, auth_params):
                        if host in self.simulator.devices:
                            device = self.simulator.devices[host]
                            # Add realistic delay based on scenario
                            delay = 0.05 if "hierarchical" in scenario_name else 0.02
                            time.sleep(delay)
                            
                            mock_connection = Mock()
                            mock_connection.base_prompt = f"{device.hostname}#"
                            mock_connection.send_command.side_effect = lambda cmd, **kwargs: (
                                device.get_cdp_neighbors_output() if "cdp neighbors detail" in cmd
                                else device.get_version_output() if "version" in cmd
                                else device.hostname if "hostname" in cmd
                                else ""
                            )
                            mock_connection.find_prompt.return_value = f"{device.hostname}#"
                            return mock_connection, 'ssh'
                        return None, None
                    
                    mock_connect.side_effect = mock_connect_side_effect
                    
                    walker = NetworkWalker(
                        max_depth=10,
                        concurrency=5,
                        auth_params={'username': 'test', 'password': 'test'},
                        dns_lookup=False
                    )
                    
                    return walker.discover_topology(seed_ip, 'cisco_ios')
            
            # Run benchmark multiple times for statistical significance
            run_times = []
            memory_usages = []
            
            for run in range(3):
                metrics = self.measure_performance(benchmark_discovery)
                run_times.append(metrics.execution_time)
                memory_usages.append(metrics.memory_usage_mb)
            
            benchmark_results[scenario_name] = {
                'avg_time': statistics.mean(run_times),
                'min_time': min(run_times),
                'max_time': max(run_times),
                'std_time': statistics.stdev(run_times) if len(run_times) > 1 else 0,
                'avg_memory': statistics.mean(memory_usages),
                'max_memory': max(memory_usages),
                'device_count': len(device_ips)
            }
        
        # Validate benchmark results meet performance targets
        performance_targets = {
            'linear_10': {'max_time': 15.0, 'max_memory': 50.0},
            'star_20': {'max_time': 30.0, 'max_memory': 100.0},
            'mesh_8': {'max_time': 20.0, 'max_memory': 80.0},
            'hierarchical_50': {'max_time': 120.0, 'max_memory': 300.0}
        }
        
        for scenario_name, results in benchmark_results.items():
            if scenario_name in performance_targets:
                targets = performance_targets[scenario_name]
                
                self.assertLess(results['avg_time'], targets['max_time'],
                              f"{scenario_name} average time should be under {targets['max_time']}s")
                self.assertLess(results['max_memory'], targets['max_memory'],
                              f"{scenario_name} memory usage should be under {targets['max_memory']}MB")
        
        # Store benchmark results for regression testing
        self._store_benchmark_results(benchmark_results)
    
    def _store_benchmark_results(self, results: Dict[str, Any]):
        """Store benchmark results for future regression testing."""
        import json
        from pathlib import Path
        
        # Create benchmark results directory
        results_dir = Path("test_results/benchmarks")
        results_dir.mkdir(parents=True, exist_ok=True)
        
        # Store results with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = results_dir / f"benchmark_results_{timestamp}.json"
        
        with open(results_file, 'w') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'results': results
            }, f, indent=2)


if __name__ == '__main__':
    # Run performance tests
    unittest.main(verbosity=2)