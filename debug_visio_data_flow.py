#!/usr/bin/env python3
"""
Debug script to understand data flow from network discovery to Visio generation.
"""

import sys
import os
from datetime import datetime

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cdp_walker.export.visio_exporter import VisioExporter
from cdp_walker.network.network_walker import NetworkLink

def create_test_links():
    """Create test network links similar to what would come from real discovery."""
    
    # Create a more comprehensive set of test links
    test_links = [
        # Core to Distribution layer
        NetworkLink(
            local_device="BORO-CORE-A",
            local_interface="Gi1/0/1", 
            neighbor_device_id="DIST-SW-01",
            neighbor_ip_address="10.1.1.10",
            neighbor_platform="cisco WS-C3850-24T",
            neighbor_interface="Gi0/1",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=0,
            collection_timestamp=datetime.now(),
            status="success"
        ),
        NetworkLink(
            local_device="BORO-CORE-A",
            local_interface="Gi1/0/2",
            neighbor_device_id="DIST-SW-02", 
            neighbor_ip_address="10.1.1.11",
            neighbor_platform="cisco WS-C3850-24T",
            neighbor_interface="Gi0/1",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=0,
            collection_timestamp=datetime.now(),
            status="success"
        ),
        # Distribution to Access layer
        NetworkLink(
            local_device="DIST-SW-01",
            local_interface="Gi1/0/1",
            neighbor_device_id="ACCESS-SW-01",
            neighbor_ip_address="10.1.2.10",
            neighbor_platform="cisco WS-C2960-24TC",
            neighbor_interface="Gi0/24",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=1,
            collection_timestamp=datetime.now(),
            status="success"
        ),
        NetworkLink(
            local_device="DIST-SW-01",
            local_interface="Gi1/0/2",
            neighbor_device_id="ACCESS-SW-02",
            neighbor_ip_address="10.1.2.11", 
            neighbor_platform="cisco WS-C2960-24TC",
            neighbor_interface="Gi0/24",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=1,
            collection_timestamp=datetime.now(),
            status="success"
        ),
        NetworkLink(
            local_device="DIST-SW-02",
            local_interface="Gi1/0/1",
            neighbor_device_id="ACCESS-SW-03",
            neighbor_ip_address="10.1.2.12",
            neighbor_platform="cisco WS-C2960-24TC", 
            neighbor_interface="Gi0/24",
            capabilities="Switch IGMP",
            holdtime=120,
            depth=1,
            collection_timestamp=datetime.now(),
            status="success"
        ),
        # Add some failed links to test filtering
        NetworkLink(
            local_device="BORO-CORE-A",
            local_interface="Gi1/0/3",
            neighbor_device_id="FAILED-DEVICE",
            neighbor_ip_address="10.1.1.99",
            neighbor_platform="",
            neighbor_interface="",
            capabilities="",
            holdtime=0,
            depth=0,
            collection_timestamp=datetime.now(),
            status="auth_failed"
        ),
    ]
    
    return test_links

def debug_visio_data_processing():
    """Debug the Visio data processing pipeline."""
    
    print("Debugging Visio Data Processing Pipeline")
    print("=" * 60)
    
    # Create test data
    test_links = create_test_links()
    print(f"Created {len(test_links)} test network links:")
    
    for i, link in enumerate(test_links, 1):
        print(f"  {i}. {link.local_device} -> {link.neighbor_device_id} (status: {link.status})")
    
    print()
    
    # Create Visio exporter
    output_dir = "./debug_visio_output"
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        visio_exporter = VisioExporter(output_dir)
        print("✓ VisioExporter created successfully")
        
        # Step 1: Check filtering
        print("\n1. Testing device filtering...")
        filtered_links = visio_exporter._filter_excluded_devices(test_links)
        print(f"   Original links: {len(test_links)}")
        print(f"   Filtered links: {len(filtered_links)}")
        
        if len(filtered_links) != len(test_links):
            print("   Some links were filtered out:")
            for link in test_links:
                if link not in filtered_links:
                    print(f"     - Filtered: {link.local_device} -> {link.neighbor_device_id}")
        
        # Step 2: Check network graph building
        print("\n2. Testing network graph building...")
        network_graph = visio_exporter._build_network_graph(filtered_links)
        print(f"   Devices in graph: {len(network_graph.devices)}")
        print(f"   Connections in graph: {len(network_graph.connections)}")
        
        print("   Devices:")
        for device_name, device_node in network_graph.devices.items():
            print(f"     - {device_name} (depth: {device_node.depth}, type: {device_node.device_type.value})")
        
        print("   Connections:")
        for conn in network_graph.connections:
            print(f"     - {conn.local_device} <-> {conn.remote_device} ({len(conn.interface_pairs)} interfaces)")
        
        # Step 3: Check layout calculation
        print("\n3. Testing layout calculation...")
        layout = visio_exporter._calculate_hierarchical_layout(network_graph)
        print(f"   Layout positions calculated: {len(layout)}")
        
        for device_name, position in layout.items():
            print(f"     - {device_name}: x={position.x:.1f}, y={position.y:.1f}, layer={position.layer}")
        
        # Step 4: Try full export
        print("\n4. Testing full Visio export...")
        seed_device = "BORO-CORE-A"
        visio_file = visio_exporter.export_topology(test_links, seed_device)
        
        if visio_file and os.path.exists(visio_file):
            file_size = os.path.getsize(visio_file)
            print(f"   ✓ Visio file created: {visio_file}")
            print(f"   ✓ File size: {file_size:,} bytes")
            return True
        else:
            print("   ✗ Visio file was not created")
            return False
            
    except Exception as e:
        print(f"✗ Error during debugging: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = debug_visio_data_processing()
    if success:
        print("\n✓ Debugging completed successfully!")
        print("Check the debug output above to identify any data processing issues.")
    else:
        print("\n✗ Debugging failed!")
        print("There are issues in the Visio data processing pipeline.")
    
    sys.exit(0 if success else 1)