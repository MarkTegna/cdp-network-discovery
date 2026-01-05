#!/usr/bin/env python3
"""Direct test of VSDX creation method."""

import sys
import os
import logging
sys.path.insert(0, '.')

from cdp_walker.export.visio_exporter import VisioExporter
from cdp_walker.network.network_walker import NetworkLink
from datetime import datetime

# Set up logging to see what's happening
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s - %(message)s')

def test_vsdx_creation():
    """Test the VSDX creation directly."""
    print("Testing VSDX creation directly...")
    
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
        )
    ]
    
    # Create VisioExporter
    exporter = VisioExporter(output_dir="./test_reports")
    
    # Check the conditions manually
    from cdp_walker.export.visio_exporter import VSDX_AVAILABLE
    print(f"VSDX_AVAILABLE: {VSDX_AVAILABLE}")
    print(f"Template path: {exporter.template_path}")
    print(f"Template exists: {os.path.exists(exporter.template_path) if exporter.template_path else False}")
    
    # Try to call the _create_vsdx_diagram method directly
    if exporter.template_path and os.path.exists(exporter.template_path):
        print("Calling _create_vsdx_diagram directly...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        filename = f"cdp_topology_test_{timestamp}.vsdx"
        output_path = os.path.join("./test_reports", filename)
        
        # Ensure output directory exists
        os.makedirs("./test_reports", exist_ok=True)
        
        try:
            result = exporter._create_vsdx_diagram(output_path, links, "test-device")
            print(f"_create_vsdx_diagram returned: {result}")
            
            if result and os.path.exists(result):
                print(f"SUCCESS: VSDX file created at {result}")
                return True
            else:
                print("FAILED: _create_vsdx_diagram returned None or file doesn't exist")
                return False
                
        except Exception as e:
            print(f"ERROR in _create_vsdx_diagram: {e}")
            import traceback
            traceback.print_exc()
            return False
    else:
        print("Template not available for direct test")
        return False

if __name__ == "__main__":
    success = test_vsdx_creation()
    print(f"Test result: {'PASSED' if success else 'FAILED'}")