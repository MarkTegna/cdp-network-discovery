#!/usr/bin/env python3
"""
Debug script to investigate KREM-CORE-A CDP collection issue.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from cdp_walker.network.ssh_manager import SSHManager
from cdp_walker.parser.cdp_parser import CDPParser
from cdp_walker.auth.auth_manager import AuthManager
from cdp_walker.config.config_manager import ConfigManager
import logging

# Set up logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def debug_krem_cdp():
    """Debug KREM-CORE-A CDP collection."""
    
    try:
        # Initialize components
        config_manager = ConfigManager()
        auth_manager = AuthManager(config_manager)
        ssh_manager = SSHManager()
        cdp_parser = CDPParser()
        
        # Get credentials
        logger.info("Collecting credentials...")
        username, password = auth_manager.collect_credentials()
        
        # Set up SSH parameters
        ssh_params = {
            'username': username,
            'password': password,
            'device_type': 'cisco_ios',
            'timeout': 30,
            'session_timeout': 60,
            'auth_timeout': 30,
            'banner_timeout': 15,
            'conn_timeout': 10
        }
        
        # Connect to KREM-CORE-A
        logger.info("Connecting to KREM-CORE-A...")
        connection = ssh_manager.connect_device(
            host='krem-core-a',
            platform='auto',
            auth_params=ssh_params
        )
        
        if not connection:
            logger.error("Failed to connect to KREM-CORE-A")
            return
            
        logger.info("Successfully connected to KREM-CORE-A")
        
        # Get hostname
        try:
            hostname_output = ssh_manager.execute_command(connection, "show hostname")
            logger.info(f"Hostname output: {repr(hostname_output)}")
        except Exception as e:
            logger.warning(f"Failed to get hostname: {e}")
            hostname_output = "krem-core-a"
        
        # Test CDP neighbors detail command
        logger.info("=" * 60)
        logger.info("Testing 'show cdp neighbors detail' command")
        logger.info("=" * 60)
        
        try:
            cdp_detail_output = ssh_manager.execute_command(connection, "show cdp neighbors detail", timeout=60)
            logger.info(f"CDP detail output length: {len(cdp_detail_output) if cdp_detail_output else 0}")
            logger.info(f"CDP detail output (first 1000 chars): {repr(cdp_detail_output[:1000]) if cdp_detail_output else 'None'}")
            
            if cdp_detail_output:
                # Try to parse it
                neighbors = cdp_parser.parse_cdp_detail(cdp_detail_output, "KREM-CORE-A")
                logger.info(f"Parsed neighbors from detail: {len(neighbors) if neighbors else 0}")
                if neighbors:
                    for i, neighbor in enumerate(neighbors):
                        logger.info(f"  Neighbor {i+1}: {neighbor.device_id} ({neighbor.ip_address})")
                else:
                    logger.warning("No neighbors parsed from CDP detail output")
            else:
                logger.warning("CDP detail command returned no output")
                
        except Exception as e:
            logger.error(f"CDP detail command failed: {e}")
        
        # Test CDP entry * command
        logger.info("=" * 60)
        logger.info("Testing 'show cdp entry *' command")
        logger.info("=" * 60)
        
        try:
            cdp_entry_output = ssh_manager.execute_command(connection, "show cdp entry *", timeout=60)
            logger.info(f"CDP entry output length: {len(cdp_entry_output) if cdp_entry_output else 0}")
            logger.info(f"CDP entry output (first 1000 chars): {repr(cdp_entry_output[:1000]) if cdp_entry_output else 'None'}")
            
            if cdp_entry_output:
                # Try to parse it
                neighbors = cdp_parser.parse_cdp_detail(cdp_entry_output, "KREM-CORE-A")
                logger.info(f"Parsed neighbors from entry: {len(neighbors) if neighbors else 0}")
                if neighbors:
                    for i, neighbor in enumerate(neighbors):
                        logger.info(f"  Neighbor {i+1}: {neighbor.device_id} ({neighbor.ip_address})")
                else:
                    logger.warning("No neighbors parsed from CDP entry output")
            else:
                logger.warning("CDP entry command returned no output")
                
        except Exception as e:
            logger.error(f"CDP entry command failed: {e}")
        
        # Test basic CDP neighbors command
        logger.info("=" * 60)
        logger.info("Testing 'show cdp neighbors' command")
        logger.info("=" * 60)
        
        try:
            cdp_basic_output = ssh_manager.execute_command(connection, "show cdp neighbors", timeout=30)
            logger.info(f"CDP basic output length: {len(cdp_basic_output) if cdp_basic_output else 0}")
            logger.info(f"CDP basic output: {repr(cdp_basic_output) if cdp_basic_output else 'None'}")
                
        except Exception as e:
            logger.error(f"CDP basic command failed: {e}")
        
        # Test CDP status
        logger.info("=" * 60)
        logger.info("Testing 'show cdp' command")
        logger.info("=" * 60)
        
        try:
            cdp_status_output = ssh_manager.execute_command(connection, "show cdp", timeout=30)
            logger.info(f"CDP status output: {repr(cdp_status_output) if cdp_status_output else 'None'}")
                
        except Exception as e:
            logger.error(f"CDP status command failed: {e}")
        
        # Disconnect
        ssh_manager.disconnect(connection)
        logger.info("Disconnected from KREM-CORE-A")
        
    except Exception as e:
        logger.error(f"Debug failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_krem_cdp()