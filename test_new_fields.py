#!/usr/bin/env python3
"""
Test New Device Inventory Fields

This script tests the new device inventory fields parsing logic.

Author: Mark Oldham
"""

from datetime import datetime
from cdp_walker.network.network_walker import DeviceInventory, NetworkWalker

# Sample show version output for testing
sample_version_output = """
Cisco IOS Software, C2960X Software (C2960X-UNIVERSALK9-M), Version 15.2(4)E10, RELEASE SOFTWARE (fc3)
Technical Support: http://www.cisco.com/techsupport
Copyright (c) 1986-2020 by Cisco Systems, Inc.
Compiled Fri 06-Nov-20 05:26 by prod_rel_team

ROM: Bootstrap program is C2960X boot loader
BOOTLDR: C2960X Boot Loader (C2960X-HBOOT-M) Version 15.2(4r)E5, RELEASE SOFTWARE (fc4)

BORO-IDF-SW04 uptime is 2 years, 15 weeks, 3 days, 4 hours, 32 minutes
System returned to ROM by power-on
System restarted at 14:23:45 UTC Wed Oct 12 2022
System image file is "flash:c2960x-universalk9-mz.152-4.E10.bin"
Last reload reason: power-on

This product contains cryptographic features and is subject to United
States and local country laws governing import, export, transfer and
use. Delivery of Cisco cryptographic products does not imply
third-party authority to import, export, distribute or use encryption.
Importers, exporters, distributors and users are responsible for
compliance with U.S. and local country laws. By using this product you
agree to comply with applicable laws and regulations. If you are unable
to comply with U.S. and local laws, return this product immediately.

A summary of U.S. laws governing Cisco cryptographic products may be found at:
http://www.cisco.com/wwl/export/crypto/tool/stqrg.html

If you require further assistance please contact us by sending email to
export@cisco.com.

cisco WS-C2960X-24TS-L (PowerPC405) processor (revision B0) with 131072K bytes of memory.
Processor board ID FCW1932D0LB
Last reset from power-on
1 Virtual Ethernet interface
24 Gigabit Ethernet interfaces
2 Ten Gigabit Ethernet interfaces
The password-recovery mechanism is enabled.

512K bytes of flash-simulated non-volatile configuration memory.
Base ethernet MAC Address       : 70:DB:98:7C:80:00
Motherboard assembly number     : 73-15036-04
Power supply part number        : 341-0327-03
Motherboard serial number       : FCW193200LB
Power supply serial number      : LIT19290Q7G
Model revision number           : B0
Motherboard revision number     : B0
Model number                    : WS-C2960X-24TS-L
System serial number            : FCW1932D0LB
Top Assembly Part Number        : 800-38914-03
Top Assembly Revision Number    : B0
Version ID                      : V03
CLEI Code                       : CMMBD00BRA
Hardware Board Revision Number  : 0x01

Switch Ports Model              SW Version            SW Image                 
------ ----- -----              ----------            ----------               
*    1 26    WS-C2960X-24TS-L   15.2(4)E10            C2960X-UNIVERSALK9-M     

Configuration register is 0xF
"""

def test_new_fields():
    """Test the new device inventory fields."""
    print("Testing new device inventory fields...")
    print("=" * 60)
    
    # Create a mock network walker for testing
    network_walker = NetworkWalker(max_depth=1,
        concurrency=1,
        auth_params={},
        dns_lookup=False
    ,
                              exclude_platforms="", exclude_capabilities="")
    
    # Create initial inventory object
    inventory = DeviceInventory(
        hostname="BORO-IDF-SW04",
        ip_address="192.168.1.100",
        platform="",
        collection_timestamp=datetime.now(),
        depth=0
    )
    
    # Test the parsing logic
    print("Parsing sample show version output...")
    updated_inventory = network_walker._parse_version_info(inventory, sample_version_output)
    
    # Display results
    print("\nExtracted Information:")
    print(f"  Hostname: {updated_inventory.hostname}")
    print(f"  Platform: {updated_inventory.platform}")
    print(f"  Hardware Model: {updated_inventory.hardware_model}")
    print(f"  Serial Number: {updated_inventory.serial_number}")
    print(f"  IOS Version: {updated_inventory.ios_version}")
    print(f"  Software Version: {updated_inventory.software_version}")
    print(f"  Last Reboot Time: {updated_inventory.last_reboot_time}")
    print(f"  System Restart Time: {updated_inventory.system_restart_time}")
    print(f"  Reboot Reason: {updated_inventory.reboot_reason}")
    print(f"  Last Reload Reason: {updated_inventory.last_reload_reason}")
    
    # Verify the new fields are populated
    print("\nField Validation:")
    success_count = 0
    total_fields = 4
    
    if updated_inventory.software_version:
        print(f"  ✓ Software Version: {updated_inventory.software_version}")
        success_count += 1
    else:
        print("  ✗ Software Version: Not extracted")
    
    if updated_inventory.system_restart_time:
        print(f"  ✓ System Restart Time: {updated_inventory.system_restart_time}")
        success_count += 1
    else:
        print("  ✗ System Restart Time: Not extracted")
    
    if updated_inventory.last_reload_reason:
        print(f"  ✓ Last Reload Reason: {updated_inventory.last_reload_reason}")
        success_count += 1
    else:
        print("  ✗ Last Reload Reason: Not extracted")
    
    # Check that existing fields still work
    if updated_inventory.serial_number:
        print(f"  ✓ Serial Number (existing): {updated_inventory.serial_number}")
        success_count += 1
    else:
        print("  ✗ Serial Number (existing): Not extracted")
    
    print(f"\nTest Results: {success_count}/{total_fields} fields successfully extracted")
    
    if success_count == total_fields:
        print("✓ All tests passed!")
        return True
    else:
        print("✗ Some tests failed!")
        return False

if __name__ == "__main__":
    test_new_fields()