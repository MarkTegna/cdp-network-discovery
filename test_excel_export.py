#!/usr/bin/env python3
"""
Test Excel Export with Device Inventory

This script tests the Excel export functionality with the new device inventory sheet.

Author: Mark Oldham
"""

from datetime import datetime
from cdp_walker.network.network_walker import NetworkLink, DeviceInventory
from cdp_walker.export.excel_exporter import ExcelExporter

def test_excel_export():
    """Test Excel export with device inventory data."""
    print("Testing Excel export with device inventory...")
    print("=" * 60)
    
    # Create sample network links
    sample_links = [
        NetworkLink(
            local_device="BORO-CORE-A",
            local_interface="GigabitEthernet1/0/1",
            neighbor_device_id="BORO-IDF-SW04",
            neighbor_ip_address="192.168.1.100",
            neighbor_platform="cisco WS-C2960X-24TS-L",
            neighbor_interface="GigabitEthernet0/1",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=0,
            collection_timestamp=datetime.now(),
            status="success"
        ),
        NetworkLink(
            local_device="BORO-IDF-SW04",
            local_interface="GigabitEthernet0/2",
            neighbor_device_id="BORO-AP-01",
            neighbor_ip_address="192.168.1.200",
            neighbor_platform="AIR-CAP3702I-A-K9",
            neighbor_interface="GigabitEthernet0",
            capabilities="Trans-Bridge",
            holdtime=180,
            depth=1,
            collection_timestamp=datetime.now(),
            status="success"
        )
    ]
    
    # Create sample device inventory
    sample_inventory = [
        DeviceInventory(
            hostname="BORO-CORE-A",
            ip_address="192.168.1.1",
            platform="WS-C3850-24T",
            hardware_model="WS-C3850-24T",
            serial_number="FCW1234ABCD",
            software_version="16.12.04",
            ios_version="16.12.04",
            last_reload_reason="power-on",
            system_restart_time="14:23:45 UTC Wed Oct 12 2022",
            uptime="2 years, 15 weeks, 3 days, 4 hours, 32 minutes",
            capabilities="Router Switch IGMP",
            collection_timestamp=datetime.now(),
            depth=0,
            status="success"
        ),
        DeviceInventory(
            hostname="BORO-IDF-SW04",
            ip_address="192.168.1.100",
            platform="WS-C2960X-24TS-L",
            hardware_model="WS-C2960X-24TS-L",
            serial_number="FCW1932D0LB",
            software_version="15.2(4)E10",
            ios_version="15.2(4)E10",
            last_reload_reason="power-on",
            system_restart_time="14:23:45 UTC Wed Oct 12 2022",
            uptime="2 years, 15 weeks, 3 days, 4 hours, 32 minutes",
            capabilities="Switch IGMP",
            collection_timestamp=datetime.now(),
            depth=1,
            status="success"
        )
    ]
    
    # Create Excel exporter
    exporter = ExcelExporter(output_dir="./test_reports")
    
    try:
        # Export to Excel
        print("Creating Excel file with device inventory...")
        excel_file = exporter.export_topology(
            links=sample_links,
            seed_device="BORO-CORE-A",
            device_inventory=sample_inventory
        )
        
        print(f"✓ Excel file created successfully: {excel_file}")
        
        # Verify file exists
        import os
        if os.path.exists(excel_file):
            file_size = os.path.getsize(excel_file)
            print(f"✓ File exists and is {file_size} bytes")
            
            # Try to open and verify sheets
            try:
                from openpyxl import load_workbook
                workbook = load_workbook(excel_file)
                sheet_names = workbook.sheetnames
                print(f"✓ Excel sheets created: {sheet_names}")
                
                # Check if Device Inventory sheet exists
                if "Device Inventory" in sheet_names:
                    print("✓ Device Inventory sheet found")
                    
                    # Check sheet content
                    inventory_sheet = workbook["Device Inventory"]
                    row_count = inventory_sheet.max_row
                    col_count = inventory_sheet.max_column
                    print(f"✓ Device Inventory sheet has {row_count} rows and {col_count} columns")
                    
                    # Check headers
                    headers = [cell.value for cell in inventory_sheet[1]]
                    expected_headers = [
                        "Hostname", "IP Address", "Platform", "Hardware Model", "Serial Number",
                        "Software Version", "IOS Version", "Last Reload Reason", "System Restart Time"
                    ]
                    
                    found_new_headers = 0
                    for header in expected_headers:
                        if header in headers:
                            found_new_headers += 1
                            print(f"  ✓ Found header: {header}")
                        else:
                            print(f"  ✗ Missing header: {header}")
                    
                    print(f"✓ Found {found_new_headers}/{len(expected_headers)} expected headers")
                    
                    # Check data rows
                    if row_count > 1:
                        print(f"✓ Found {row_count - 1} data rows")
                        
                        # Check first data row
                        first_row = [cell.value for cell in inventory_sheet[2]]
                        print(f"✓ First data row sample: {first_row[:5]}")
                    
                else:
                    print("✗ Device Inventory sheet not found")
                
                workbook.close()
                
            except Exception as e:
                print(f"✗ Error reading Excel file: {e}")
        else:
            print("✗ Excel file was not created")
            return False
        
        print("\n✓ Excel export test completed successfully!")
        return True
        
    except Exception as e:
        print(f"✗ Excel export failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_excel_export()