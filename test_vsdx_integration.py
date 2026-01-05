#!/usr/bin/env python3
"""Test script to verify the VisioExporter works with the current code."""

import sys
import os
sys.path.insert(0, '.')

from cdp_walker.export.visio_exporter import VisioExporter
from cdp_walker.network.network_walker import NetworkLink
from datetime import datetime

def test_visio_exporter():
    """Test the VisioExporter with sample data."""
    print("Testing VisioExporter with current code...")
    
    # Create sample network links
    links = [
        NetworkLink(
            local_device="BORO-CORE-A",
            local_interface="GigabitEthernet1/0/1",
            neighbor_device_id="BORO-MDF-SW01",
            neighbor_ip_address="10.4.97.11",
            neighbor_platform="cisco WS-C3850-48T",
            neighbor_interface="GigabitEthernet1/0/48",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=0,
            collection_timestamp=datetime.now(),
            status="success"
        ),
        NetworkLink(
            local_device="BORO-CORE-A",
            local_interface="GigabitEthernet1/0/2",
            neighbor_device_id="BORO-MDF-SW02",
            neighbor_ip_address="10.4.97.12",
            neighbor_platform="cisco WS-C3850-48T",
            neighbor_interface="GigabitEthernet1/0/48",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=0,
            collection_timestamp=datetime.now(),
            status="success"
        )
    ]
    
    # Create VisioExporter
    exporter = VisioExporter(output_dir="./test_reports")
    
    # Test export
    try:
        result_path = exporter.export_topology(links, "boro-core-a")
        print(f"Export completed successfully: {result_path}")
        
        # Check if VSDX file was created
        if result_path.endswith('.vsdx'):
            print("SUCCESS: VSDX file was created!")
            return True
        else:
            print("INFO: Fallback files were created (no VSDX)")
            return False
            
    except Exception as e:
        print(f"ERROR: Export failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_visio_exporter()
    print(f"Test result: {'PASSED' if success else 'FAILED'}")