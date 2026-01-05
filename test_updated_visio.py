#!/usr/bin/env python3
"""Test the updated Visio exporter with vsdx library integration."""

import os
import sys
from datetime import datetime

# Add the project root to the path
sys.path.insert(0, '.')

from cdp_walker.export.visio_exporter import VisioExporter

class MockLink:
    """Mock CDP link for testing."""
    def __init__(self, local_device, local_interface, neighbor_device_id, neighbor_interface, 
                 neighbor_platform=None, capabilities=None, depth=1):
        self.local_device = local_device
        self.local_interface = local_interface
        self.neighbor_device_id = neighbor_device_id
        self.neighbor_interface = neighbor_interface
        self.neighbor_platform = neighbor_platform or "cisco IOS"
        self.capabilities = capabilities or "Router Switch"
        self.depth = depth

def test_visio_export():
    """Test the Visio export functionality."""
    
    # Create test data
    links = [
        MockLink("CORE-SW01", "Gi0/1", "DIST-SW01", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("CORE-SW01", "Gi0/2", "DIST-SW02", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("DIST-SW01", "Gi0/1", "ACCESS-SW01", "Gi0/48", "cisco IOS", "Switch"),
        MockLink("DIST-SW01", "Gi0/2", "ACCESS-SW02", "Gi0/48", "cisco IOS", "Switch"),
        MockLink("DIST-SW02", "Gi0/1", "ACCESS-SW03", "Gi0/48", "cisco IOS", "Switch"),
    ]
    
    # Create output directory
    output_dir = "./test_reports"
    os.makedirs(output_dir, exist_ok=True)
    
    # Test the exporter
    exporter = VisioExporter(output_dir)
    
    try:
        result_path = exporter.export_topology(links, "CORE-SW01")
        print(f"Export completed successfully!")
        print(f"Result file: {result_path}")
        
        # Check what files were created
        print("\nFiles created:")
        for file in os.listdir(output_dir):
            file_path = os.path.join(output_dir, file)
            size = os.path.getsize(file_path)
            print(f"  - {file} ({size} bytes)")
            
    except Exception as e:
        print(f"Export failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_visio_export()