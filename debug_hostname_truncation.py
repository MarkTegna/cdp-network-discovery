#!/usr/bin/env python3
"""
Debug script to trace hostname truncation issue.

This script will help identify where the hostname "WUSA-C1000-UTIL-C" is being truncated
by examining the actual Excel output and tracing the data flow.

Author: Mark Oldham
"""

import sys
import os
import logging
from pathlib import Path
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).parent))

from cdp_walker.utils.excel_truncation_diagnostic import ExcelTruncationDiagnostic


def setup_logging():
    """Setup detailed logging for debugging."""
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    logging.basicConfig(
        level=logging.DEBUG,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(f'hostname_debug_{datetime.now().strftime("%Y%m%d-%H-%M")}.log')
        ]
    )
    return logging.getLogger(__name__)


def find_latest_excel_file():
    """Find the most recent Excel file in any directory."""
    # Check multiple possible locations
    search_dirs = [
        Path("./reports"),
        Path("./test_files"),
        Path("./test_files/test_executable_output"),
        Path(".")
    ]
    
    all_excel_files = []
    
    for search_dir in search_dirs:
        if search_dir.exists():
            excel_files = list(search_dir.glob("*.xlsx"))
            all_excel_files.extend(excel_files)
    
    if not all_excel_files:
        return None
    
    # Return the most recently modified file
    return max(all_excel_files, key=lambda f: f.stat().st_mtime)


def analyze_hostname_truncation(excel_file_path):
    """Analyze the Excel file for hostname truncation issues."""
    logger = logging.getLogger(__name__)
    
    logger.info(f"Analyzing Excel file: {excel_file_path}")
    
    try:
        import openpyxl
        workbook = openpyxl.load_workbook(excel_file_path)
        
        # Check Device Inventory sheet
        if "Device Inventory" in workbook.sheetnames:
            logger.info("Analyzing Device Inventory sheet...")
            device_sheet = workbook["Device Inventory"]
            
            # Extract all hostnames from column A (starting from row 2)
            hostnames = []
            for row in range(2, device_sheet.max_row + 1):
                hostname_cell = device_sheet.cell(row=row, column=1)
                hostname = hostname_cell.value
                if hostname:
                    hostnames.append((row, hostname, len(hostname)))
                    logger.info(f"Row {row}: '{hostname}' (length: {len(hostname)})")
                    
                    # Check for the specific truncated hostname
                    if hostname == "WUSA-C1000-UTIL-C":
                        logger.warning(f"FOUND TRUNCATED HOSTNAME at row {row}: '{hostname}' (length: {len(hostname)})")
                        
                        # Get additional info from this row
                        ip_cell = device_sheet.cell(row=row, column=2)
                        platform_cell = device_sheet.cell(row=row, column=3)
                        logger.warning(f"  IP Address: {ip_cell.value}")
                        logger.warning(f"  Platform: {platform_cell.value}")
                    
                    # Check for potentially truncated hostnames (exactly 16 characters)
                    if len(hostname) == 16:
                        logger.warning(f"POTENTIALLY TRUNCATED (16 chars) at row {row}: '{hostname}'")
        
        # Check DNS Verification sheet
        if "DNS Verification" in workbook.sheetnames:
            logger.info("Analyzing DNS Verification sheet...")
            dns_sheet = workbook["DNS Verification"]
            
            # Find data start row (after summary)
            data_start_row = 8  # Based on implementation
            
            # Extract hostnames from DNS verification sheet
            for row in range(data_start_row + 1, dns_sheet.max_row + 1):
                hostname_cell = dns_sheet.cell(row=row, column=1)
                hostname = hostname_cell.value
                if hostname:
                    logger.info(f"DNS Row {row}: '{hostname}' (length: {len(hostname)})")
                    
                    # Check for the specific truncated hostname
                    if hostname == "WUSA-C1000-UTIL-C":
                        logger.warning(f"FOUND TRUNCATED HOSTNAME in DNS sheet at row {row}: '{hostname}' (length: {len(hostname)})")
                        
                        # Get additional info from this row
                        ip_cell = dns_sheet.cell(row=row, column=2)
                        logger.warning(f"  IP Address: {ip_cell.value}")
                    
                    # Check for potentially truncated hostnames (exactly 16 characters)
                    if len(hostname) == 16:
                        logger.warning(f"POTENTIALLY TRUNCATED (16 chars) in DNS sheet at row {row}: '{hostname}'")
        
        workbook.close()
        
        # Summary
        logger.info("=== ANALYSIS SUMMARY ===")
        logger.info(f"Total hostnames found in Device Inventory: {len(hostnames)}")
        
        # Check for patterns
        truncated_16_count = sum(1 for _, hostname, length in hostnames if length == 16)
        if truncated_16_count > 0:
            logger.warning(f"Found {truncated_16_count} hostnames with exactly 16 characters (potentially truncated)")
        
        # Find longest hostname
        if hostnames:
            longest = max(hostnames, key=lambda x: x[2])
            logger.info(f"Longest hostname: '{longest[1]}' (length: {longest[2]})")
        
    except Exception as e:
        logger.error(f"Error analyzing Excel file: {e}")
        raise


def run_excel_diagnostic():
    """Run the Excel truncation diagnostic tool."""
    logger = logging.getLogger(__name__)
    
    # Find the latest Excel file
    excel_file = find_latest_excel_file()
    if not excel_file:
        logger.error("No Excel files found in ./reports directory")
        return
    
    logger.info(f"Running Excel diagnostic on: {excel_file}")
    
    try:
        diagnostic = ExcelTruncationDiagnostic()
        results = diagnostic.investigate_excel_truncation(excel_file_path=str(excel_file))
        
        logger.info("=== EXCEL DIAGNOSTIC RESULTS ===")
        logger.info(f"Analysis timestamp: {results['investigation_timestamp']}")
        logger.info(f"Excel file: {excel_file}")
        
        # Device Inventory results
        device_results = results.get('device_inventory_analysis', {})
        logger.info(f"Device Inventory - Total devices: {device_results.get('total_devices', 0)}")
        logger.info(f"Device Inventory - Empty hostnames: {device_results.get('empty_hostnames', 0)}")
        
        # Truncation points
        truncation_points = results.get('truncation_points', [])
        if truncation_points:
            logger.warning(f"TRUNCATION POINTS FOUND: {len(truncation_points)}")
            for point in truncation_points:
                logger.warning(f"  Location: {point['location']}")
                logger.warning(f"  Type: {point['type']}")
                logger.warning(f"  Evidence: {point['evidence']}")
        else:
            logger.info("No truncation points identified")
        
        # Excel file analysis
        excel_analysis = results.get('excel_file_analysis', {})
        if excel_analysis.get('issues_found'):
            logger.warning("EXCEL ISSUES FOUND:")
            for issue in excel_analysis['issues_found']:
                logger.warning(f"  - {issue}")
        
        # Generate and display report
        report = diagnostic.generate_diagnostic_report()
        logger.info("=== DIAGNOSTIC REPORT ===")
        for line in report.split('\n'):
            logger.info(line)
        
    except Exception as e:
        logger.error(f"Excel diagnostic failed: {e}")
        raise


def main():
    """Main function to run hostname truncation debugging."""
    logger = setup_logging()
    
    logger.info("=== HOSTNAME TRUNCATION DEBUG ANALYSIS ===")
    logger.info(f"Analysis started at: {datetime.now()}")
    
    try:
        # Find the latest Excel file
        excel_file = find_latest_excel_file()
        if not excel_file:
            logger.error("No Excel files found in any directory")
            logger.info("Searched directories: ./reports, ./test_files, ./test_files/test_executable_output, .")
            return 1
        
        logger.info(f"Found Excel file: {excel_file}")
        logger.info(f"File size: {excel_file.stat().st_size} bytes")
        logger.info(f"File modified: {datetime.fromtimestamp(excel_file.stat().st_mtime)}")
        
        # Run detailed analysis
        analyze_hostname_truncation(excel_file)
        
        # Run the Excel diagnostic tool
        run_excel_diagnostic()
        
        logger.info("=== ANALYSIS COMPLETE ===")
        return 0
        
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())