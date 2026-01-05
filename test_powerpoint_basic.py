#!/usr/bin/env python3
"""
Basic test for PowerPoint exporter functionality.
"""

import sys
import os
from datetime import datetime

# Add the project root to the path
sys.path.insert(0, '.')

from cdp_walker.export.powerpoint_exporter import PowerPointExporter

class MockLink:
    def __init__(self, local_device, local_interface, neighbor_device_id, neighbor_ip_address, 
                 neighbor_platform, neighbor_interface, capabilities, depth=0):
        self.local_device = local_device
        self.local_interface = local_interface
        self.neighbor_device_id = neighbor_device_id
        self.neighbor_ip_address = neighbor_ip_address
        self.neighbor_platform = neighbor_platform
        self.neighbor_interface = neighbor_interface
        self.capabilities = capabilities
        self.depth = depth
        self.collection_timestamp = datetime.now()
        self.status = 'success'

def test_powerpoint_export():
    """Test basic PowerPoint export functionality."""
    print("Testing PowerPoint Exporter...")
    
    # Create test data
    links = [
        MockLink(
            local_device="CORE-SWITCH",
            local_interface="GigabitEthernet1/0/1",
            neighbor_device_id="DIST-SWITCH-01",
            neighbor_ip_address="192.168.1.10",
            neighbor_platform="cisco WS-C3850-24T",
            neighbor_interface="GigabitEthernet1/0/24",
            capabilities="Switch IGMP",
            depth=0
        ),
        MockLink(
            local_device="DIST-SWITCH-01",
            local_interface="GigabitEthernet1/0/1",
            neighbor_device_id="ACCESS-SWITCH-01",
            neighbor_ip_address="192.168.1.20",
            neighbor_platform="cisco WS-C2960X-48FPD-L",
            neighbor_interface="GigabitEthernet1/0/48",
            capabilities="Switch IGMP",
            depth=1
        )
    ]
    
    # Create output directory
    output_dir = "./test_powerpoint_output"
    os.makedirs(output_dir, exist_ok=True)
    
    # Create PowerPoint exporter
    exporter = PowerPointExporter(output_dir)
    
    # Test export
    try:
        result_path = exporter.export_topology(links, "CORE-SWITCH")
        print(f"✓ PowerPoint export successful: {result_path}")
        
        # Check if file was created
        if os.path.exists(result_path):
            file_size = os.path.getsize(result_path)
            print(f"✓ File created successfully, size: {file_size} bytes")
            
            # Check file extension
            if result_path.endswith('.pptx'):
                print("✓ PowerPoint file (.pptx) created")
            else:
                print(f"ℹ Fallback file created: {result_path}")
        else:
            print("✗ File was not created")
            
    except Exception as e:
        print(f"✗ PowerPoint export failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_powerpoint_export()