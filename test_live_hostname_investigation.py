#!/usr/bin/env python3
"""
Live Hostname Investigation Script

This script will connect to the actual device using the provided credentials
and investigate the hostname truncation issue in real-time.

Author: Mark Oldham
"""

import sys
import os
import logging
from pathlib import Path
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from cdp_walker.network.network_walker import NetworkWalker
from cdp_walker.export.excel_exporter import ExcelExporter


def setup_logging():
    """Setup detailed logging for live investigation."""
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
            logging.FileHandler(f'logs/live_hostname_investigation_{timestamp}.log')
        ]
    )
    return logging.getLogger(__name__)


def run_live_hostname_investigation():
    """Run live hostname investigation with actual device credentials."""
    logger = setup_logging()
    
    logger.info("=== LIVE HOSTNAME INVESTIGATION ===")
    logger.info(f"Investigation started at: {datetime.now()}")
    
    # Use the provided credentials
    seed_device = "wusa-core-a"
    auth_params = {
        'username': 'ep-moldham',
        'password': 'vogon#Zaphod4pizza$',
        'timeout': 30
    }
    
    logger.info(f"Testing with seed device: {seed_device}")
    logger.info(f"Username: {auth_params['username']}")
    
    try:
        # Create network walker with enhanced logging
        walker = NetworkWalker(
            max_depth=2,  # Go 2 levels deep to find the truncated device
            concurrency=3,
            auth_params=auth_params,
            dns_lookup=False,  # Disable DNS for this test
            exclude_hostnames="",
            exclude_ip_ranges="",
            exclude_platforms="",
            exclude_capabilities=""
        )
        
        logger.info("Starting network discovery...")
        
        # Discover topology
        links = walker.discover_topology(seed_device, 'auto')
        
        logger.info(f"Discovery completed. Found {len(links)} links")
        
        # Get device inventory
        device_inventory = walker.device_inventory
        logger.info(f"Device inventory contains {len(device_inventory)} devices")
        
        # Log all discovered hostnames for analysis
        logger.info("=== DISCOVERED HOSTNAMES ===")
        for i, device in enumerate(device_inventory, 1):
            hostname = device.hostname
            ip_address = device.ip_address
            logger.info(f"Device {i}: '{hostname}' (length: {len(hostname)}) - IP: {ip_address}")
            
            # Check for the specific truncated hostname
            if hostname == "WUSA-C1000-UTIL-C":
                logger.warning(f"FOUND REPORTED TRUNCATED HOSTNAME: '{hostname}' at IP {ip_address}")
                logger.warning(f"  Length: {len(hostname)} characters")
                logger.warning(f"  Platform: {device.platform}")
                logger.warning(f"  Status: {device.status}")
            
            # Check for potential truncation patterns
            if len(hostname) == 16:
                logger.warning(f"POTENTIAL 16-CHAR TRUNCATION: '{hostname}' at IP {ip_address}")
            elif len(hostname) == 17:
                logger.warning(f"POTENTIAL 17-CHAR TRUNCATION: '{hostname}' at IP {ip_address}")
            elif hostname.endswith('-C'):
                logger.warning(f"ENDS WITH -C (TRUNCATION INDICATOR): '{hostname}' at IP {ip_address}")
        
        # Create Excel export to test the actual output
        timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
        excel_exporter = ExcelExporter(output_dir="./test_files/live_investigation")
        
        logger.info("Creating Excel export...")
        excel_file = excel_exporter.export_topology(links, seed_device, device_inventory)
        logger.info(f"Excel file created: {excel_file}")
        
        # Verify Excel cell values
        logger.info("Verifying Excel cell values...")
        verification_results = excel_exporter.verify_excel_cell_values(excel_file, device_inventory)
        
        logger.info("=== EXCEL VERIFICATION RESULTS ===")
        logger.info(f"Overall Status: {verification_results['overall_status']}")
        
        # Device Inventory sheet results
        device_sheet_results = verification_results.get('device_inventory_sheet', {})
        logger.info(f"Device Inventory Sheet Verified: {device_sheet_results.get('verified', False)}")
        
        device_mismatches = device_sheet_results.get('mismatches', [])
        if device_mismatches:
            logger.warning(f"DEVICE INVENTORY MISMATCHES FOUND: {len(device_mismatches)}")
            for mismatch in device_mismatches:
                logger.warning(f"  Row {mismatch['row']}: Expected '{mismatch['expected_hostname']}', "
                             f"Got '{mismatch['excel_hostname']}' (IP: {mismatch['ip_address']})")
        
        # DNS Verification sheet results
        dns_sheet_results = verification_results.get('dns_verification_sheet', {})
        logger.info(f"DNS Verification Sheet Verified: {dns_sheet_results.get('verified', False)}")
        
        dns_mismatches = dns_sheet_results.get('mismatches', [])
        if dns_mismatches:
            logger.warning(f"DNS VERIFICATION MISMATCHES FOUND: {len(dns_mismatches)}")
            for mismatch in dns_mismatches:
                logger.warning(f"  Row {mismatch['row']}: Expected '{mismatch['expected_hostname']}', "
                             f"Got '{mismatch['excel_hostname']}' (IP: {mismatch['ip_address']})")
        
        # Summary
        logger.info("=== INVESTIGATION SUMMARY ===")
        logger.info(f"Total devices discovered: {len(device_inventory)}")
        logger.info(f"Excel file created: {excel_file}")
        logger.info(f"Excel verification status: {verification_results['overall_status']}")
        
        # Check if we found the specific truncated hostname
        truncated_found = any(device.hostname == "WUSA-C1000-UTIL-C" for device in device_inventory)
        if truncated_found:
            logger.warning("CONFIRMED: Found the reported truncated hostname 'WUSA-C1000-UTIL-C'")
        else:
            logger.info("The reported truncated hostname 'WUSA-C1000-UTIL-C' was not found in this discovery")
        
        return excel_file, verification_results
        
    except Exception as e:
        logger.error(f"Live investigation failed: {e}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")
        return None, None


def main():
    """Main function."""
    try:
        excel_file, results = run_live_hostname_investigation()
        
        if excel_file and results:
            print(f"\nLive investigation completed successfully!")
            print(f"Excel file: {excel_file}")
            print(f"Verification status: {results['overall_status']}")
            return 0
        else:
            print("\nLive investigation failed!")
            return 1
            
    except Exception as e:
        print(f"Investigation error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())