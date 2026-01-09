"""
Property-Based Testing Framework for CDP Network Discovery Tool.

This module implements property-based tests using the Hypothesis library
to validate system behavior across a wide range of inputs and scenarios.

Author: Mark Oldham
"""

import unittest
import string
import ipaddress
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume, example
from hypothesis.stateful import RuleBasedStateMachine, rule, initialize, invariant
import hypothesis.strategies as st

from ..parser.cdp_parser import CDPParser, CDPNeighbor
from ..network.network_walker import NetworkWalker, NetworkLink, DeviceInfo, DeviceInventory
from ..utils.exclusion_checker import ExclusionChecker
from ..config.config_manager import ConfigManager


# Custom strategies for network-related data
@st.composite
def ip_addresses(draw):
    """Generate valid IPv4 addresses."""
    octets = [draw(st.integers(min_value=1, max_value=254)) for _ in range(4)]
    return ".".join(map(str, octets))


@st.composite
def hostnames(draw):
    """Generate valid network hostnames."""
    # Generate hostname components
    components = draw(st.lists(
        st.text(
            alphabet=string.ascii_lowercase + string.digits + '-',
            min_size=1,
            max_size=15
        ).filter(lambda x: not x.startswith('-') and not x.endswith('-')),
        min_size=1,
        max_size=3
    ))
    
    hostname = '-'.join(components)
    
    # Ensure hostname is valid
    assume(len(hostname) <= 63)
    assume(not hostname.startswith('-'))
    assume(not hostname.endswith('-'))
    assume(hostname.replace('-', '').isalnum())
    
    return hostname


@st.composite
def interface_names(draw):
    """Generate valid Cisco interface names."""
    interface_types = [
        'GigabitEthernet', 'FastEthernet', 'TenGigabitEthernet',
        'Ethernet', 'Serial', 'Loopback', 'Vlan', 'Port-channel'
    ]
    
    interface_type = draw(st.sampled_from(interface_types))
    slot = draw(st.integers(min_value=0, max_value=9))
    port = draw(st.integers(min_value=0, max_value=48))
    
    return f"{interface_type}{slot}/{port}"


@st.composite
def platform_names(draw):
    """Generate valid Cisco platform names."""
    platforms = [
        'cisco WS-C2960-24TT-L',
        'cisco WS-C3750-24TS',
        'cisco ISR4331/K9',
        'cisco ASR1001-X',
        'cisco WS-C2960X-24TS-L',
        'cisco WS-C3850-24T',
        'cisco ISR4451/K9',
        'cisco ASR1006-X'
    ]
    
    return draw(st.sampled_from(platforms))


@st.composite
def cdp_neighbors(draw):
    """Generate valid CDP neighbor data."""
    return CDPNeighbor(
        device_id=draw(hostnames()),
        ip_address=draw(ip_addresses()),
        platform=draw(platform_names()),
        local_interface=draw(interface_names()),
        remote_interface=draw(interface_names()),
        capabilities=draw(st.sampled_from(['Router', 'Switch', 'Router Switch', 'Phone', 'Host'])),
        holdtime=draw(st.integers(min_value=10, max_value=300))
    )


@st.composite
def network_links(draw):
    """Generate valid network link data."""
    return NetworkLink(
        local_device=draw(hostnames()),
        local_interface=draw(interface_names()),
        neighbor_device_id=draw(hostnames()),
        neighbor_ip_address=draw(ip_addresses()),
        neighbor_platform=draw(platform_names()),
        neighbor_interface=draw(interface_names()),
        capabilities=draw(st.sampled_from(['Router', 'Switch', 'Router Switch', 'Phone', 'Host'])),
        holdtime=draw(st.integers(min_value=10, max_value=300)),
        depth=draw(st.integers(min_value=0, max_value=10)),
        collection_timestamp=datetime.now(),
        status=draw(st.sampled_from(['success', 'failed', 'timeout', 'auth_failed']))
    )


@st.composite
def device_inventory(draw):
    """Generate valid device inventory data."""
    return DeviceInventory(
        hostname=draw(hostnames()),
        ip_address=draw(ip_addresses()),
        platform=draw(platform_names()),
        capabilities=draw(st.sampled_from(['Router', 'Switch', 'Router Switch', 'Phone', 'Host'])),
        last_reboot_time=draw(st.text(min_size=10, max_size=50)),
        reboot_reason=draw(st.text(min_size=5, max_size=100)),
        uptime=draw(st.text(min_size=5, max_size=50)),
        ios_version=draw(st.text(min_size=5, max_size=30)),
        hardware_model=draw(st.text(min_size=5, max_size=50)),
        serial_number=draw(st.text(alphabet=string.ascii_uppercase + string.digits, min_size=8, max_size=15)),
        collection_timestamp=datetime.now(),
        depth=draw(st.integers(min_value=0, max_value=10)),
        status=draw(st.sampled_from(['success', 'failed', 'timeout', 'auth_failed']))
    )


class CDPParserPropertyTests(unittest.TestCase):
    """Property-based tests for CDP parser functionality."""
    
    def setUp(self):
        self.parser = CDPParser()
    
    @given(st.text())
    def test_parse_cdp_detail_never_crashes(self, cdp_output):
        """Property: CDP parser should never crash on any input."""
        try:
            result = self.parser.parse_cdp_detail(cdp_output, "test-device")
            # Result should always be a list (possibly empty)
            self.assertIsInstance(result, list)
        except Exception as e:
            self.fail(f"CDP parser crashed on input: {e}")
    
    @given(st.lists(cdp_neighbors(), min_size=1, max_size=10))
    def test_parse_generated_cdp_output_roundtrip(self, neighbors):
        """Property: Generated CDP output should parse back to equivalent neighbors."""
        # Generate CDP output from neighbors
        cdp_output = self._generate_cdp_output(neighbors)
        
        # Parse the generated output
        parsed_neighbors = self.parser.parse_cdp_detail(cdp_output, "test-device")
        
        # Should parse at least as many neighbors as we generated
        self.assertGreaterEqual(len(parsed_neighbors), len(neighbors))
        
        # Check that key information is preserved
        for original, parsed in zip(neighbors, parsed_neighbors):
            self.assertEqual(original.device_id, parsed.device_id)
            self.assertEqual(original.ip_address, parsed.ip_address)
            self.assertEqual(original.platform, parsed.platform)
    
    def _generate_cdp_output(self, neighbors: List[CDPNeighbor]) -> str:
        """Generate mock CDP output from neighbor list."""
        output_lines = []
        
        for neighbor in neighbors:
            output_lines.extend([
                "-------------------------",
                f"Device ID: {neighbor.device_id}",
                f"Entry address(es): ",
                f"  IP address: {neighbor.ip_address}",
                f"Platform: {neighbor.platform},  Capabilities: {neighbor.capabilities}",
                f"Interface: {neighbor.local_interface},  Port ID (outgoing port): {neighbor.remote_interface}",
                f"Holdtime : {neighbor.holdtime} sec",
                "",
                "Version :",
                f"Cisco IOS Software, {neighbor.platform} Software",
                ""
            ])
        
        return "\n".join(output_lines)
    
    @given(st.text(min_size=1, max_size=1000))
    def test_parse_cdp_output_consistency(self, cdp_output):
        """Property: Parsing the same input multiple times should yield identical results."""
        result1 = self.parser.parse_cdp_detail(cdp_output, "test-device")
        result2 = self.parser.parse_cdp_detail(cdp_output, "test-device")
        
        self.assertEqual(len(result1), len(result2))
        
        for neighbor1, neighbor2 in zip(result1, result2):
            self.assertEqual(neighbor1.device_id, neighbor2.device_id)
            self.assertEqual(neighbor1.ip_address, neighbor2.ip_address)
            self.assertEqual(neighbor1.platform, neighbor2.platform)
    
    @given(st.lists(st.text(min_size=1, max_size=100), min_size=1, max_size=20))
    def test_parse_malformed_cdp_entries(self, malformed_lines):
        """Property: Parser should handle malformed CDP entries gracefully."""
        cdp_output = "\n".join(malformed_lines)
        
        try:
            result = self.parser.parse_cdp_detail(cdp_output, "test-device")
            self.assertIsInstance(result, list)
            # All parsed neighbors should have valid basic fields
            for neighbor in result:
                self.assertIsInstance(neighbor.device_id, str)
                self.assertIsInstance(neighbor.ip_address, str)
                self.assertIsInstance(neighbor.platform, str)
        except Exception as e:
            self.fail(f"Parser should handle malformed input gracefully: {e}")


class NetworkWalkerPropertyTests(unittest.TestCase):
    """Property-based tests for network walker functionality."""
    
    def setUp(self):
        self.auth_params = {
            'username': 'test_user',
            'password': 'test_pass',
            'enable_password': 'test_enable'
        }
    
    @given(
        st.integers(min_value=0, max_value=10),
        st.integers(min_value=1, max_value=10),
        ip_addresses()
    )
    def test_network_walker_initialization_properties(self, max_depth, concurrency, seed_host):
        """Property: NetworkWalker should initialize correctly with valid parameters."""
        walker = NetworkWalker(
            max_depth=max_depth,
            concurrency=concurrency,
            auth_params=self.auth_params,
            dns_lookup=False
        )
        
        self.assertEqual(walker.max_depth, max_depth)
        self.assertEqual(walker.concurrency, concurrency)
        self.assertEqual(len(walker.visited_devices), 0)
        self.assertEqual(len(walker.discovered_links), 0)
        self.assertEqual(len(walker.device_inventory), 0)
    
    @given(st.lists(network_links(), min_size=0, max_size=100))
    def test_memory_optimization_properties(self, links):
        """Property: Memory optimization should preserve data integrity."""
        walker = NetworkWalker(
            max_depth=5,
            concurrency=2,
            auth_params=self.auth_params,
            dns_lookup=False
        )
        
        # Add links to walker
        walker.discovered_links = links
        
        # Get original counts
        original_link_count = len(walker.discovered_links)
        
        # Optimize memory
        walker.optimize_memory_usage()
        
        # Memory optimization should not increase the number of items
        self.assertLessEqual(len(walker.discovered_links), original_link_count)
        
        # All remaining links should be valid
        for link in walker.discovered_links:
            self.assertIsInstance(link.local_device, str)
            self.assertIsInstance(link.neighbor_device_id, str)
            self.assertIsInstance(link.status, str)
    
    @given(st.lists(device_inventory(), min_size=0, max_size=50))
    def test_device_inventory_generator_properties(self, inventory_items):
        """Property: Device inventory generators should yield all items exactly once."""
        walker = NetworkWalker(
            max_depth=5,
            concurrency=2,
            auth_params=self.auth_params,
            dns_lookup=False
        )
        
        # Add inventory items
        walker.device_inventory = inventory_items
        
        # Collect items from generator
        generated_items = list(walker.get_inventory_generator())
        
        # Should yield exactly the same number of items
        self.assertEqual(len(generated_items), len(inventory_items))
        
        # Should yield the same items (order may differ)
        for original_item in inventory_items:
            found = False
            for generated_item in generated_items:
                if (original_item.hostname == generated_item.hostname and 
                    original_item.ip_address == generated_item.ip_address):
                    found = True
                    break
            self.assertTrue(found, f"Generated items should include {original_item.hostname}")
    
    @given(st.lists(network_links(), min_size=0, max_size=50))
    def test_successful_links_filter_property(self, links):
        """Property: Successful links generator should only yield successful links."""
        walker = NetworkWalker(
            max_depth=5,
            concurrency=2,
            auth_params=self.auth_params,
            dns_lookup=False
        )
        
        # Add links
        walker.discovered_links = links
        
        # Get successful links via generator
        successful_links = list(walker.get_successful_links_generator())
        
        # All yielded links should have success status
        for link in successful_links:
            self.assertEqual(link.status, "success")
        
        # Count should match manual filtering
        manual_count = len([l for l in links if l.status == "success"])
        self.assertEqual(len(successful_links), manual_count)


class ExclusionCheckerPropertyTests(unittest.TestCase):
    """Property-based tests for exclusion checker functionality."""
    
    @given(
        st.lists(hostnames(), min_size=0, max_size=10),
        st.lists(st.text(min_size=7, max_size=18).filter(lambda x: '/' in x), min_size=0, max_size=5),
        hostnames(),
        ip_addresses()
    )
    def test_exclusion_checker_consistency(self, hostname_patterns, ip_ranges, test_hostname, test_ip):
        """Property: Exclusion checker should be consistent across multiple calls."""
        hostname_exclusions = ','.join(hostname_patterns)
        ip_exclusions = ','.join(ip_ranges)
        
        checker = ExclusionChecker(hostname_exclusions, ip_exclusions)
        
        # Check the same device multiple times
        result1 = checker.is_device_excluded(test_hostname, test_ip)
        result2 = checker.is_device_excluded(test_hostname, test_ip)
        result3 = checker.is_device_excluded(test_hostname, test_ip)
        
        # Results should be identical
        self.assertEqual(result1, result2)
        self.assertEqual(result2, result3)
    
    @given(hostnames(), ip_addresses())
    def test_empty_exclusions_never_exclude(self, hostname, ip_address):
        """Property: Empty exclusion lists should never exclude any device."""
        checker = ExclusionChecker("", "")
        
        is_excluded, reason = checker.is_device_excluded(hostname, ip_address)
        
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")
    
    @given(
        st.text(min_size=1, max_size=50),
        hostnames(),
        ip_addresses()
    )
    def test_exact_hostname_match_excludes(self, exclusion_pattern, test_hostname, test_ip):
        """Property: Exact hostname matches should be excluded."""
        # Use the test hostname as the exclusion pattern
        checker = ExclusionChecker(test_hostname, "")
        
        is_excluded, reason = checker.is_device_excluded(test_hostname, test_ip)
        
        self.assertTrue(is_excluded)
        self.assertIn("hostname", reason.lower())


class ConfigurationPropertyTests(unittest.TestCase):
    """Property-based tests for configuration management."""
    
    @given(
        st.text(alphabet=string.ascii_letters + string.digits + '_', min_size=1, max_size=50),
        st.one_of(
            st.text(min_size=0, max_size=100),
            st.integers(),
            st.booleans(),
            st.floats(allow_nan=False, allow_infinity=False)
        )
    )
    def test_config_roundtrip_property(self, option_name, option_value):
        """Property: Configuration values should roundtrip correctly."""
        config = ConfigManager()
        
        # Set the option
        config.set_option(option_name, option_value)
        
        # Get the option back
        retrieved_value = config.get_option(option_name)
        
        # Should get back the same value (with possible type conversion)
        if isinstance(option_value, str):
            self.assertEqual(str(retrieved_value), option_value)
        elif isinstance(option_value, bool):
            # Boolean values might be stored as strings
            if isinstance(retrieved_value, str):
                self.assertEqual(retrieved_value.lower(), str(option_value).lower())
            else:
                self.assertEqual(retrieved_value, option_value)
        else:
            # For numeric types, allow for string conversion
            self.assertEqual(str(retrieved_value), str(option_value))


class NetworkTopologyStateMachine(RuleBasedStateMachine):
    """Stateful property-based testing for network topology discovery."""
    
    def __init__(self):
        super().__init__()
        self.devices = {}
        self.connections = []
        self.discovered_links = []
    
    @initialize()
    def setup(self):
        """Initialize the state machine."""
        self.devices = {}
        self.connections = []
        self.discovered_links = []
    
    @rule(
        hostname=hostnames(),
        ip_address=ip_addresses(),
        platform=platform_names()
    )
    def add_device(self, hostname, ip_address, platform):
        """Add a device to the topology."""
        assume(ip_address not in self.devices)
        
        self.devices[ip_address] = {
            'hostname': hostname,
            'ip_address': ip_address,
            'platform': platform,
            'neighbors': []
        }
    
    @rule(
        data=st.data()
    )
    def add_connection(self, data):
        """Add a connection between two devices."""
        assume(len(self.devices) >= 2)
        
        # Select two different devices
        device_ips = list(self.devices.keys())
        device1_ip = data.draw(st.sampled_from(device_ips))
        device2_ip = data.draw(st.sampled_from([ip for ip in device_ips if ip != device1_ip]))
        
        # Add bidirectional connection
        interface1 = data.draw(interface_names())
        interface2 = data.draw(interface_names())
        
        connection = {
            'device1_ip': device1_ip,
            'device2_ip': device2_ip,
            'interface1': interface1,
            'interface2': interface2
        }
        
        self.connections.append(connection)
        
        # Update device neighbor lists
        device1 = self.devices[device1_ip]
        device2 = self.devices[device2_ip]
        
        device1['neighbors'].append({
            'device_id': device2['hostname'],
            'ip_address': device2_ip,
            'platform': device2['platform'],
            'local_interface': interface1,
            'remote_interface': interface2
        })
        
        device2['neighbors'].append({
            'device_id': device1['hostname'],
            'ip_address': device1_ip,
            'platform': device1['platform'],
            'local_interface': interface2,
            'remote_interface': interface1
        })
    
    @rule()
    def simulate_discovery(self):
        """Simulate network discovery process."""
        if not self.devices:
            return
        
        # Create network links from connections
        self.discovered_links = []
        
        for connection in self.connections:
            device1 = self.devices[connection['device1_ip']]
            device2 = self.devices[connection['device2_ip']]
            
            # Create bidirectional links
            link1 = NetworkLink(
                local_device=device1['hostname'],
                local_interface=connection['interface1'],
                neighbor_device_id=device2['hostname'],
                neighbor_ip_address=device2['ip_address'],
                neighbor_platform=device2['platform'],
                neighbor_interface=connection['interface2'],
                capabilities='Switch',
                holdtime=180,
                depth=0,
                collection_timestamp=datetime.now(),
                status='success'
            )
            
            link2 = NetworkLink(
                local_device=device2['hostname'],
                local_interface=connection['interface2'],
                neighbor_device_id=device1['hostname'],
                neighbor_ip_address=device1['ip_address'],
                neighbor_platform=device1['platform'],
                neighbor_interface=connection['interface1'],
                capabilities='Switch',
                holdtime=180,
                depth=0,
                collection_timestamp=datetime.now(),
                status='success'
            )
            
            self.discovered_links.extend([link1, link2])
    
    @invariant()
    def topology_consistency(self):
        """Invariant: Topology should maintain consistency."""
        # Each connection should result in exactly 2 links (bidirectional)
        expected_links = len(self.connections) * 2
        self.assertEqual(len(self.discovered_links), expected_links)
        
        # Each link should reference valid devices
        device_hostnames = {device['hostname'] for device in self.devices.values()}
        device_ips = set(self.devices.keys())
        
        for link in self.discovered_links:
            self.assertIn(link.local_device, device_hostnames)
            self.assertIn(link.neighbor_device_id, device_hostnames)
            self.assertIn(link.neighbor_ip_address, device_ips)
    
    @invariant()
    def bidirectional_links(self):
        """Invariant: All connections should be bidirectional."""
        # For each link, there should be a corresponding reverse link
        for link in self.discovered_links:
            reverse_found = False
            for other_link in self.discovered_links:
                if (link.local_device == other_link.neighbor_device_id and
                    link.neighbor_device_id == other_link.local_device and
                    link.local_interface == other_link.neighbor_interface and
                    link.neighbor_interface == other_link.local_interface):
                    reverse_found = True
                    break
            
            self.assertTrue(reverse_found, f"No reverse link found for {link.local_device} -> {link.neighbor_device_id}")


# Test case to run the state machine
class StateMachineTests(unittest.TestCase):
    """Test case wrapper for state machine tests."""
    
    @settings(max_examples=50, stateful_step_count=20)
    def test_network_topology_state_machine(self):
        """Run the network topology state machine."""
        NetworkTopologyStateMachine.TestCase.settings = settings(
            max_examples=10,
            stateful_step_count=15,
            deadline=None
        )
        
        # Run the state machine test
        state_machine_test = NetworkTopologyStateMachine.TestCase()
        state_machine_test.runTest()


if __name__ == '__main__':
    # Run property-based tests
    unittest.main(verbosity=2)