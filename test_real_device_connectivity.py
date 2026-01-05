#!/usr/bin/env python3
"""
Test real device connectivity to boro-core-a

This test verifies that we can connect to the real device and execute basic commands.
"""

import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from cdp_walker.network.network_walker import NetworkWalker
from cdp_walker.config.config_manager import ConfigManager
from cdp_walker.auth.auth_manager import AuthManager

def test_real_device_connectivity():
    """Test connectivity to boro-core-a using real credentials."""
    
    # Load configuration
    config_manager = ConfigManager('test_creds.ini')
    config = config_manager.load_config()
    
    # Load credentials
    auth_manager = AuthManager(config_manager)
    username, password = auth_manager.collect_credentials()
    
    print(f"Testing connectivity to boro-core-a...")
    print(f"Username: {username}")
    
    # Create a mock args object for SSH params
    class MockArgs:
        def __init__(self):
            self.key = None
            self.strict_hostkey_check = False
    
    mock_args = MockArgs()
    auth_params = auth_manager.setup_ssh_params(mock_args)
    
    print(f"Auth params: {list(auth_params.keys())}")
    
    # Create network walker
    walker = NetworkWalker(
        max_depth=1, 
        concurrency=1, 
        auth_params=auth_params,
        exclude_platforms="", 
        exclude_capabilities=""
    )
    
    try:
        # Test discovery with real device
        links = walker.discover_topology('boro-core-a', 'auto')
        
        print(f"Discovery completed successfully!")
        print(f"Found {len(links)} links")
        print(f"Visited devices: {walker.visited_devices}")
        
        # Print some details about discovered links
        for i, link in enumerate(links[:3]):  # Show first 3 links
            print(f"Link {i+1}: {link.local_device} -> {link.neighbor_device_id}")
            
        return True
        
    except Exception as e:
        print(f"Discovery failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_real_device_connectivity()
    if success:
        print("✅ Real device connectivity test PASSED")
    else:
        print("❌ Real device connectivity test FAILED")