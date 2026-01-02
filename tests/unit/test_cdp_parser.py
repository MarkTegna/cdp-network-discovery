#!/usr/bin/env python3
"""
Unit tests for CDP Parser Module

Tests CDP parsing functionality with various platform outputs and edge cases.
Author: Mark Oldham
Version: 1.0.0
"""

import unittest
import os
import sys
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from cdp_walker.parser.cdp_parser import CDPParser, CDPNeighbor


class TestCDPParser(unittest.TestCase):
    """Test cases for CDP Parser functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.parser = CDPParser()
        self.fixtures_dir = Path(__file__).parent.parent / 'fixtures'
        
    def _load_fixture(self, filename: str) -> str:
        """Load a test fixture file."""
        fixture_path = self.fixtures_dir / filename
        with open(fixture_path, 'r', encoding='utf-8') as f:
            return f.read()

    def test_ios_cdp_parsing(self):
        """Test parsing of IOS CDP output."""
        # Requirements: 3.2, 3.5
        output = self._load_fixture('ios_cdp_output.txt')
        neighbors = self.parser.parse_cdp_detail(output, 'TEST-DEVICE')
        
        # Should parse 3 neighbors from the fixture
        self.assertEqual(len(neighbors), 3)
        
        # Test first neighbor (SWITCH-01)
        neighbor1 = neighbors[0]
        self.assertEqual(neighbor1.device_id, 'SWITCH-01.example.com')
        self.assertEqual(neighbor1.ip_address, '192.168.1.10')
        self.assertEqual(neighbor1.platform, 'cisco WS-C3850-24T')
        self.assertEqual(neighbor1.local_interface, 'GigabitEthernet1/0/1')
        self.assertEqual(neighbor1.remote_interface, 'GigabitEthernet1/0/24')
        self.assertEqual(neighbor1.capabilities, 'Router Switch IGMP')
        self.assertEqual(neighbor1.holdtime, 179)
        
        # Test second neighbor (ROUTER-02) - has multiple IPs, should prefer IPv4
        neighbor2 = neighbors[1]
        self.assertEqual(neighbor2.device_id, 'ROUTER-02')
        self.assertEqual(neighbor2.ip_address, '10.0.1.1')  # Should prefer IPv4
        self.assertEqual(neighbor2.platform, 'Cisco ISR4331/K9')
        self.assertEqual(neighbor2.local_interface, 'GigabitEthernet1/0/2')
        self.assertEqual(neighbor2.remote_interface, 'GigabitEthernet0/0/1')
        self.assertEqual(neighbor2.capabilities, 'Router Source-Route-Bridge')
        self.assertEqual(neighbor2.holdtime, 165)
        
        # Test third neighbor (ACCESS-SW-03) - FastEthernet interface
        neighbor3 = neighbors[2]
        self.assertEqual(neighbor3.device_id, 'ACCESS-SW-03.corp.local')
        self.assertEqual(neighbor3.ip_address, '172.16.10.5')
        self.assertEqual(neighbor3.platform, 'cisco WS-C2960X-24TS-L')
        self.assertEqual(neighbor3.local_interface, 'FastEthernet0/1')
        self.assertEqual(neighbor3.remote_interface, 'GigabitEthernet1/0/1')
        self.assertEqual(neighbor3.capabilities, 'Switch IGMP')
        self.assertEqual(neighbor3.holdtime, 120)

    def test_nxos_cdp_parsing(self):
        """Test parsing of NX-OS CDP output."""
        # Requirements: 3.2, 3.5
        output = self._load_fixture('nxos_cdp_output.txt')
        neighbors = self.parser.parse_cdp_detail(output, 'NEXUS-TEST')
        
        # Should parse 3 neighbors from the fixture
        self.assertEqual(len(neighbors), 3)
        
        # Test first neighbor (NEXUS-CORE-01)
        neighbor1 = neighbors[0]
        self.assertEqual(neighbor1.device_id, 'NEXUS-CORE-01')
        self.assertEqual(neighbor1.ip_address, '10.1.1.1')
        self.assertEqual(neighbor1.platform, 'N9K-C9372PX')
        self.assertEqual(neighbor1.local_interface, 'Ethernet1/1')
        self.assertEqual(neighbor1.remote_interface, 'Ethernet1/48')
        self.assertEqual(neighbor1.capabilities, 'Router Switch IGMP Supports-STP-Dispute')
        self.assertEqual(neighbor1.holdtime, 179)
        
        # Test second neighbor (DIST-SW-02)
        neighbor2 = neighbors[1]
        self.assertEqual(neighbor2.device_id, 'DIST-SW-02')
        self.assertEqual(neighbor2.ip_address, '192.168.100.10')
        self.assertEqual(neighbor2.platform, 'N9K-C9396PX')
        self.assertEqual(neighbor2.local_interface, 'Ethernet1/2')
        self.assertEqual(neighbor2.remote_interface, 'Ethernet2/1')
        self.assertEqual(neighbor2.holdtime, 165)
        
        # Test third neighbor (ACCESS-01) - management interface
        neighbor3 = neighbors[2]
        self.assertEqual(neighbor3.device_id, 'ACCESS-01.example.com')
        self.assertEqual(neighbor3.ip_address, '172.20.1.100')  # Should prefer IPv4 over IPv6
        self.assertEqual(neighbor3.platform, 'N3K-C3172TQ-10GT')
        self.assertEqual(neighbor3.local_interface, 'mgmt0')  # Should preserve mgmt interface name
        self.assertEqual(neighbor3.remote_interface, 'GigabitEthernet0/1')
        self.assertEqual(neighbor3.holdtime, 120)

    def test_iosxe_cdp_parsing(self):
        """Test parsing of IOS-XE CDP output."""
        # Requirements: 3.2, 3.5
        output = self._load_fixture('iosxe_cdp_output.txt')
        neighbors = self.parser.parse_cdp_detail(output, 'IOSXE-TEST')
        
        # Should parse 3 neighbors from the fixture
        self.assertEqual(len(neighbors), 3)
        
        # Test first neighbor (CAT9K-STACK-01) - TenGig interfaces
        neighbor1 = neighbors[0]
        self.assertEqual(neighbor1.device_id, 'CAT9K-STACK-01')
        self.assertEqual(neighbor1.ip_address, '10.10.10.1')
        self.assertEqual(neighbor1.platform, 'cisco C9300-24T')
        self.assertEqual(neighbor1.local_interface, 'TenGigabitEthernet1/1/1')
        self.assertEqual(neighbor1.remote_interface, 'TenGigabitEthernet2/1/1')
        self.assertEqual(neighbor1.capabilities, 'Router Switch IGMP')
        self.assertEqual(neighbor1.holdtime, 175)
        
        # Test second neighbor (CORE-RTR-01) - multiple IP addresses
        neighbor2 = neighbors[1]
        self.assertEqual(neighbor2.device_id, 'CORE-RTR-01.enterprise.local')
        self.assertEqual(neighbor2.ip_address, '203.0.113.1')  # Should get first IPv4
        self.assertEqual(neighbor2.platform, 'Cisco ISR4451/K9')
        self.assertEqual(neighbor2.local_interface, 'GigabitEthernet1/0/1')
        self.assertEqual(neighbor2.remote_interface, 'GigabitEthernet0/0/0')
        self.assertEqual(neighbor2.holdtime, 150)
        
        # Test third neighbor (WIRELESS-CTRL-01) - Wireless controller
        neighbor3 = neighbors[2]
        self.assertEqual(neighbor3.device_id, 'WIRELESS-CTRL-01')
        self.assertEqual(neighbor3.ip_address, '192.168.50.10')
        self.assertEqual(neighbor3.platform, 'Cisco AIR-CT5520-K9')
        self.assertEqual(neighbor3.local_interface, 'GigabitEthernet1/0/5')
        self.assertEqual(neighbor3.remote_interface, 'GigabitEthernet1')
        self.assertEqual(neighbor3.holdtime, 140)

    def test_malformed_cdp_output(self):
        """Test parsing of malformed CDP output."""
        # Requirements: 3.4
        output = self._load_fixture('malformed_cdp_output.txt')
        neighbors = self.parser.parse_cdp_detail(output, 'MALFORMED-TEST')
        
        # Should handle malformed entries gracefully
        # Some entries may be parsed partially, others may be skipped
        self.assertIsInstance(neighbors, list)
        
        # Find the multi-IP device to test IPv4 preference
        multi_ip_neighbor = None
        for neighbor in neighbors:
            if neighbor.device_id == 'MULTI-IP-DEVICE':
                multi_ip_neighbor = neighbor
                break
        
        if multi_ip_neighbor:
            # Should prefer first IPv4 address (192.168.1.100)
            self.assertEqual(multi_ip_neighbor.ip_address, '192.168.1.100')
        
        # Find the device with special characters
        special_char_neighbor = None
        for neighbor in neighbors:
            if 'SPECIAL-CHARS-DEVICE' in neighbor.device_id:
                special_char_neighbor = neighbor
                break
        
        if special_char_neighbor:
            # Should handle special characters in device ID
            self.assertIn('SPECIAL-CHARS-DEVICE', special_char_neighbor.device_id)
            self.assertEqual(special_char_neighbor.ip_address, '10.255.255.1')

    def test_empty_cdp_output(self):
        """Test parsing of empty or disabled CDP output."""
        # Requirements: 3.4
        output = self._load_fixture('empty_cdp_output.txt')
        neighbors = self.parser.parse_cdp_detail(output, 'EMPTY-TEST')
        
        # Should return empty list for disabled CDP
        self.assertEqual(len(neighbors), 0)
        
        # Test completely empty output
        empty_neighbors = self.parser.parse_cdp_detail('', 'EMPTY-TEST')
        self.assertEqual(len(empty_neighbors), 0)
        
        # Test None output
        none_neighbors = self.parser.parse_cdp_detail(None, 'EMPTY-TEST')
        self.assertEqual(len(none_neighbors), 0)

    def test_no_ip_cdp_output(self):
        """Test parsing of CDP output with missing IP addresses."""
        # Requirements: 3.4
        output = self._load_fixture('no_ip_cdp_output.txt')
        neighbors = self.parser.parse_cdp_detail(output, 'NO-IP-TEST')
        
        # Should parse neighbors even without IP addresses
        self.assertEqual(len(neighbors), 2)
        
        # Test first neighbor without IP
        neighbor1 = neighbors[0]
        self.assertEqual(neighbor1.device_id, 'NO-IP-DEVICE-01')
        self.assertEqual(neighbor1.ip_address, '')  # Should be empty string
        self.assertEqual(neighbor1.platform, 'cisco WS-C2960X-24TS-L')
        self.assertEqual(neighbor1.local_interface, 'FastEthernet0/1')
        self.assertEqual(neighbor1.remote_interface, 'GigabitEthernet1/0/1')
        
        # Test second neighbor without IP
        neighbor2 = neighbors[1]
        self.assertEqual(neighbor2.device_id, 'ANOTHER-NO-IP-DEVICE')
        self.assertEqual(neighbor2.ip_address, '')  # Should be empty string
        self.assertEqual(neighbor2.platform, 'cisco WS-C3560-24TS')

    def test_interface_normalization(self):
        """Test interface name normalization functionality."""
        # Requirements: 3.6
        test_cases = [
            # (input, expected_output)
            ('Gi1/0/1', 'GigabitEthernet1/0/1'),
            ('GigabitEthernet1/0/1', 'GigabitEthernet1/0/1'),  # Already normalized
            ('Fa0/1', 'FastEthernet0/1'),
            ('FastEthernet0/1', 'FastEthernet0/1'),  # Already normalized
            ('Te1/0/1', 'TenGigabitEthernet1/0/1'),
            ('TenGigabitEthernet1/0/1', 'TenGigabitEthernet1/0/1'),  # Already normalized
            ('Eth1/1', 'Ethernet1/1'),
            ('Ethernet1/1', 'Ethernet1/1'),  # Already normalized (NX-OS format)
            ('mgmt0', 'mgmt0'),  # Management interfaces preserved
            ('Se1/0', 'Serial1/0'),
            ('Lo0', 'Loopback0'),
            ('Vl100', 'Vlan100'),
            ('Po1', 'Port-channel1'),
            ('Twe1/0/1', 'TwentyFiveGigE1/0/1'),
            ('Fo1/0/1', 'FortyGigabitEthernet1/0/1'),
            ('Hu1/0/1', 'HundredGigE1/0/1'),
            ('Tu0', 'Tunnel0'),
            ('Null0', 'Null0'),
            ('unknown-interface', 'unknown-interface'),  # Unknown types preserved
            ('', ''),  # Empty string handled
        ]
        
        for input_interface, expected_output in test_cases:
            with self.subTest(interface=input_interface):
                result = self.parser._normalize_interface_name(input_interface)
                self.assertEqual(result, expected_output, 
                               f"Interface '{input_interface}' should normalize to '{expected_output}', got '{result}'")

    def test_ipv4_address_preference(self):
        """Test IPv4 address preference over IPv6."""
        # Requirements: 3.3
        # Test block with both IPv4 and IPv6 addresses
        test_block = """
Device ID: TEST-DEVICE
Entry address(es): 
  IPv6 address: 2001:db8::1  (global unicast)
  IP address: 192.168.1.1
  IPv6 address: fe80::1  (link-local)
  IP address: 10.0.0.1
Platform: Test Platform
Interface: GigabitEthernet1/0/1, Port ID (outgoing port): GigabitEthernet1/0/2
Holdtime : 180 sec
"""
        
        ip_address = self.parser._extract_ip_address(test_block)
        # Should return first IPv4 address found
        self.assertEqual(ip_address, '192.168.1.1')

    def test_ipv4_validation(self):
        """Test IPv4 address validation."""
        # Requirements: 3.3
        valid_ips = [
            '192.168.1.1',
            '10.0.0.1',
            '172.16.1.1',
            '203.0.113.1',
            '0.0.0.0',
            '255.255.255.255'
        ]
        
        invalid_ips = [
            '256.1.1.1',  # Invalid octet
            '192.168.1',  # Missing octet
            '192.168.1.1.1',  # Too many octets
            '192.168.1.a',  # Non-numeric
            '2001:db8::1',  # IPv6
            '',  # Empty
            'not-an-ip'  # Text
        ]
        
        for ip in valid_ips:
            with self.subTest(ip=ip):
                self.assertTrue(self.parser._is_valid_ipv4(ip), f"'{ip}' should be valid IPv4")
        
        for ip in invalid_ips:
            with self.subTest(ip=ip):
                self.assertFalse(self.parser._is_valid_ipv4(ip), f"'{ip}' should be invalid IPv4")

    def test_device_id_extraction(self):
        """Test device ID extraction with various formats."""
        # Requirements: 3.2
        test_cases = [
            ('Device ID: SWITCH-01.example.com', 'SWITCH-01.example.com'),
            ('Device ID: ROUTER-02', 'ROUTER-02'),
            ('Device ID: DEVICE(SERIAL123)', 'DEVICE'),  # Should remove serial in parentheses
            ('Device ID: NEXUS-01.corp.local\n', 'NEXUS-01.corp.local'),  # Handle newlines
            ('Device ID:DEVICE-NO-SPACE', 'DEVICE-NO-SPACE'),  # No space after colon
        ]
        
        for test_input, expected in test_cases:
            with self.subTest(input=test_input):
                result = self.parser._extract_device_id(test_input)
                self.assertEqual(result, expected)

    def test_platform_extraction(self):
        """Test platform extraction with various formats."""
        # Requirements: 3.2
        test_cases = [
            ('Platform: cisco WS-C3850-24T,  Capabilities: Router Switch', 'cisco WS-C3850-24T'),
            ('Platform: Cisco ISR4331/K9,  Capabilities: Router', 'Cisco ISR4331/K9'),
            ('Platform: N9K-C9372PX, Capabilities: Router Switch', 'N9K-C9372PX'),
            ('Platform: cisco C9300-24T\n', 'cisco C9300-24T'),  # Handle newlines
        ]
        
        for test_input, expected in test_cases:
            with self.subTest(input=test_input):
                result = self.parser._extract_platform(test_input)
                self.assertEqual(result, expected)

    def test_interface_extraction(self):
        """Test interface extraction with various formats."""
        # Requirements: 3.2
        test_cases = [
            ('Interface: GigabitEthernet1/0/1,  Port ID (outgoing port): GigabitEthernet1/0/24',
             ('GigabitEthernet1/0/1', 'GigabitEthernet1/0/24')),
            ('Interface: Ethernet1/1, Port ID (outgoing port): Ethernet1/48',
             ('Ethernet1/1', 'Ethernet1/48')),
            ('Interface: mgmt0, Port ID (outgoing port): GigabitEthernet0/1',
             ('mgmt0', 'GigabitEthernet0/1')),
        ]
        
        for test_input, expected in test_cases:
            with self.subTest(input=test_input):
                result = self.parser._extract_interfaces(test_input)
                self.assertEqual(result, expected)

    def test_holdtime_extraction(self):
        """Test holdtime extraction with various formats."""
        # Requirements: 3.2
        test_cases = [
            ('Holdtime : 179 sec', 179),
            ('Hold time: 165', 165),
            ('Holdtime: 120 sec', 120),
            ('Holdtime : 0 sec', 0),
        ]
        
        for test_input, expected in test_cases:
            with self.subTest(input=test_input):
                result = self.parser._extract_holdtime(test_input)
                self.assertEqual(result, expected)

    def test_capabilities_extraction(self):
        """Test capabilities extraction."""
        # Requirements: 3.2
        test_cases = [
            ('Capabilities: Router Switch IGMP', 'Router Switch IGMP'),
            ('Capabilities: Router Source-Route-Bridge', 'Router Source-Route-Bridge'),
            ('Capabilities: Switch IGMP Supports-STP-Dispute', 'Switch IGMP Supports-STP-Dispute'),
        ]
        
        for test_input, expected in test_cases:
            with self.subTest(input=test_input):
                result = self.parser._extract_capabilities(test_input)
                self.assertEqual(result, expected)


if __name__ == '__main__':
    unittest.main()