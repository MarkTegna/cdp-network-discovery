#!/usr/bin/env python3
"""
Test the executable with mock device to verify Visio generation.
"""

import subprocess
import sys
import os
import time

def test_executable_visio():
    """Test the executable with a non-existent device to see if it handles Visio generation."""
    
    print("Testing executable Visio generation...")
    print("=" * 50)
    
    # Test with a non-existent device - this should fail at connection but show us the flow
    cmd = [
        "./dist/cdp_walk.exe",
        "--seed-host", "192.168.999.999",  # Non-existent IP
        "--max-depth", "1",
        "--generate-visio",
        "--output-dir", "./test_executable_output"
    ]
    
    print(f"Running command: {' '.join(cmd)}")
    print()
    
    try:
        # Create output directory
        os.makedirs("./test_executable_output", exist_ok=True)
        
        # Run the command with timeout
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,  # 30 second timeout
            input="\n\n"  # Provide empty username/password to fail quickly
        )
        
        print("STDOUT:")
        print(result.stdout)
        print("\nSTDERR:")
        print(result.stderr)
        print(f"\nReturn code: {result.returncode}")
        
        # Check if the executable recognized the --generate-visio flag
        if "--generate-visio" in result.stdout or "Visio" in result.stdout:
            print("✓ Executable recognizes Visio generation flag")
        else:
            print("✗ Executable does not seem to recognize Visio generation")
        
        return True
        
    except subprocess.TimeoutExpired:
        print("✗ Command timed out (this might be expected for connection attempts)")
        return False
    except Exception as e:
        print(f"✗ Error running executable: {e}")
        return False

if __name__ == "__main__":
    success = test_executable_visio()
    print("\nTest completed.")
    sys.exit(0 if success else 1)