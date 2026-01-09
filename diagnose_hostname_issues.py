#!/usr/bin/env python3
"""
Comprehensive Hostname Issue Diagnostic Script

This script provides comprehensive diagnostics for hostname truncation issues
in the CDP Network Discovery Tool, including live device testing.

Author: Mark Oldham
"""

import sys
import os
import logging
from pathlib import Path
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from cdp_walker.utils.hostname_validator import create_hostname_validator
from cdp_walker.network.ssh_manager import SSHManager
from cdp_walker.parser.cdp_parser import CDPParser


def setup_logging():
    """Setup detailed logging for debugging."""
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(f'hostname_diagnostic_{datetime.now().strftime("%Y%m%d-%H-%M")}.log')
        ]
    )
    return logging.getLogger(__name__)


def test_live_device_hostname(device_ip: str, auth_params: dict):
    """Test hostname extraction from a live device."""
    logger = logging.getLogger(__name__)
    
    logger.info(f"=== TESTING LIVE DEVICE: {device_ip} ===")
    
    ssh_manager = SSHManager()
    validator = create_hostname_validator()
    
    try:
        # Connect to device
        connection, connection_type = ssh_manager.connect_device(
            host=device_ip,
            platform='auto',
            auth_params=auth_params
        )
        
        if not connection:
            logger.error(f"Failed to connect to {device_ip}")
            return None
        
        logger.info(f"Connected to {device_ip} via {connection_type}")
        
        # Test multiple hostname extraction methods
        hostname_sources = {}
        
        # Method 1: show hostname
        try:
            hostname_output = ssh_manager.execute_command(connection, "show hostname", timeout=15)
            if hostname_output:
                hostname = hostname_output.strip().split('\n')[0].strip()
                hostname_sources['show_hostname'] = hostname
                logger.info(f"show hostname: '{hostname}' (length: {len(hostname)})")
        except Exception as e:
            logger.warning(f"show hostname failed: {e}")
        
        # Method 2: SSH prompt
        try:
            prompt = getattr(connection, 'base_prompt', '')
            if prompt:
                hostname = prompt.replace('#', '').replace('>', '').strip()
                hostname_sources['ssh_prompt'] = hostname
                logger.info(f"SSH prompt: '{hostname}' (length: {len(hostname)})")
        except Exception as e:
            logger.warning(f"SSH prompt extraction failed: {e}")
        
        # Method 3: show running-config | include hostname
        try:
            config_output = ssh_manager.execute_command(connection, "show running-config | include hostname", timeout=20)
            if config_output and 'hostname' in config_output.lower():
                import re
                match = re.search(r'hostname\s+(\S+)', config_output, re.IGNORECASE)
                if match:
                    hostname = match.group(1).strip()
                    hostname_sources['running_config'] = hostname
                    logger.info(f"Running config: '{hostname}' (length: {len(hostname)})")
        except Exception as e:
            logger.warning(f"Running config hostname failed: {e}")
        
        # Method 4: CDP neighbors (to see how this device appears to others)
        try:
            cdp_output = ssh_manager.execute_command(connection, "show cdp neighbors detail", timeout=60)
            if cdp_output:
                parser = CDPParser()
                neighbors = parser.parse_cdp_detail(cdp_output, device_ip)
                logger.info(f"Found {len(neighbors)} CDP neighbors")
                
                # Look for any neighbors that might be reporting this device
                for neighbor in neighbors:
                    logger.info(f"Neighbor: '{neighbor.device_id}' (length: {len(neighbor.device_id)})")
        except Exception as e:
            logger.warning(f"CDP neighbors failed: {e}")
        
        # Validate all extracted hostnames
        logger.info("=== HOSTNAME VALIDATION RESULTS ===")
        for source, hostname in hostname_sources.items():
            validation = validator.validate_hostname(hostname, source)
            logger.info(f"{source}: Valid={validation.is_valid}, Truncation={validation.potential_truncation}")
            
            if validation.truncation_indicators:
                for indicator in validation.truncation_indicators:
                    logger.warning(f"  {source} - {indicator}")
        
        # Compare hostnames for consistency
        if len(hostname_sources) > 1:
            logger.info("=== HOSTNAME CONSISTENCY CHECK ===")
            sources = list(hostname_sources.keys())
            for i in range(len(sources)):
                for j in range(i + 1, len(sources)):
                    source1, source2 = sources[i], sources[j]
                    hostname1, hostname2 = hostname_sources[source1], hostname_sources[source2]
                    
                    comparison = validator.compare_hostnames(hostname1, hostname2, source1, source2)
                    logger.info(f"{source1} vs {source2}: Identical={comparison['are_identical']}, "
                              f"Truncation={comparison['potential_truncation']}")
                    
                    if comparison['potential_truncation']:
                        for analysis in comparison['truncation_analysis']:
                            logger.warning(f"  {analysis}")
        
        ssh_manager.disconnect(connection)
        return hostname_sources
        
    except Exception as e:
        logger.error(f"Live device test failed for {device_ip}: {e}")
        return None


def main():
    """Main diagnostic function."""
    logger = setup_logging()
    
    logger.info("=== COMPREHENSIVE HOSTNAME DIAGNOSTIC ===")
    logger.info(f"Diagnostic started at: {datetime.now()}")
    
    # Example usage - replace with actual device IP and credentials
    device_ip = "wusa-core-a"  # or actual IP
    auth_params = {
        'username': 'admin',  # Replace with actual username
        'password': 'password',  # Replace with actual password
        'timeout': 30
    }
    
    logger.info("To use this diagnostic:")
    logger.info("1. Update device_ip and auth_params with actual values")
    logger.info("2. Run: python diagnose_hostname_issues.py")
    logger.info("3. Review the output for truncation indicators")
    
    # Uncomment the following line to test with actual device
    # test_live_device_hostname(device_ip, auth_params)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
