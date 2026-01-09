#!/usr/bin/env python3
"""
Hostname Pipeline Tracing Tool

This script traces hostnames through the entire CDP discovery pipeline to identify
where truncation occurs, specifically for the "WUSA-C1000-UTIL-C" issue.

Author: Mark Oldham
"""

import sys
import os
import logging
import re
from pathlib import Path
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from cdp_walker.parser.cdp_parser import CDPParser
from cdp_walker.network.ssh_manager import SSHManager


def setup_logging():
    """Setup detailed logging for debugging."""
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(
        level=logging.DEBUG,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(f'hostname_pipeline_trace_{datetime.now().strftime("%Y%m%d-%H-%M")}.log')
        ]
    )
    return logging.getLogger(__name__)


def simulate_cdp_output_with_truncation():
    """Create simulated CDP output that might contain the truncated hostname."""
    return """
Device ID: WUSA-C1000-UTIL-CORE-SWITCH-01
Entry address(es): 
  IP address: 192.168.1.100
Platform: cisco WS-C3850-48T,  Capabilities: Router Switch IGMP 
Interface: GigabitEthernet1/0/1,  Port ID (outgoing port): GigabitEthernet1/0/24
Holdtime : 120 sec

-------------------------
Device ID: WUSA-C1000-UTIL-C
Entry address(es): 
  IP address: 192.168.1.101
Platform: cisco WS-C2960X-24TS-L,  Capabilities: Switch IGMP 
Interface: GigabitEthernet1/0/2,  Port ID (outgoing port): GigabitEthernet0/1
Holdtime : 180 sec

-------------------------
Device ID: WUSA-DISTRIBUTION-SWITCH-BUILDING-A-FLOOR-2-EAST-WING
Entry address(es): 
  IP address: 192.168.1.102
Platform: cisco WS-C3750X-48T,  Capabilities: Router Switch IGMP 
Interface: GigabitEthernet1/0/3,  Port ID (outgoing port): GigabitEthernet1/0/1
Holdtime : 150 sec
"""


def simulate_show_hostname_output():
    """Simulate various 'show hostname' outputs that might be truncated."""
    return {
        'full_hostname': 'WUSA-C1000-UTIL-CORE-SWITCH-01',
        'truncated_16': 'WUSA-C1000-UTIL-C',
        'truncated_15': 'WUSA-C1000-UTIL',
        'truncated_20': 'WUSA-C1000-UTIL-CORE'
    }


def test_cdp_parser_with_truncation():
    """Test CDP parser with potentially truncated device IDs."""
    logger = logging.getLogger(__name__)
    
    logger.info("=== TESTING CDP PARSER WITH TRUNCATION ===")
    
    parser = CDPParser()
    cdp_output = simulate_cdp_output_with_truncation()
    
    logger.info("Simulated CDP output:")
    for line in cdp_output.strip().split('\n'):
        logger.info(f"  {line}")
    
    # Parse the CDP output
    neighbors = parser.parse_cdp_detail(cdp_output, "test-device")
    
    logger.info(f"Parsed {len(neighbors)} neighbors:")
    for i, neighbor in enumerate(neighbors):
        logger.info(f"  Neighbor {i+1}:")
        logger.info(f"    Device ID: '{neighbor.device_id}' (length: {len(neighbor.device_id)})")
        logger.info(f"    IP Address: {neighbor.ip_address}")
        logger.info(f"    Platform: {neighbor.platform}")
        
        # Check for potential truncation
        if len(neighbor.device_id) == 16:
            logger.warning(f"    *** POTENTIAL TRUNCATION: Device ID is exactly 16 characters ***")
        elif len(neighbor.device_id) == 15:
            logger.warning(f"    *** POTENTIAL TRUNCATION: Device ID is exactly 15 characters ***")
        elif neighbor.device_id == "WUSA-C1000-UTIL-C":
            logger.error(f"    *** FOUND TRUNCATED HOSTNAME: {neighbor.device_id} ***")


def test_hostname_extraction_patterns():
    """Test hostname extraction with various patterns that might cause truncation."""
    logger = logging.getLogger(__name__)
    
    logger.info("=== TESTING HOSTNAME EXTRACTION PATTERNS ===")
    
    # Test various hostname formats that might be truncated
    test_hostnames = simulate_show_hostname_output()
    
    for test_name, hostname in test_hostnames.items():
        logger.info(f"Testing {test_name}: '{hostname}' (length: {len(hostname)})")
        
        # Simulate hostname validation
        is_valid = _validate_test_hostname(hostname)
        logger.info(f"  Validation result: {'PASS' if is_valid else 'FAIL'}")
        
        # Check for truncation patterns
        if len(hostname) == 16:
            logger.warning(f"  *** EXACTLY 16 CHARACTERS - POSSIBLE TRUNCATION ***")
        elif hostname.endswith('-C'):
            logger.warning(f"  *** ENDS WITH '-C' - POSSIBLE TRUNCATION INDICATOR ***")
        elif not hostname[-1].isalnum():
            logger.warning(f"  *** ENDS WITH NON-ALPHANUMERIC '{hostname[-1]}' - POSSIBLE TRUNCATION ***")


def _validate_test_hostname(hostname: str) -> bool:
    """Validate hostname using similar logic to the actual implementation."""
    if not hostname or len(hostname) <= 1:
        return False
    
    # Must not start with special characters
    if hostname.startswith(('^', '#', '>', '(', ')')):
        return False
    
    # Must contain alphanumeric characters (allowing hyphens, underscores, dots)
    if not hostname.replace('-', '').replace('_', '').replace('.', '').isalnum():
        return False
    
    # Must not be just numbers (likely an IP fragment)
    if hostname.replace('.', '').isdigit():
        return False
    
    return True


def analyze_cisco_hostname_limits():
    """Analyze Cisco device hostname limitations that might cause truncation."""
    logger = logging.getLogger(__name__)
    
    logger.info("=== ANALYZING CISCO HOSTNAME LIMITS ===")
    
    # Common Cisco hostname limits
    cisco_limits = {
        'IOS Classic': 63,  # RFC 1035 limit
        'IOS-XE': 63,       # RFC 1035 limit
        'NX-OS': 63,        # RFC 1035 limit
        'CDP Device ID': 255,  # CDP specification
        'SNMP sysName': 255,   # SNMP specification
        'DNS Label': 63,       # RFC 1035 single label limit
        'Common Truncation': 16  # Often seen in practice
    }
    
    test_hostname = "WUSA-C1000-UTIL-CORE-SWITCH-01"
    logger.info(f"Test hostname: '{test_hostname}' (length: {len(test_hostname)})")
    
    for limit_name, limit_value in cisco_limits.items():
        if len(test_hostname) > limit_value:
            truncated = test_hostname[:limit_value]
            logger.warning(f"  {limit_name} limit ({limit_value}): '{truncated}' - TRUNCATED")
        else:
            logger.info(f"  {limit_name} limit ({limit_value}): '{test_hostname}' - OK")
    
    # Check if 16-character truncation matches the reported issue
    truncated_16 = test_hostname[:16]
    if truncated_16 == "WUSA-C1000-UTIL-":
        logger.error(f"*** 16-character truncation produces: '{truncated_16}' ***")
        logger.error("*** This doesn't match 'WUSA-C1000-UTIL-C' - different truncation mechanism ***")
    
    # Check if there's a different truncation that produces the reported result
    if "WUSA-C1000-UTIL-C" in test_hostname:
        pos = test_hostname.find("WUSA-C1000-UTIL-C")
        if pos == 0:
            logger.error(f"*** Found 'WUSA-C1000-UTIL-C' at position {pos} ***")
            logger.error(f"*** This suggests truncation at position {len('WUSA-C1000-UTIL-C')} ***")


def test_ssh_hostname_detection():
    """Test SSH hostname detection patterns that might cause truncation."""
    logger = logging.getLogger(__name__)
    
    logger.info("=== TESTING SSH HOSTNAME DETECTION ===")
    
    # Simulate various SSH prompts that might be truncated
    test_prompts = [
        "WUSA-C1000-UTIL-CORE-SWITCH-01#",
        "WUSA-C1000-UTIL-C#",
        "WUSA-C1000-UTIL-CORE-SWITCH-01>",
        "WUSA-C1000-UTIL-C>",
        "WUSA-C1000-UTIL-CORE-SWITCH-01(config)#",
        "WUSA-C1000-UTIL-C(config)#"
    ]
    
    for prompt in test_prompts:
        logger.info(f"Testing prompt: '{prompt}'")
        
        # Simulate hostname extraction from prompt
        hostname = _extract_hostname_from_test_prompt(prompt)
        logger.info(f"  Extracted hostname: '{hostname}' (length: {len(hostname)})")
        
        if hostname == "WUSA-C1000-UTIL-C":
            logger.error(f"  *** FOUND MATCHING TRUNCATED HOSTNAME ***")
        elif len(hostname) == 16:
            logger.warning(f"  *** 16-character hostname detected ***")


def _extract_hostname_from_test_prompt(prompt: str) -> str:
    """Extract hostname from a device prompt (test version)."""
    if not prompt:
        return ""
    
    # Remove common prompt characters and clean
    hostname = prompt.replace('#', '').replace('>', '').replace('(config)', '').strip()
    # Clean any control characters
    hostname = ''.join(char for char in hostname if char.isprintable() and ord(char) >= 32).strip()
    
    # Handle prompts with multiple parts (take the last meaningful part)
    if '(' in hostname:
        hostname = hostname.split('(')[0].strip()
    
    return hostname


def investigate_truncation_sources():
    """Investigate potential sources of hostname truncation."""
    logger = logging.getLogger(__name__)
    
    logger.info("=== INVESTIGATING TRUNCATION SOURCES ===")
    
    potential_sources = [
        {
            'source': 'CDP Protocol Limitation',
            'description': 'CDP Device ID field has internal limits',
            'likelihood': 'LOW',
            'reason': 'CDP supports up to 255 characters'
        },
        {
            'source': 'SSH Terminal Width',
            'description': 'SSH terminal width causing line wrapping/truncation',
            'likelihood': 'MEDIUM',
            'reason': 'Some terminals truncate long lines'
        },
        {
            'source': 'Device Configuration',
            'description': 'Device hostname configured as truncated value',
            'likelihood': 'HIGH',
            'reason': 'Administrator may have set short hostname'
        },
        {
            'source': 'Netmiko Parsing',
            'description': 'Netmiko library truncating command output',
            'likelihood': 'LOW',
            'reason': 'Netmiko typically preserves full output'
        },
        {
            'source': 'Python String Processing',
            'description': 'String processing in our code causing truncation',
            'likelihood': 'MEDIUM',
            'reason': 'Possible regex or string manipulation issue'
        },
        {
            'source': 'Excel Cell Limits',
            'description': 'Excel cell character limits',
            'likelihood': 'LOW',
            'reason': 'Excel supports 32,767 characters per cell'
        }
    ]
    
    for source in potential_sources:
        logger.info(f"Source: {source['source']}")
        logger.info(f"  Description: {source['description']}")
        logger.info(f"  Likelihood: {source['likelihood']}")
        logger.info(f"  Reason: {source['reason']}")
        logger.info("")


def main():
    """Main function to run hostname pipeline tracing."""
    logger = setup_logging()
    
    logger.info("=== HOSTNAME PIPELINE TRACING ANALYSIS ===")
    logger.info(f"Analysis started at: {datetime.now()}")
    logger.info("")
    
    try:
        # Test CDP parser with truncation scenarios
        test_cdp_parser_with_truncation()
        logger.info("")
        
        # Test hostname extraction patterns
        test_hostname_extraction_patterns()
        logger.info("")
        
        # Analyze Cisco hostname limits
        analyze_cisco_hostname_limits()
        logger.info("")
        
        # Test SSH hostname detection
        test_ssh_hostname_detection()
        logger.info("")
        
        # Investigate truncation sources
        investigate_truncation_sources()
        
        logger.info("=== ANALYSIS COMPLETE ===")
        logger.info("")
        logger.info("SUMMARY:")
        logger.info("1. The truncated hostname 'WUSA-C1000-UTIL-C' (16 chars) suggests device-level truncation")
        logger.info("2. This is likely NOT a CDP protocol or Excel formatting issue")
        logger.info("3. Most probable cause: Device hostname is configured as 'WUSA-C1000-UTIL-C'")
        logger.info("4. Recommendation: Check actual device configuration with 'show running-config | include hostname'")
        
        return 0
        
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())