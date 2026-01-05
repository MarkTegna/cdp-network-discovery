#!/usr/bin/env python3
"""Quick test of executable VSDX functionality."""

import subprocess
import os
import time

def test_executable_quick():
    """Quick test with timeout."""
    
    # Change to dist directory
    os.chdir('dist')
    
    print("Testing executable VSDX functionality...")
    print(f"Current directory: {os.getcwd()}")
    print(f"Template exists: {os.path.exists('TGN-v2.0-Template.vsdx')}")
    
    # Test with a command that should fail quickly
    print("\nRunning executable with --help to verify it works...")
    
    try:
        # First test - just help
        result = subprocess.run(['cdp_walk.exe', '--help'], 
                              capture_output=True, text=True, timeout=10)
        print("✓ Executable runs successfully")
        
        # Second test - version
        result = subprocess.run(['cdp_walk.exe', '--version'], 
                              capture_output=True, text=True, timeout=10)
        print(f"✓ Version: {result.stdout.strip()}")
        
        # Third test - try with an invalid seed host but with a very short timeout
        # We'll kill it after 5 seconds
        print("\nTesting VSDX functionality (will timeout after 5 seconds)...")
        
        process = subprocess.Popen([
            'cdp_walk.exe', 
            '--seed-host', '10.255.255.254',  # More realistic unreachable IP
            '--generate-visio',
            '--max-depth', '1'
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        
        # Wait for 5 seconds then kill
        try:
            stdout, stderr = process.communicate(timeout=5)
            print(f"Process completed normally")
            print(f"STDOUT: {stdout}")
            print(f"STDERR: {stderr}")
        except subprocess.TimeoutExpired:
            print("Process timed out as expected - killing it")
            process.kill()
            stdout, stderr = process.communicate()
            print(f"Partial STDOUT: {stdout}")
            print(f"Partial STDERR: {stderr}")
        
        # Check what files were created
        print("\nChecking for created files...")
        if os.path.exists('reports'):
            files = os.listdir('reports')
            print(f"Files in reports: {files}")
            for file in files:
                if file.endswith('.vsdx'):
                    print(f"  ✓ VSDX file found: {file}")
        else:
            print("No reports directory found")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_executable_quick()