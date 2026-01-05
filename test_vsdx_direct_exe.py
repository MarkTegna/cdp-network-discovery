#!/usr/bin/env python3
"""Test VSDX functionality directly with the executable's modules."""

import os
import sys

# Change to dist directory and test
os.chdir('dist')

# Test if we can import the vsdx library from the executable
print("Testing VSDX library availability in executable environment...")

try:
    # Try to run a simple Python command that imports vsdx
    import subprocess
    
    result = subprocess.run([
        'python', '-c', 
        'import sys; sys.path.insert(0, "."); '
        'try: import vsdx; print("✓ vsdx library available"); '
        'except ImportError as e: print(f"✗ vsdx library not available: {e}")'
    ], capture_output=True, text=True, cwd='.')
    
    print(f"Result: {result.stdout.strip()}")
    if result.stderr:
        print(f"Errors: {result.stderr.strip()}")
        
    # Also check if template exists
    print(f"Template file exists: {os.path.exists('TGN-v2.0-Template.vsdx')}")
    
    # Try to test the template with vsdx library
    if os.path.exists('TGN-v2.0-Template.vsdx'):
        result = subprocess.run([
            'python', '-c',
            'import sys; sys.path.insert(0, "."); '
            'try: '
            'from vsdx import VisioFile; '
            'vis = VisioFile("TGN-v2.0-Template.vsdx"); '
            'print(f"✓ Template opens successfully, {len(vis.pages)} pages"); '
            'vis.close_vsdx(); '
            'except Exception as e: print(f"✗ Template test failed: {e}")'
        ], capture_output=True, text=True, cwd='.')
        
        print(f"Template test: {result.stdout.strip()}")
        if result.stderr:
            print(f"Template errors: {result.stderr.strip()}")
    
except Exception as e:
    print(f"Error testing: {e}")

print("\nTo test the actual VSDX creation, you would need to run:")
print("cdp_walk.exe --seed-host <VALID_IP> --generate-visio --max-depth 1")
print("where <VALID_IP> is a reachable Cisco device IP address.")