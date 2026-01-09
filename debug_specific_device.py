#!/usr/bin/env python3
"""
Debug Specific Device Hostname Truncation

This script will connect to the specific device WUSA-C1000-UTIL-C and trace
exactly where the hostname truncation is occurring.

Author: Mark Oldham
"""

import sys
import os
import logging
from pathlib import Path
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from cdp_walker.network.ssh_manager import SSHManager
from cdp_walker.parser.cdp_parser import CDPParser
from cdp_walker.utils.hostname_validator import create_hostname_validator


def setup_logging():
    """Setup detailed logging for debugging."""
    timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Create logs directory if it doesn't exist
    log_dir = Path("./logs")
    log_dir.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=logging.DEBUG,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(f'logs/debug_specific_device_{timestamp}.log')
        ]
    )
    return logging.getLogger(__name__)


def debug_specific_device():
    """Debug the specific device that shows truncation."""
    logger = setup_logging()
    
    logger.info("=== DEBUGGING SPECIFIC DEVICE HOSTNAME TRUNCATION ===")
    logger.info(f"Investigation started at: {datetime.now()}")
    
    # Target the specific device that shows truncation
    device_ip = "10.9.6.209"  # One of the WUSA-C1000-UTIL- devices from the logs
    auth_params = {
        'username': 'ep-moldham',
        'password': 'vogon#Zaphod4pizza$',
        'timeout': 30
    }
    
    logger.info(f"Connecting to specific device: {device_ip}")
    logger.info("Expected hostname: WUSA-C1000-UTIL-C (17 characters)")
    logger.info("Observed hostname: WUSA-C1000-UTIL- (16 characters)")
    
    ssh_manager = SSHManager()
    validator = create_hostname_validator()
    
    try:
        # Connect to the specific device
        connection, connection_type = ssh_manager.connect_device(
            host=device_ip,
            platform='auto',
            auth_params=auth_params
        )
        
        if not connection:
            logger.error(f"Failed to connect to {device_ip}")
            return None
        
        logger.info(f"Connected to {device_ip} via {connection_type}")
        
        # Test 1: Raw show hostname command
        logger.info("=== TEST 1: RAW SHOW HOSTNAME COMMAND ===")
        try:
            hostname_output = ssh_manager.execute_command(connection, "show hostname", timeout=15)
            logger.info(f"Raw show hostname output: {repr(hostname_output)}")
            
            if hostname_output:
                lines = hostname_output.strip().split('\n')
                for i, line in enumerate(lines):
                    logger.info(f"Line {i}: {repr(line)} (length: {len(line)})")
                
                # Extract first line
                first_line = lines[0].strip() if lines else ""
                logger.info(f"First line extracted: '{first_line}' (length: {len(first_line)})")
                
        except Exception as e:
            logger.error(f"show hostname failed: {e}")
        
        # Test 2: Raw show running-config | include hostname
        logger.info("=== TEST 2: RAW SHOW RUNNING-CONFIG | INCLUDE HOSTNAME ===")
        try:
            config_output = ssh_manager.execute_command(connection, "show running-config | include hostname", timeout=20)
            logger.info(f"Raw config output: {repr(config_output)}")
            
            if config_output:
                lines = config_output.strip().split('\n')
                for i, line in enumerate(lines):
                    logger.info(f"Config Line {i}: {repr(line)} (length: {len(line)})")
                
                # Extract hostname from config
                import re
                for line in lines:
                    match = re.search(r'hostname\s+(\S+)', line, re.IGNORECASE)
                    if match:
                        hostname = match.group(1).strip()
                        logger.info(f"Hostname from config: '{hostname}' (length: {len(hostname)})")
                        
                        # Character-by-character analysis
                        logger.info("Character-by-character analysis:")
                        for i, char in enumerate(hostname):
                            logger.info(f"  [{i}]: '{char}' (ord: {ord(char)})")
                
        except Exception as e:
            logger.error(f"show running-config failed: {e}")
        
        # Test 3: SSH prompt analysis
        logger.info("=== TEST 3: SSH PROMPT ANALYSIS ===")
        try:
            # Get base prompt
            base_prompt = getattr(connection, 'base_prompt', '')
            logger.info(f"SSH base_prompt: {repr(base_prompt)} (length: {len(base_prompt)})")
            
            # Get fresh prompt
            fresh_prompt = connection.find_prompt()
            logger.info(f"Fresh prompt: {repr(fresh_prompt)} (length: {len(fresh_prompt)})")
            
            # Character analysis of prompts
            for prompt_name, prompt_value in [('base_prompt', base_prompt), ('fresh_prompt', fresh_prompt)]:
                if prompt_value:
                    logger.info(f"{prompt_name} character analysis:")
                    for i, char in enumerate(prompt_value):
                        logger.info(f"  [{i}]: '{char}' (ord: {ord(char)})")
                    
                    # Extract hostname from prompt
                    hostname = prompt_value.replace('#', '').replace('>', '').strip()
                    logger.info(f"Hostname from {prompt_name}: '{hostname}' (length: {len(hostname)})")
                
        except Exception as e:
            logger.error(f"SSH prompt analysis failed: {e}")
        
        # Test 4: CDP neighbors to see how this device appears to others
        logger.info("=== TEST 4: CDP NEIGHBORS ANALYSIS ===")
        try:
            cdp_output = ssh_manager.execute_command(connection, "show cdp neighbors detail", timeout=60)
            if cdp_output:
                logger.info(f"CDP output length: {len(cdp_output)} characters")
                
                # Look for any references to this device in CDP output
                lines = cdp_output.split('\n')
                for i, line in enumerate(lines):
                    if 'WUSA-C1000-UTIL' in line.upper():
                        logger.info(f"CDP Line {i} contains device reference: {repr(line)}")
                
                # Parse CDP to see neighbor device IDs
                parser = CDPParser()
                neighbors = parser.parse_cdp_detail(cdp_output, device_ip)
                logger.info(f"Found {len(neighbors)} CDP neighbors")
                
                for neighbor in neighbors:
                    logger.info(f"Neighbor device ID: '{neighbor.device_id}' (length: {len(neighbor.device_id)})")
                    if len(neighbor.device_id) == 16:
                        logger.warning(f"16-char neighbor found: '{neighbor.device_id}'")
                
        except Exception as e:
            logger.error(f"CDP analysis failed: {e}")
        
        # Test 5: Test the actual hostname extraction methods used by the system
        logger.info("=== TEST 5: SYSTEM HOSTNAME EXTRACTION METHODS ===")
        
        # Import the actual method used by NetworkWalker
        from cdp_walker.network.network_walker import NetworkWalker
        
        # Create a temporary NetworkWalker instance to test its hostname extraction
        walker = NetworkWalker(
            max_depth=1,
            concurrency=1,
            auth_params=auth_params
        )
        
        # Test the _get_device_hostname method
        try:
            extracted_hostname = walker._get_device_hostname(connection, device_ip)
            logger.info(f"NetworkWalker extracted hostname: '{extracted_hostname}' (length: {len(extracted_hostname)})")
            
            # Character analysis
            logger.info("NetworkWalker hostname character analysis:")
            for i, char in enumerate(extracted_hostname):
                logger.info(f"  [{i}]: '{char}' (ord: {ord(char)})")
                
        except Exception as e:
            logger.error(f"NetworkWalker hostname extraction failed: {e}")
        
        # Test 6: Test individual hostname extraction strategies
        logger.info("=== TEST 6: INDIVIDUAL HOSTNAME EXTRACTION STRATEGIES ===")
        
        # Strategy 1: show hostname with enhanced parsing
        try:
            hostname_output = ssh_manager.execute_command(connection, "show hostname", timeout=15)
            if hostname_output:
                # Test different parsing approaches
                approaches = [
                    ("strip_split_first", hostname_output.strip().split('\n')[0].strip()),
                    ("strip_only", hostname_output.strip()),
                    ("split_first_strip", hostname_output.split('\n')[0].strip()),
                    ("printable_filter", ''.join(char for char in hostname_output.strip().split('\n')[0] if char.isprintable() and ord(char) >= 32).strip())
                ]
                
                for approach_name, result in approaches:
                    logger.info(f"Approach '{approach_name}': '{result}' (length: {len(result)})")
                    
        except Exception as e:
            logger.error(f"Enhanced hostname parsing failed: {e}")
        
        ssh_manager.disconnect(connection)
        
        logger.info("=== DEBUGGING COMPLETE ===")
        return True
        
    except Exception as e:
        logger.error(f"Device debugging failed: {e}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")
        return False


def main():
    """Main function."""
    try:
        success = debug_specific_device()
        
        if success:
            print(f"\nDevice debugging completed successfully!")
            print(f"Check the log file for detailed analysis.")
            return 0
        else:
            print("\nDevice debugging failed!")
            return 1
            
    except Exception as e:
        print(f"Debugging error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())