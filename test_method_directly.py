#!/usr/bin/env python3
"""Test the method directly."""

import os
import sys
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

try:
    from vsdx import VisioFile
    VSDX_AVAILABLE = True
except ImportError:
    VSDX_AVAILABLE = False

# Set up logging
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')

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

def test_method_directly():
    """Test the VSDX creation method directly."""
    
    print("Testing VSDX method directly...")
    
    # Create test data
    links = [
        MockLink("CORE-SW01", "Gi0/1", "DIST-SW01", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("CORE-SW01", "Gi0/2", "DIST-SW02", "Gi0/24", "cisco IOS", "Switch"),
        MockLink("DIST-SW01", "Gi0/1", "ACCESS-SW01", "Gi0/48", "cisco IOS", "Switch"),
    ]
    
    template_path = "templates/TGN-v2.0-Template.vsdx"
    output_path = "./direct_method_test.vsdx"
    seed_device = "CORE-SW01"
    
    print(f"Template exists: {os.path.exists(template_path)}")
    print(f"VSDX available: {VSDX_AVAILABLE}")
    
    if not VSDX_AVAILABLE or not os.path.exists(template_path):
        print("Cannot test - missing requirements")
        return
    
    try:
        print("Opening template...")
        with VisioFile(template_path) as vis:
            print(f"Template opened successfully, pages: {len(vis.pages)}")
            
            # Find the Demo page
            demo_page = None
            for page in vis.pages:
                print(f"Found page: {page.name}")
                if page.name == "Demo":
                    demo_page = page
                    break
            
            if not demo_page:
                print("Demo page not found")
                return
            
            print("Demo page found")
            
            # Extract network information
            devices = set()
            connections = []
            
            for link in links:
                devices.add(link.local_device)
                devices.add(link.neighbor_device_id)
                connections.append({
                    'local': link.local_device,
                    'remote': link.neighbor_device_id,
                    'local_int': link.local_interface,
                    'remote_int': link.neighbor_interface,
                    'platform': link.neighbor_platform,
                    'capabilities': link.capabilities
                })
            
            print(f"Devices: {devices}")
            print(f"Connections: {len(connections)}")
            
            # Check existing shapes on the page
            print(f"Existing shapes on Demo page: {len(demo_page.child_shapes)}")
            for i, shape in enumerate(demo_page.child_shapes):
                print(f"  Shape {i}: {shape}")
                if hasattr(shape, 'text'):
                    print(f"    Text: '{shape.text}'")
                if hasattr(shape, 'master_unique_id'):
                    print(f"    Master ID: {shape.master_unique_id}")
            
            # Try to modify existing shapes instead of adding new ones
            if demo_page.child_shapes:
                print("Modifying existing shapes...")
                device_names = list(devices)
                
                for i, shape in enumerate(demo_page.child_shapes[:len(device_names)]):
                    try:
                        device_name = device_names[i]
                        if hasattr(shape, 'text'):
                            shape.text = device_name
                            print(f"Set shape {i} text to: {device_name}")
                        elif hasattr(vis, 'set_shape_text'):
                            shape_id = vis.get_shape_id(shape)
                            vis.set_shape_text(shape_id, device_name)
                            print(f"Set shape {i} text to: {device_name} via vis.set_shape_text")
                    except Exception as e:
                        print(f"Failed to modify shape {i}: {e}")
            
            else:
                print("No existing shapes to modify")
            
            # Save the file
            vis.save_vsdx(output_path)
            print(f"File saved: {output_path}")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_method_directly()