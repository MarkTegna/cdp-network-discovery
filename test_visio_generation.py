#!/usr/bin/env python3
"""
Test Visio generation with mock data.
"""

import sys
import os
from datetime import datetime

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cdp_walker.export.visio_exporter import VisioExporter

# Mock NetworkLink class for testing
class MockNetworkLink:
    def __init__(self, local_device, neighbor_device_id, local_interface, neighbor_interface, 
                 neighbor_platform="", capabilities="", depth=0, status="success"):
        self.local_device = local_device
        self.neighbor_device_id = neighbor_device_id
        self.local_interface = local_interface
        self.neighbor_interface = neighbor_interface
        self.neighbor_platform = neighbor_platform
        self.capabilities = capabilities
        self.depth = depth
        self.status = status

def test_visio_generation():
    """Test Visio generation with mock network data."""
    
    print("Testing Visio generation with mock data...")
    print("=" * 50)
    
    try:
        # Create mock network links
        mock_links = [
            MockNetworkLink("CORE-SW01", "DIST-SW01", "Gi1/0/1", "Gi0/1", "cisco WS-C3850", "Switch"),
            MockNetworkLink("CORE-SW01", "DIST-SW02", "Gi1/0/2", "Gi0/1", "cisco WS-C3850", "Switch"),
            MockNetworkLink("DIST-SW01", "ACCESS-SW01", "Gi1/0/1", "Gi0/24", "cisco WS-C2960", "Switch"),
            MockNetworkLink("DIST-SW02", "ACCESS-SW02", "Gi1/0/1", "Gi0/24", "cisco WS-C2960", "Switch"),
        ]
        
        print(f"Created {len(mock_links)} mock network links")
        
        # Create Visio exporter
        output_dir = "./test_visio_output"
        os.makedirs(output_dir, exist_ok=True)
        
        visio_exporter = VisioExporter(output_dir)
        print("✓ VisioExporter created successfully")
        
        # Generate Visio diagram
        seed_device = "CORE-SW01"
        print(f"Generating Visio diagram for seed device: {seed_device}")
        
        visio_file = visio_exporter.export_topology(mock_links, seed_device)
        
        if visio_file and os.path.exists(visio_file):
            file_size = os.path.getsize(visio_file)
            print(f"✓ Visio diagram generated successfully: {visio_file}")
            print(f"✓ File size: {file_size:,} bytes")
            return True
        else:
            print("✗ Visio file was not created")
            return False
            
    except Exception as e:
        print(f"✗ Visio generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_visio_generation()
    if success:
        print("\n✓ Visio generation test completed successfully!")
        print("The --generate-visio functionality is working correctly.")
    else:
        print("\n✗ Visio generation test failed!")
        print("There is an issue with the Visio export functionality.")
    
    sys.exit(0 if success else 1)