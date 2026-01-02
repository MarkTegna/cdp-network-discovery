"""
CDP Parser Module

This module provides functionality to parse Cisco Discovery Protocol (CDP) output
from various Cisco platforms including IOS, IOS-XE, and NX-OS.

Author: Mark Oldham
"""

import re
import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..version import get_version_info


@dataclass
class CDPNeighbor:
    """Data class representing a CDP neighbor entry."""
    device_id: str
    ip_address: str
    platform: str
    local_interface: str
    remote_interface: str
    capabilities: str
    holdtime: int


class CDPParser:
    """
    Parser for Cisco Discovery Protocol (CDP) output.
    
    Handles parsing of 'show cdp neighbors detail' output from IOS, IOS-XE, and NX-OS
    platforms, extracting structured neighbor information.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Regex patterns for extracting CDP information
        self._device_id_patterns = [
            r'Device ID:\s*(.+?)(?:\n|$)',
            r'Device ID:\s*(.+?)(?:\s|$)',
        ]
        
        self._ip_patterns = [
            r'IP address:\s*(\d+\.\d+\.\d+\.\d+)',
            r'IPv4 Address:\s*(\d+\.\d+\.\d+\.\d+)',
            r'Entry address\(es\):\s*\n\s*IP address:\s*(\d+\.\d+\.\d+\.\d+)',
        ]
        
        self._platform_patterns = [
            r'Platform:\s*(.+?)(?:,|\n|$)',
            r'Platform:\s*(.+?)(?:\s+Capabilities:|$)',
        ]
        
        self._interface_patterns = [
            r'Interface:\s*(.+?),\s*Port ID \(outgoing port\):\s*(.+?)(?:\n|$)',
            r'Interface:\s*(.+?),.*?Port ID.*?:\s*(.+?)(?:\n|$)',
        ]
        
        self._capabilities_patterns = [
            r'Capabilities:\s*(.+?)(?:\n|$)',
        ]
        
        self._holdtime_patterns = [
            r'Holdtime\s*:\s*(\d+)\s*sec',
            r'Hold time:\s*(\d+)',
        ]

    def parse_cdp_detail(self, output: str, local_device: str) -> List[CDPNeighbor]:
        """
        Parse CDP neighbors detail output and extract neighbor information.
        
        Args:
            output: Raw CDP neighbors detail command output
            local_device: Name of the local device
            
        Returns:
            List of CDPNeighbor objects containing parsed neighbor information
        """
        neighbors = []
        
        if not output or not output.strip():
            self.logger.warning(f"Empty CDP output received for device {local_device}")
            return neighbors
        
        # Split output into individual neighbor blocks
        # Look for device separator patterns
        neighbor_blocks = self._split_neighbor_blocks(output)
        
        for block in neighbor_blocks:
            if not block.strip():
                continue
                
            try:
                neighbor = self._parse_neighbor_block(block)
                if neighbor:
                    neighbors.append(neighbor)
            except Exception as e:
                self.logger.warning(f"Failed to parse CDP neighbor block for {local_device}: {e}")
                continue
        
        self.logger.info(f"Parsed {len(neighbors)} CDP neighbors for device {local_device}")
        return neighbors

    def _split_neighbor_blocks(self, output: str) -> List[str]:
        """
        Split CDP output into individual neighbor blocks.
        
        Args:
            output: Raw CDP output
            
        Returns:
            List of individual neighbor blocks
        """
        # Common separators between neighbor entries
        separators = [
            r'-------------------------',
            r'Device ID:',
        ]
        
        # First try splitting by dashes (common separator)
        if '-------------------------' in output:
            blocks = re.split(r'-{20,}', output)
            # Filter out empty blocks and header information
            blocks = [block.strip() for block in blocks if block.strip() and 'Device ID:' in block]
            if blocks:
                return blocks
        
        # Fallback: split by Device ID occurrences
        device_id_pattern = r'(?=Device ID:)'
        blocks = re.split(device_id_pattern, output)
        blocks = [block.strip() for block in blocks if block.strip() and 'Device ID:' in block]
        
        return blocks

    def _parse_neighbor_block(self, block: str) -> Optional[CDPNeighbor]:
        """
        Parse a single CDP neighbor block.
        
        Args:
            block: Single neighbor block text
            
        Returns:
            CDPNeighbor object or None if parsing fails
        """
        device_id = self._extract_device_id(block)
        if not device_id:
            self.logger.warning("Could not extract device ID from CDP block")
            return None
        
        ip_address = self._extract_ip_address(block)
        platform = self._extract_platform(block)
        local_interface, remote_interface = self._extract_interfaces(block)
        capabilities = self._extract_capabilities(block)
        holdtime = self._extract_holdtime(block)
        
        # Normalize interface names
        if local_interface:
            local_interface = self._normalize_interface_name(local_interface)
        if remote_interface:
            remote_interface = self._normalize_interface_name(remote_interface)
        
        return CDPNeighbor(
            device_id=device_id,
            ip_address=ip_address or "",
            platform=platform or "",
            local_interface=local_interface or "",
            remote_interface=remote_interface or "",
            capabilities=capabilities or "",
            holdtime=holdtime or 0
        )

    def _extract_device_id(self, block: str) -> Optional[str]:
        """Extract device ID from CDP block."""
        for pattern in self._device_id_patterns:
            match = re.search(pattern, block, re.IGNORECASE | re.MULTILINE)
            if match:
                device_id = match.group(1).strip()
                # Clean up common suffixes and formatting
                device_id = re.sub(r'\(.*?\)', '', device_id).strip()
                return device_id
        return None

    def _extract_ip_address(self, block: str) -> Optional[str]:
        """
        Extract IP address from CDP block, preferring IPv4.
        
        Args:
            block: CDP neighbor block text
            
        Returns:
            IPv4 address string or None if not found
        """
        for pattern in self._ip_patterns:
            matches = re.findall(pattern, block, re.IGNORECASE | re.MULTILINE)
            if matches:
                # Return first IPv4 address found (requirement 3.3)
                for ip in matches:
                    if self._is_valid_ipv4(ip):
                        return ip
        return None

    def _extract_platform(self, block: str) -> Optional[str]:
        """Extract platform information from CDP block."""
        for pattern in self._platform_patterns:
            match = re.search(pattern, block, re.IGNORECASE | re.MULTILINE)
            if match:
                platform = match.group(1).strip()
                # Clean up common formatting
                platform = re.sub(r'\s+', ' ', platform)
                return platform
        return None

    def _extract_interfaces(self, block: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Extract local and remote interface names from CDP block.
        
        Returns:
            Tuple of (local_interface, remote_interface)
        """
        for pattern in self._interface_patterns:
            match = re.search(pattern, block, re.IGNORECASE | re.MULTILINE)
            if match:
                local_int = match.group(1).strip()
                remote_int = match.group(2).strip()
                return local_int, remote_int
        return None, None

    def _extract_capabilities(self, block: str) -> Optional[str]:
        """Extract capabilities from CDP block."""
        for pattern in self._capabilities_patterns:
            match = re.search(pattern, block, re.IGNORECASE | re.MULTILINE)
            if match:
                capabilities = match.group(1).strip()
                return capabilities
        return None

    def _extract_holdtime(self, block: str) -> Optional[int]:
        """Extract holdtime from CDP block."""
        for pattern in self._holdtime_patterns:
            match = re.search(pattern, block, re.IGNORECASE | re.MULTILINE)
            if match:
                try:
                    return int(match.group(1))
                except ValueError:
                    continue
        return None

    def _normalize_interface_name(self, interface: str) -> str:
        """
        Normalize interface names for consistency across device types.
        
        Handles variations like:
        - Gi1/0/1 -> GigabitEthernet1/0/1
        - Fa0/1 -> FastEthernet0/1
        - Te1/0/1 -> TenGigabitEthernet1/0/1
        - Eth1/1 -> Ethernet1/1
        - mgmt0 -> mgmt0 (preserve management interfaces)
        
        Args:
            interface: Original interface name
            
        Returns:
            Normalized interface name
        """
        if not interface:
            return interface
        
        interface = interface.strip()
        
        # Mapping of short forms to full forms
        interface_mappings = {
            r'^Gi(\d+(?:/\d+)*)': r'GigabitEthernet\1',
            r'^Fa(\d+(?:/\d+)*)': r'FastEthernet\1',
            r'^Te(\d+(?:/\d+)*)': r'TenGigabitEthernet\1',
            r'^Eth(\d+(?:/\d+)*)': r'Ethernet\1',
            r'^Se(\d+(?:/\d+)*)': r'Serial\1',
            r'^Lo(\d+)': r'Loopback\1',
            r'^Vl(\d+)': r'Vlan\1',
            r'^Po(\d+)': r'Port-channel\1',
            r'^Twe(\d+(?:/\d+)*)': r'TwentyFiveGigE\1',
            r'^Fo(\d+(?:/\d+)*)': r'FortyGigabitEthernet\1',
            r'^Hu(\d+(?:/\d+)*)': r'HundredGigE\1',
            r'^Tu(\d+)': r'Tunnel\1',
            r'^Null(\d+)': r'Null\1',
            # Handle NX-OS specific interfaces
            r'^mgmt(\d+)': r'mgmt\1',  # Keep management interfaces as-is
            r'^Ethernet(\d+/\d+)': r'Ethernet\1',  # NX-OS Ethernet format
        }
        
        # Apply mappings
        for pattern, replacement in interface_mappings.items():
            if re.match(pattern, interface, re.IGNORECASE):
                normalized = re.sub(pattern, replacement, interface, flags=re.IGNORECASE)
                return normalized
        
        # Return original if no mapping found (preserves unknown interface types)
        return interface

    def _is_valid_ipv4(self, ip: str) -> bool:
        """
        Validate if string is a valid IPv4 address.
        
        Args:
            ip: IP address string to validate
            
        Returns:
            True if valid IPv4, False otherwise
        """
        try:
            parts = ip.split('.')
            if len(parts) != 4:
                return False
            for part in parts:
                num = int(part)
                if num < 0 or num > 255:
                    return False
            return True
        except (ValueError, AttributeError):
            return False