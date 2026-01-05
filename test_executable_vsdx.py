#!/usr/bin/env python3
"""Test the executable's VSDX functionality."""

import subprocess
import os
import sys

def test_executable_vsdx():
    """Test if the executable can create VSDX files."""
    
    # Change to dist directory
    os.chdir('dist')
    
    print("Testing executable VSDX functionality...")
    print(f"Current directory: {os.getcwd()}")
    print(f"Template exists: {os.path.exists('TGN-v2.0-Template.vsdx')}")
    
    # Create a simple test to see what the executable does
    # We'll use a fake seed host that will fail quickly but still trigger the Visio export logic
    
    print("\nRunning executable with --generate-visio flag...")
    print("Command: cdp_walk.exe --seed-host 192.168.1.999 --generate-visio --max-depth 1")
    
    try:
        result = subprocess.run([
            'cdp_walk.exe', 
            '--seed-host', '192.168.1.999',  # Non-existent host
            '--generate-visio',
            '--max-depth', '1'
        ], capture_output=True, text=True, timeout=30)
        
        print(f"\nReturn code: {result.returncode}")
        print(f"\nSTDOUT:\n{result.stdout}")
        print(f"\nSTDERR:\n{result.stderr}")
        
        # Check what files were created
        print("\nFiles in reports directory:")
        if os.path.exists('reports'):
            for file in os.listdir('reports'):
                print(f"  - {file}")
                if file.endswith('.vsdx'):
                    print("    ✓ VSDX file found!")
        else:
            print("  No reports directory found")
            
    except subprocess.TimeoutExpired:
        print("Command timed out")
    except Exception as e:
        print(f"Error running command: {e}")

if __name__ == "__main__":
    test_executable_vsdx()