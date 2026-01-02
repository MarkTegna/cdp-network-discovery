#!/usr/bin/env python3
"""
Debug CDP Parsing Script

This script helps debug CDP parsing issues by testing the parser with sample output.

Author: Mark Oldham
Version: 1.0.0
"""

import sys
import logging
from cdp_walker.parser.cdp_parser import CDPParser
from cdp_walker.network.ssh_manager import SSHManager
from cdp_walker.auth.auth_manager import AuthManager
from cdp_walker.config.config_manager import ConfigManager

# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def test_cdp_parsing_with_device(device_ip: str):
    """Test CDP parsing by connecting to a real device."""
    print(f"Testing CDP parsing with device: {device_ip}")
    print("=" * 60)
    
    try:
        # Initialize components
        config_manager = ConfigManager()
        auth_manager = AuthManager(config_manager)
        ssh_manager = SSHManager()
        cdp_parser = CDPParser()
        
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
        
        # Connect to device
        print(f"Connecting to {device_ip}...")
        connection = ssh_manager.connect_device(
            host=device_ip,
            platform='auto',  # Auto-detect platform
            auth_params=auth_params
        )
        
        if not connection:
            print(f"Failed to connect to {device_ip}")
            return
        
        print(f"Successfully connected to {device_ip}")
        
        # Test CDP neighbors detail command
        print("\n1. Testing 'show cdp neighbors detail' command...")
        try:
            cdp_detail_output = ssh_manager.execute_command(connection, "show cdp neighbors detail")
            print(f"Command output length: {len(cdp_detail_output) if cdp_detail_output else 0} characters")
            
            if cdp_detail_output:
                print("Raw CDP output (first 500 chars):")
                print("-" * 40)
                print(cdp_detail_output[:500])
                print("-" * 40)
                
                # Parse the output
                neighbors = cdp_parser.parse_cdp_detail(cdp_detail_output, device_ip)
                print(f"\nParsed {len(neighbors)} neighbors:")
                
                for i, neighbor in enumerate(neighbors, 1):
                    print(f"  {i}. Device ID: {neighbor.device_id}")
                    print(f"     IP Address: {neighbor.ip_address}")
                    print(f"     Platform: {neighbor.platform}")
                    print(f"     Local Interface: {neighbor.local_interface}")
                    print(f"     Remote Interface: {neighbor.remote_interface}")
                    print(f"     Capabilities: {neighbor.capabilities}")
                    print(f"     Hold Time: {neighbor.holdtime}")
                    print()
            else:
                print("No output received from 'show cdp neighbors detail'")
                
        except Exception as e:
            print(f"Error executing 'show cdp neighbors detail': {e}")
        
        # Test fallback command
        print("\n2. Testing 'show cdp entry *' command...")
        try:
            cdp_entry_output = ssh_manager.execute_command(connection, "show cdp entry *")
            print(f"Command output length: {len(cdp_entry_output) if cdp_entry_output else 0} characters")
            
            if cdp_entry_output:
                print("Raw CDP entry output (first 500 chars):")
                print("-" * 40)
                print(cdp_entry_output[:500])
                print("-" * 40)
                
                # Parse the output
                neighbors = cdp_parser.parse_cdp_detail(cdp_entry_output, device_ip)
                print(f"\nParsed {len(neighbors)} neighbors from entry command:")
                
                for i, neighbor in enumerate(neighbors, 1):
                    print(f"  {i}. Device ID: {neighbor.device_id}")
                    print(f"     IP Address: {neighbor.ip_address}")
                    print(f"     Platform: {neighbor.platform}")
                    print()
            else:
                print("No output received from 'show cdp entry *'")
                
        except Exception as e:
            print(f"Error executing 'show cdp entry *': {e}")
        
        # Test basic CDP neighbors command
        print("\n3. Testing 'show cdp neighbors' command...")
        try:
            cdp_neighbors_output = ssh_manager.execute_command(connection, "show cdp neighbors")
            print(f"Command output length: {len(cdp_neighbors_output) if cdp_neighbors_output else 0} characters")
            
            if cdp_neighbors_output:
                print("Raw CDP neighbors output:")
                print("-" * 40)
                print(cdp_neighbors_output)
                print("-" * 40)
            else:
                print("No output received from 'show cdp neighbors'")
                
        except Exception as e:
            print(f"Error executing 'show cdp neighbors': {e}")
        
        # Disconnect
        ssh_manager.disconnect(connection)
        print(f"\nDisconnected from {device_ip}")
        
    except Exception as e:
        print(f"Error during testing: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Main function."""
    if len(sys.argv) != 2:
        print("Usage: python debug_cdp_parsing.py <device_ip_or_hostname>")
        print("Example: python debug_cdp_parsing.py BORO-IDF-SW04")
        sys.exit(1)
    
    device_ip = sys.argv[1]
    test_cdp_parsing_with_device(device_ip)


if __name__ == "__main__":
    main()