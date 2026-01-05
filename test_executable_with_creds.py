#!/usr/bin/env python3
"""
Test the executable with credentials to get past authentication.
"""

import subprocess
import sys
import os
import time

def test_executable_with_creds():
    """Test the executable with fake credentials to see Visio processing."""
    
    print("Testing executable with fake credentials...")
    print("=" * 50)
    
    # Test with a non-existent device but provide credentials
    cmd = [
        "./dist/cdp_walk.exe",
        "--seed-host", "192.168.999.999",  # Non-existent IP
        "--max-depth", "1",
        "--generate-visio",
        "--output-dir", "./test_executable_output"
    ]
    
    print(f"Running command: {' '.join(cmd)}")
    print("Will provide fake credentials: admin/admin")
    print()
    
    try:
        # Create output directory
        os.makedirs("./test_executable_output", exist_ok=True)
        
        # Run the command with timeout and provide fake credentials
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,  # 60 second timeout
            input="admin\nadmin\n"  # Provide fake username/password
        )
        
        print("STDOUT:")
        print(result.stdout)
        print("\nSTDERR:")
        print(result.stderr)
        print(f"\nReturn code: {result.returncode}")
        
        # Check for Visio-related messages
        output_text = result.stdout + result.stderr
        if "Visio" in output_text or "VSDX" in output_text or "Microsoft Visio" in output_text:
            print("✓ Executable is processing Visio generation")
        else:
            print("? No explicit Visio messages found (may be expected if connection fails early)")
        
        # Check if it got past credential collection
        if "Credentials collected" in result.stdout:
            print("✓ Executable successfully collected credentials")
        elif "SSH parameters configured" in result.stdout:
            print("✓ Executable got past authentication setup")
        else:
            print("? Executable may have failed before reaching network discovery")
        
        return True
        
    except subprocess.TimeoutExpired:
        print("✗ Command timed out")
        return False
    except Exception as e:
        print(f"✗ Error running executable: {e}")
        return False

if __name__ == "__main__":
    success = test_executable_with_creds()
    print("\nTest completed.")
    sys.exit(0 if success else 1)