#!/usr/bin/env python3
"""
Test CDP Collection Only

This script tests just the CDP collection without device inventory to isolate the issue.

Author: Mark Oldham
Version: 1.0.0
"""

import sys
import logging
from cdp_walker.network.network_walker import NetworkWalker
from cdp_walker.auth.auth_manager import AuthManager
from cdp_walker.config.config_manager import ConfigManager

# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def test_cdp_only(device_ip: str):
    """Test only CDP collection without device inventory."""
    print(f"Testing CDP collection only for: {device_ip}")
    print("=" * 60)
    
    try:
        # Initialize components
        config_manager = ConfigManager()
        auth_manager = AuthManager(config_manager)
        
        # Collect credentials
        print("Collecting credentials...")
        username, password = auth_manager.collect_credentials()
        
        # Create a simple args object for SSH params
        class Args:
            def __init__(self):
                self.key = None
                self.strict_hostkey_check = False
        
        args = Args()
        auth_params = auth_manager.setup_ssh_params(args)
        auth_params['username'] = username
        auth_params['password'] = password
        
        # Initialize network walker
        network_walker = NetworkWalker(max_depth=1,
            concurrency=1,
            dns_lookup=False,
            auth_params=auth_params
        ,
                              exclude_platforms="", exclude_capabilities="")
        
        # Create a device info object
        from cdp_walker.network.network_walker import DeviceInfo
        device = DeviceInfo(
            ip_address=device_ip,
            hostname=device_ip,
            depth=0,
            platform='auto'
        )
        
        print(f"Connecting to {device_ip}...")
        
        # Connect to device
        connection = network_walker.ssh_manager.connect_device(
            host=device_ip,
            platform='auto',
            auth_params=auth_params
        )
        
        if not connection:
            print(f"Failed to connect to {device_ip}")
            return
        
        print(f"Successfully connected to {device_ip}")
        
        # Get actual hostname
        try:
            hostname_output = network_walker.ssh_manager.execute_command(connection, "show running-config | include hostname")
            if hostname_output and "hostname" in hostname_output:
                hostname = hostname_output.split("hostname")[-1].strip()
                print(f"Detected hostname: {hostname}")
            else:
                hostname = device_ip
                print(f"Using IP as hostname: {hostname}")
        except Exception as e:
            hostname = device_ip
            print(f"Failed to get hostname, using IP: {e}")
        
        # Test CDP collection directly
        print("\nTesting CDP collection...")
        neighbors = network_walker._collect_cdp_neighbors(connection, hostname, device_ip)
        
        if neighbors:
            print(f"Successfully collected {len(neighbors)} CDP neighbors:")
            for i, neighbor in enumerate(neighbors, 1):
                print(f"  {i}. Device ID: {neighbor.device_id}")
                print(f"     IP Address: {neighbor.ip_address}")
                print(f"     Platform: {neighbor.platform}")
                print(f"     Local Interface: {neighbor.local_interface}")
                print(f"     Remote Interface: {neighbor.remote_interface}")
                print()
        else:
            print("No CDP neighbors found or collection failed")
        
        # Disconnect
        network_walker.ssh_manager.disconnect(connection)
        print(f"Disconnected from {device_ip}")
        
    except Exception as e:
        print(f"Error during testing: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Main function."""
    if len(sys.argv) != 2:
        print("Usage: python test_cdp_only.py <device_ip_or_hostname>")
        print("Example: python test_cdp_only.py BORO-IDF-SW04")
        sys.exit(1)
    
    device_ip = sys.argv[1]
    test_cdp_only(device_ip)


if __name__ == "__main__":
    main()