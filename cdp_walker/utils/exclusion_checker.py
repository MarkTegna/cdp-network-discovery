"""Device exclusion checking utilities.

This module provides functions to check if devices should be excluded from
network discovery based on hostname patterns and IP address ranges.

Author: Mark Oldham
"""

import ipaddress
import fnmatch
import logging
from typing import List, Optional


logger = logging.getLogger(__name__)


class ExclusionChecker:
    """Utility class for checking device exclusions based on patterns and IP ranges."""
    
    def __init__(self, hostname_patterns: str = "", ip_ranges: str = ""):
        """Initialize the exclusion checker.
        
        Args:
            hostname_patterns: Comma-separated list of hostname patterns (supports wildcards)
            ip_ranges: Comma-separated list of IP ranges in CIDR notation
        """
        self.hostname_patterns = self._parse_hostname_patterns(hostname_patterns)
        self.ip_ranges = self._parse_ip_ranges(ip_ranges)
        
        if self.hostname_patterns:
            logger.info(f"Loaded hostname exclusion patterns: {self.hostname_patterns}")
        if self.ip_ranges:
            logger.info(f"Loaded IP range exclusions: {[str(r) for r in self.ip_ranges]}")
    
    def is_device_excluded(self, hostname: str, ip_address: str) -> tuple[bool, str]:
        """Check if a device should be excluded from discovery.
        
        Args:
            hostname: Device hostname or device ID
            ip_address: Device IP address
            
        Returns:
            Tuple of (is_excluded, reason) where reason explains why device was excluded
        """
        # Check hostname patterns
        if self._is_hostname_excluded(hostname):
            return True, f"hostname matches exclusion pattern"
        
        # Check IP ranges
        if self._is_ip_excluded(ip_address):
            return True, f"IP address in excluded range"
        
        return False, ""
    
    def _parse_hostname_patterns(self, patterns_str: str) -> List[str]:
        """Parse comma-separated hostname patterns.
        
        Args:
            patterns_str: Comma-separated string of patterns
            
        Returns:
            List of cleaned patterns
        """
        if not patterns_str or not patterns_str.strip():
            return []
        
        patterns = []
        for pattern in patterns_str.split(','):
            pattern = pattern.strip()
            if pattern:
                patterns.append(pattern)
        
        return patterns
    
    def _parse_ip_ranges(self, ranges_str: str) -> List[ipaddress.IPv4Network]:
        """Parse comma-separated IP ranges in CIDR notation.
        
        Args:
            ranges_str: Comma-separated string of CIDR ranges
            
        Returns:
            List of IPv4Network objects
        """
        if not ranges_str or not ranges_str.strip():
            return []
        
        ranges = []
        for range_str in ranges_str.split(','):
            range_str = range_str.strip()
            if range_str:
                try:
                    # Parse as CIDR notation
                    network = ipaddress.IPv4Network(range_str, strict=False)
                    ranges.append(network)
                except (ipaddress.AddressValueError, ValueError) as e:
                    logger.warning(f"Invalid IP range '{range_str}': {e}")
                    continue
        
        return ranges
    
    def _is_hostname_excluded(self, hostname: str) -> bool:
        """Check if hostname matches any exclusion pattern.
        
        Args:
            hostname: Hostname to check
            
        Returns:
            True if hostname should be excluded
        """
        if not hostname or not self.hostname_patterns:
            return False
        
        # Extract just the hostname part (remove domain if present)
        hostname_only = hostname.split('.')[0].upper()
        
        for pattern in self.hostname_patterns:
            pattern_upper = pattern.upper()
            if fnmatch.fnmatch(hostname_only, pattern_upper):
                logger.debug(f"Hostname '{hostname}' matches exclusion pattern '{pattern}'")
                return True
        
        return False
    
    def _is_ip_excluded(self, ip_address: str) -> bool:
        """Check if IP address falls within any excluded range.
        
        Args:
            ip_address: IP address to check
            
        Returns:
            True if IP address should be excluded
        """
        if not ip_address or not self.ip_ranges:
            return False
        
        try:
            ip = ipaddress.IPv4Address(ip_address)
            for network in self.ip_ranges:
                if ip in network:
                    logger.debug(f"IP address '{ip_address}' falls within excluded range '{network}'")
                    return True
        except (ipaddress.AddressValueError, ValueError):
            logger.debug(f"Invalid IP address format: '{ip_address}'")
            return False
        
        return False