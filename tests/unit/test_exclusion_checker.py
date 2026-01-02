#!/usr/bin/env python3
"""
Unit tests for Exclusion Checker Module

Tests device exclusion functionality including hostname pattern matching
and IP range checking for network discovery filtering.

Author: Mark Oldham
"""

import unittest
import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from cdp_walker.utils.exclusion_checker import ExclusionChecker


class TestExclusionChecker(unittest.TestCase):
    """Test cases for ExclusionChecker functionality."""

    def test_empty_exclusions(self):
        """Test exclusion checker with no exclusions configured."""
        checker = ExclusionChecker("", "")
        
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "192.168.1.1")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")

    def test_hostname_pattern_matching(self):
        """Test hostname pattern matching with wildcards."""
        checker = ExclusionChecker("LUMT*, LUMV*, TEST-*", "")
        
        # Test matching patterns
        is_excluded, reason = checker.is_device_excluded("LUMT-01.domain.com", "192.168.1.1")
        self.assertTrue(is_excluded)
        self.assertIn("hostname matches exclusion pattern", reason)
        
        is_excluded, reason = checker.is_device_excluded("LUMV-SWITCH", "192.168.1.2")
        self.assertTrue(is_excluded)
        self.assertIn("hostname matches exclusion pattern", reason)
        
        is_excluded, reason = checker.is_device_excluded("TEST-DEVICE", "192.168.1.3")
        self.assertTrue(is_excluded)
        self.assertIn("hostname matches exclusion pattern", reason)
        
        # Test non-matching patterns
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "192.168.1.4")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")
        
        is_excluded, reason = checker.is_device_excluded("CORE-SW", "192.168.1.5")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")

    def test_hostname_case_insensitive(self):
        """Test hostname pattern matching is case insensitive."""
        checker = ExclusionChecker("lumt*", "")
        
        # Test various cases
        is_excluded, reason = checker.is_device_excluded("LUMT-01", "192.168.1.1")
        self.assertTrue(is_excluded)
        
        is_excluded, reason = checker.is_device_excluded("lumt-01", "192.168.1.1")
        self.assertTrue(is_excluded)
        
        is_excluded, reason = checker.is_device_excluded("Lumt-01", "192.168.1.1")
        self.assertTrue(is_excluded)

    def test_hostname_domain_stripping(self):
        """Test that domain parts are stripped from hostnames."""
        checker = ExclusionChecker("LUMT*", "")
        
        # Test with domain
        is_excluded, reason = checker.is_device_excluded("LUMT-01.company.com", "192.168.1.1")
        self.assertTrue(is_excluded)
        
        # Test without domain
        is_excluded, reason = checker.is_device_excluded("LUMT-01", "192.168.1.1")
        self.assertTrue(is_excluded)

    def test_ip_range_exclusions(self):
        """Test IP range exclusions with CIDR notation."""
        checker = ExclusionChecker("", "10.70.0.0/16, 192.168.100.0/24")
        
        # Test IPs in excluded ranges
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "10.70.1.1")
        self.assertTrue(is_excluded)
        self.assertIn("IP address in excluded range", reason)
        
        is_excluded, reason = checker.is_device_excluded("SWITCH-02", "10.70.255.255")
        self.assertTrue(is_excluded)
        self.assertIn("IP address in excluded range", reason)
        
        is_excluded, reason = checker.is_device_excluded("SWITCH-03", "192.168.100.50")
        self.assertTrue(is_excluded)
        self.assertIn("IP address in excluded range", reason)
        
        # Test IPs not in excluded ranges
        is_excluded, reason = checker.is_device_excluded("SWITCH-04", "10.69.1.1")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")
        
        is_excluded, reason = checker.is_device_excluded("SWITCH-05", "192.168.1.1")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")

    def test_combined_exclusions(self):
        """Test both hostname and IP range exclusions together."""
        checker = ExclusionChecker("LUMT*, LUMV*", "10.70.0.0/16")
        
        # Test hostname exclusion
        is_excluded, reason = checker.is_device_excluded("LUMT-01", "192.168.1.1")
        self.assertTrue(is_excluded)
        self.assertIn("hostname matches exclusion pattern", reason)
        
        # Test IP range exclusion
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "10.70.1.1")
        self.assertTrue(is_excluded)
        self.assertIn("IP address in excluded range", reason)
        
        # Test device that matches both (hostname takes precedence in reason)
        is_excluded, reason = checker.is_device_excluded("LUMT-01", "10.70.1.1")
        self.assertTrue(is_excluded)
        self.assertIn("hostname matches exclusion pattern", reason)
        
        # Test device that matches neither
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "192.168.1.1")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")

    def test_invalid_ip_addresses(self):
        """Test handling of invalid IP addresses."""
        checker = ExclusionChecker("", "10.70.0.0/16")
        
        # Test invalid IP addresses
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "invalid-ip")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")
        
        is_excluded, reason = checker.is_device_excluded("SWITCH-02", "")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")
        
        is_excluded, reason = checker.is_device_excluded("SWITCH-03", "999.999.999.999")
        self.assertFalse(is_excluded)
        self.assertEqual(reason, "")

    def test_invalid_ip_ranges(self):
        """Test handling of invalid IP range configurations."""
        # Invalid CIDR notation should be ignored with warning
        checker = ExclusionChecker("", "invalid-range, 10.70.0.0/16, another-invalid")
        
        # Valid range should still work
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "10.70.1.1")
        self.assertTrue(is_excluded)
        
        # Invalid ranges should not cause exclusions
        is_excluded, reason = checker.is_device_excluded("SWITCH-02", "192.168.1.1")
        self.assertFalse(is_excluded)

    def test_whitespace_handling(self):
        """Test proper handling of whitespace in configuration."""
        checker = ExclusionChecker(" LUMT* , LUMV* ", " 10.70.0.0/16 , 192.168.100.0/24 ")
        
        # Test hostname patterns with whitespace
        is_excluded, reason = checker.is_device_excluded("LUMT-01", "192.168.1.1")
        self.assertTrue(is_excluded)
        
        # Test IP ranges with whitespace
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "10.70.1.1")
        self.assertTrue(is_excluded)

    def test_empty_hostname_and_ip(self):
        """Test handling of empty hostname and IP address."""
        checker = ExclusionChecker("LUMT*", "10.70.0.0/16")
        
        # Test empty hostname
        is_excluded, reason = checker.is_device_excluded("", "192.168.1.1")
        self.assertFalse(is_excluded)
        
        # Test empty IP
        is_excluded, reason = checker.is_device_excluded("LUMT-01", "")
        self.assertTrue(is_excluded)  # Should still match hostname pattern
        
        # Test both empty
        is_excluded, reason = checker.is_device_excluded("", "")
        self.assertFalse(is_excluded)

    def test_single_ip_as_range(self):
        """Test single IP addresses specified as /32 ranges."""
        checker = ExclusionChecker("", "192.168.1.100/32")
        
        # Test exact IP match
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "192.168.1.100")
        self.assertTrue(is_excluded)
        
        # Test non-matching IP
        is_excluded, reason = checker.is_device_excluded("SWITCH-02", "192.168.1.101")
        self.assertFalse(is_excluded)

    def test_large_ip_ranges(self):
        """Test large IP ranges like /8 networks."""
        checker = ExclusionChecker("", "10.0.0.0/8")
        
        # Test IPs in large range
        is_excluded, reason = checker.is_device_excluded("SWITCH-01", "10.1.1.1")
        self.assertTrue(is_excluded)
        
        is_excluded, reason = checker.is_device_excluded("SWITCH-02", "10.255.255.255")
        self.assertTrue(is_excluded)
        
        # Test IP outside range
        is_excluded, reason = checker.is_device_excluded("SWITCH-03", "11.1.1.1")
        self.assertFalse(is_excluded)


if __name__ == '__main__':
    unittest.main()