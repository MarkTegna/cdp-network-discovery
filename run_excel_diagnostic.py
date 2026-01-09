#!/usr/bin/env python3
"""
Script to run Excel truncation diagnostic analysis.

This script executes the diagnostic tool to identify hostname truncation issues
in Excel exports and generates a comprehensive report.

Author: Mark Oldham
"""

import sys
from pathlib import Path
from datetime import datetime

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent))

from cdp_walker.utils.excel_truncation_diagnostic import create_diagnostic_tool
from cdp_walker.network.network_walker import DeviceInventory


def create_test_device_inventory():
    """Create test DeviceInventory objects with various hostname lengths."""
    test_devices = [
        DeviceInventory(
            hostname="SW1",
            ip_address="192.168.1.1",
            platform="Cisco IOS",
            collection_timestamp=datetime.now(),
            depth=0,
            status="success"
        ),
        DeviceInventory(
            hostname="CORE-SWITCH-01",
            ip_address="192.168.1.2",
            platform="Cisco IOS-XE",
            collection_timestamp=datetime.now(),
            depth=1,
            status="success"
        ),
        DeviceInventory(
            hostname="DISTRIBUTION-SWITCH-BUILDING-A-FLOOR-2",
            ip_address="192.168.1.3",
            platform="Cisco NX-OS",
            collection_timestamp=datetime.now(),
            depth=1,
            status="success"
        ),
        DeviceInventory(
            hostname="VERY-LONG-HOSTNAME-THAT-MIGHT-BE-TRUNCATED-IN-EXCEL-TABS",
            ip_address="192.168.1.4",
            platform="Cisco IOS",
            collection_timestamp=datetime.now(),
            depth=2,
            status="success"
        ),
        DeviceInventory(
            hostname="A" * 63,  # Maximum length hostname
            ip_address="192.168.1.5",
            platform="Cisco IOS-XE",
            collection_timestamp=datetime.now(),
            depth=2,
            status="success"
        )
    ]
    
    return test_devices


def main():
    """Main function to run diagnostic analysis."""
    print("Excel Truncation Diagnostic Analysis")
    print("=" * 50)
    
    # Create diagnostic tool
    diagnostic = create_diagnostic_tool()
    
    # Create test device inventory
    test_inventory = create_test_device_inventory()
    print(f"Created {len(test_inventory)} test DeviceInventory objects")
    
    # Run investigation
    print("\nRunning diagnostic investigation...")
    results = diagnostic.investigate_excel_truncation(device_inventory=test_inventory)
    
    # Generate and display report
    print("\nGenerating diagnostic report...")
    report = diagnostic.generate_diagnostic_report()
    print(report)
    
    # Save detailed results to file
    results_file = Path("excel_truncation_diagnostic_results.txt")
    with open(results_file, 'w') as f:
        f.write(report)
        f.write("\n\nDETAILED RESULTS:\n")
        f.write("=" * 50 + "\n")
        
        # Write detailed analysis
        for section, data in results.items():
            f.write(f"\n{section.upper()}:\n")
            f.write(str(data))
            f.write("\n")
    
    print(f"\nDetailed results saved to: {results_file}")
    
    # Test data flow tracing
    print("\nTracing hostname data flow...")
    trace_results = diagnostic.trace_hostname_data_flow(test_inventory)
    
    print("Data Flow Trace Results:")
    print(f"  - Input hostnames: {len(trace_results['input_hostnames'])}")
    print(f"  - Processing steps: {len(trace_results['processing_steps'])}")
    print(f"  - Data integrity: {trace_results['data_integrity_check']}")
    
    # Check for existing Excel files to analyze
    reports_dir = Path("reports")
    if reports_dir.exists():
        excel_files = list(reports_dir.glob("*.xlsx"))
        if excel_files:
            print(f"\nFound {len(excel_files)} Excel files in reports directory")
            latest_file = max(excel_files, key=lambda f: f.stat().st_mtime)
            print(f"Analyzing latest Excel file: {latest_file}")
            
            # Analyze existing Excel file
            file_results = diagnostic.investigate_excel_truncation(
                excel_file_path=str(latest_file),
                device_inventory=test_inventory
            )
            
            # Generate updated report
            updated_report = diagnostic.generate_diagnostic_report()
            print("\nUpdated diagnostic report with Excel file analysis:")
            print(updated_report)
    
    print("\nDiagnostic analysis completed!")
    return results


if __name__ == "__main__":
    try:
        results = main()
        sys.exit(0)
    except Exception as e:
        print(f"Error running diagnostic: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)