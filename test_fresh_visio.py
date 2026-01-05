#!/usr/bin/env python3
"""Fresh test for Visio functionality."""

import os
import sys
import logging
import importlib

# Set up logging
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')

# Add path
sys.path.insert(0, '.')

# Force fresh import
if 'cdp_walker.export.visio_exporter' in sys.modules:
    del sys.modules['cdp_walker.export.visio_exporter']
if 'cdp_walker.export' in sys.modules:
    del sys.modules['cdp_walker.export']
if 'cdp_walker' in sys.modules:
    del sys.modules['cdp_walker']

from cdp_walker.export.visio_exporter import VisioExporter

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

def test_fresh():
    """Fresh test of VSDX functionality."""
    
    print("Testing VSDX functionality with fresh import...")
    
    # Create test data
    links = [
        MockLink("CORE-SW01", "Gi0/1", "DIST-SW01", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("CORE-SW01", "Gi0/2", "DIST-SW02", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("DIST-SW01", "Gi0/1", "ACCESS-SW01", "Gi0/48", "cisco IOS", "Switch"),
    ]
    
    # Create output directory
    output_dir = "./fresh_test_reports"
    os.makedirs(output_dir, exist_ok=True)
    
    # Test the exporter
    print("Creating VisioExporter...")
    exporter = VisioExporter(output_dir)
    
    print(f"Template path: {getattr(exporter, 'template_path', 'NOT FOUND')}")
    
    print("Calling export_topology...")
    result_path = exporter.export_topology(links, "CORE-SW01")
    
    print(f"Result: {result_path}")

if __name__ == "__main__":
    test_fresh()