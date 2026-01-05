#!/usr/bin/env python3
"""Final test of VSDX functionality."""

import os
import sys
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

# Add path
sys.path.insert(0, '.')

# Import directly from file
import importlib.util
spec = importlib.util.spec_from_file_location("visio_exporter", "cdp_walker/export/visio_exporter.py")
visio_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(visio_module)

VisioExporter = visio_module.VisioExporter

class MockLink:
    def __init__(self, local_device, local_interface, neighbor_device_id, neighbor_interface, 
                 neighbor_platform=None, capabilities=None, depth=1):
        self.local_device = local_device
        self.local_interface = local_interface
        self.neighbor_device_id = neighbor_device_id
        self.neighbor_interface = neighbor_interface
        self.neighbor_platform = neighbor_platform or "cisco IOS"
        self.capabilities = capabilities or "Router Switch"
        self.depth = depth

def test_final():
    """Final test of VSDX functionality."""
    
    print("Testing VSDX functionality with direct file import...")
    
    # Create test data
    links = [
        MockLink("CORE-SW01", "Gi0/1", "DIST-SW01", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("CORE-SW01", "Gi0/2", "DIST-SW02", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("DIST-SW01", "Gi0/1", "ACCESS-SW01", "Gi0/48", "cisco IOS", "Switch"),
    ]
    
    # Create output directory
    output_dir = "./final_test_reports"
    os.makedirs(output_dir, exist_ok=True)
    
    # Test the exporter
    print("Creating VisioExporter...")
    exporter = VisioExporter(output_dir)
    
    print(f"Template path: {getattr(exporter, 'template_path', 'NOT FOUND')}")
    print(f"Template exists: {os.path.exists('templates/TGN-v2.0-Template.vsdx')}")
    
    print("Calling export_topology...")
    result_path = exporter.export_topology(links, "CORE-SW01")
    
    print(f"Result: {result_path}")
    
    # Check files
    print("\nFiles created:")
    for file in os.listdir(output_dir):
        file_path = os.path.join(output_dir, file)
        size = os.path.getsize(file_path)
        print(f"  - {file} ({size} bytes)")
        
        if file.endswith('.vsdx'):
            print("    ✓ VSDX file created!")
            
            # Try to open it with vsdx library
            try:
                from vsdx import VisioFile
                with VisioFile(file_path) as vis:
                    print(f"    ✓ VSDX file is valid ({len(vis.pages)} pages)")
            except Exception as e:
                print(f"    ✗ VSDX file validation failed: {e}")

if __name__ == "__main__":
    test_final()