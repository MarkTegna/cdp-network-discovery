#!/usr/bin/env python3
"""Test the updated Visio exporter with template integration."""

import os
import sys
import logging

# Add the project root to the path
sys.path.insert(0, '.')

from cdp_walker.export.visio_exporter import VisioExporter

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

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

def test_template_integration():
    """Test the Visio export with template integration."""
    
    # Create test data
    links = [
        MockLink("CORE-SW01", "Gi0/1", "DIST-SW01", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("CORE-SW01", "Gi0/2", "DIST-SW02", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("DIST-SW01", "Gi0/1", "ACCESS-SW01", "Gi0/48", "cisco IOS", "Switch"),
        MockLink("DIST-SW01", "Gi0/2", "ACCESS-SW02", "Gi0/48", "cisco IOS", "Switch"),
        MockLink("DIST-SW02", "Gi0/1", "ACCESS-SW03", "Gi0/48", "cisco IOS", "Switch"),
        MockLink("ACCESS-SW01", "Gi0/1", "SERVER-01", "eth0", "linux", "Host"),
        MockLink("ACCESS-SW02", "Gi0/1", "SERVER-02", "eth0", "linux", "Host"),
    ]
    
    # Create output directory
    output_dir = "./template_test_reports"
    os.makedirs(output_dir, exist_ok=True)
    
    # Test the exporter
    exporter = VisioExporter(output_dir)
    
    try:
        print("Testing Visio export with template integration...")
        result_path = exporter.export_topology(links, "CORE-SW01")
        print(f"Export completed successfully!")
        print(f"Result file: {result_path}")
        
        # Check what files were created
        print("\nFiles created:")
        for file in os.listdir(output_dir):
            file_path = os.path.join(output_dir, file)
            size = os.path.getsize(file_path)
            print(f"  - {file} ({size} bytes)")
            
            # If it's a VSDX file, try to verify it can be opened
            if file.endswith('.vsdx'):
                try:
                    from vsdx import VisioFile
                    with VisioFile(file_path) as vis:
                        print(f"    ✓ VSDX file is valid and can be opened")
                        print(f"    ✓ Contains {len(vis.pages)} pages")
                except Exception as e:
                    print(f"    ✗ VSDX file validation failed: {e}")
            
    except Exception as e:
        print(f"Export failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_template_integration()