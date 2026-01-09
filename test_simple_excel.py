#!/usr/bin/env python3
"""Simple test of Excel export functionality with realistic seed device."""

from cdp_walker.export.excel_exporter import ExcelExporter
from cdp_walker.network.network_walker import DeviceInventory
from datetime import datetime
import tempfile
import os
import shutil

def main():
    # Create test
    temp_dir = tempfile.mkdtemp()
    exporter = ExcelExporter(output_dir=temp_dir)

    # Create test devices with realistic names including the seed device
    devices = [
        DeviceInventory(
            hostname='wusa-core-a',  # Seed device
            ip_address='192.168.1.1',
            platform='Cisco IOS-XE',
            collection_timestamp=datetime.now(),
            depth=0,
            status='success'
        ),
        DeviceInventory(
            hostname='wusa-distribution-switch-building-a-floor-2',  # Long hostname
            ip_address='192.168.1.2',
            platform='Cisco IOS',
            collection_timestamp=datetime.now(),
            depth=1,
            status='success'
        ),
        DeviceInventory(
            hostname='wusa-access-switch-conference-room-east-wing',  # Another long hostname
            ip_address='192.168.1.3',
            platform='Cisco IOS',
            collection_timestamp=datetime.now(),
            depth=2,
            status='success'
        ),
        DeviceInventory(
            hostname='A' * 63,  # Maximum length hostname
            ip_address='192.168.1.4',
            platform='Cisco IOS-XE',
            collection_timestamp=datetime.now(),
            depth=2,
            status='success'
        )
    ]

    print(f"Testing Excel export with {len(devices)} devices")
    print("Device hostnames:")
    for device in devices:
        print(f"  - {device.hostname} ({len(device.hostname)} chars)")

    # Export using the seed device
    excel_file = exporter.export_topology([], 'wusa-core-a', devices)
    print(f'\nExcel file created: {excel_file}')

    # Verify
    results = exporter.verify_excel_cell_values(excel_file, devices)
    print(f'\nVerification Results:')
    print(f'  Overall status: {results["overall_status"]}')
    print(f'  Device inventory verified: {results["device_inventory_sheet"]["verified"]}')
    print(f'  DNS verification verified: {results["dns_verification_sheet"]["verified"]}')
    
    if results["device_inventory_sheet"]["mismatches"]:
        print(f'  Device inventory mismatches: {len(results["device_inventory_sheet"]["mismatches"])}')
        for mismatch in results["device_inventory_sheet"]["mismatches"]:
            print(f'    Row {mismatch["row"]}: Expected "{mismatch["expected_hostname"]}", Got "{mismatch["excel_hostname"]}"')
    
    if results["dns_verification_sheet"]["mismatches"]:
        print(f'  DNS verification mismatches: {len(results["dns_verification_sheet"]["mismatches"])}')

    # Test column width calculation
    hostnames = [device.hostname for device in devices]
    column_width = exporter.calculate_hostname_column_width(hostnames)
    print(f'\nColumn width calculation:')
    print(f'  Calculated width: {column_width}')
    print(f'  Longest hostname: {max(hostnames, key=len)} ({len(max(hostnames, key=len))} chars)')

    print(f'\nExcel file size: {os.path.getsize(excel_file):,} bytes')
    
    # Don't cleanup immediately to avoid file locking issues
    print(f'\nTest completed successfully!')
    print(f'Excel file available at: {excel_file}')
    print(f'Temp directory: {temp_dir}')

if __name__ == "__main__":
    main()