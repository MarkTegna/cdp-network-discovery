#!/usr/bin/env python3
"""
Test Device Inventory Collection

This script tests device inventory collection with the improved timeout handling.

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

def test_inventory_collection(device_ip: str):
    """Test device inventory collection with improved timeouts."""
    print(f"Testing device inventory collection for: {device_ip}")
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
        
        # Get hostname
        hostname = device_ip  # Simple fallback
        
        # Test device inventory collection
        print("\nTesting device inventory collection...")
        inventory = network_walker._collect_device_inventory(connection, hostname, device_ip, 0)
        
        if inventory:
            print(f"Successfully collected device inventory:")
            print(f"  Hostname: {inventory.hostname}")
            print(f"  IP Address: {inventory.ip_address}")
            print(f"  Platform: {inventory.platform}")
            print(f"  Serial Number: {inventory.serial_number}")
            print(f"  Software Version: {inventory.software_version}")
            print(f"  Uptime: {inventory.uptime}")
            print(f"  Status: {inventory.status}")
        else:
            print("Device inventory collection failed")
        
        # Test individual commands
        print("\nTesting individual inventory commands...")
        
        commands_to_test = [
            ("show version", 20),
            ("show version | include uptime", 10),
            ("show version | include Uptime", 10)
        ]
        
        for command, timeout in commands_to_test:
            print(f"\nTesting: {command} (timeout: {timeout}s)")
            try:
                output = network_walker.ssh_manager.execute_command(connection, command, timeout=timeout)
                if output:
                    print(f"  ✓ Success - Output length: {len(output)} characters")
                    print(f"  First 100 chars: {output[:100].replace(chr(10), ' ').replace(chr(13), ' ')}")
                else:
                    print(f"  ✗ Failed - No output received")
            except Exception as e:
                print(f"  ✗ Failed - Exception: {e}")
        
        # Disconnect
        network_walker.ssh_manager.disconnect(connection)
        print(f"\nDisconnected from {device_ip}")
        
    except Exception as e:
        print(f"Error during testing: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Main function."""
    if len(sys.argv) != 2:
        print("Usage: python test_inventory_collection.py <device_ip_or_hostname>")
        print("Example: python test_inventory_collection.py BORO-IDF-SW04")
        sys.exit(1)
    
    device_ip = sys.argv[1]
    test_inventory_collection(device_ip)


if __name__ == "__main__":
    main()