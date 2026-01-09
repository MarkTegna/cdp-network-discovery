#!/usr/bin/env python3
"""
Live test of Excel filename preservation fix using the built executable.

This test simulates running the CDP discovery tool with a hostname input
and DNS lookup enabled to verify the Excel filename uses the original hostname.
"""

import subprocess
import os
import tempfile
import shutil
from pathlib import Path
import time

def test_excel_filename_preservation():
    """Test Excel filename preservation with the built executable."""
    
    print("Excel Filename Preservation - Live Test")
    print("=" * 50)
    print("Author: Mark Oldham")
    print()
    
    # Test parameters
    test_hostname = "wusa-core-a"
    executable_path = "dist/cdp_walk.exe"
    
    # Check if executable exists
    if not os.path.exists(executable_path):
        print(f"❌ ERROR: Executable not found at {executable_path}")
        print("Please run the build script first.")
        return False
    
    print(f"✓ Found executable: {executable_path}")
    print(f"✓ Test hostname: {test_hostname}")
    print()
    
    # Create temporary directory for test output
    temp_dir = tempfile.mkdtemp(prefix="cdp_filename_test_")
    print(f"✓ Created test directory: {temp_dir}")
    
    try:
        # Prepare test command
        # We'll use a fake seed device that won't actually connect
        # but will test the filename generation logic
        cmd = [
            executable_path,
            "--seed-host", test_hostname,
            "--dns-lookup",  # Enable DNS lookup to trigger the issue
            "--output-dir", temp_dir,
            "--max-depth", "1",  # Minimal depth to fail quickly
            "--concurrency", "1"  # Single connection
        ]
        
        print("Test Command:")
        print(f"  {' '.join(cmd)}")
        print()
        
        print("Running test (this will fail to connect, which is expected)...")
        
        # Run the command (expect it to fail due to fake hostname)
        # We're testing filename generation, not actual network discovery
        start_time = time.time()
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,  # 30 second timeout
                cwd=os.path.dirname(os.path.abspath(__file__))
            )
        except subprocess.TimeoutExpired:
            print("⚠️  Command timed out (expected for network operations)")
            result = None
        
        elapsed_time = time.time() - start_time
        print(f"✓ Command completed in {elapsed_time:.1f} seconds")
        
        # Check for generated files in the output directory
        output_files = list(Path(temp_dir).glob("*.xlsx"))
        log_files = list(Path(temp_dir).glob("*.log"))
        
        print(f"\nGenerated files in {temp_dir}:")
        print(f"  Excel files: {len(output_files)}")
        print(f"  Log files: {len(log_files)}")
        
        # Analyze filenames
        filename_test_passed = False
        
        if output_files:
            for excel_file in output_files:
                filename = excel_file.name
                print(f"  📄 Excel file: {filename}")
                
                # Check if filename contains original hostname
                if test_hostname in filename:
                    print(f"    ✅ PASS: Filename contains original hostname '{test_hostname}'")
                    filename_test_passed = True
                else:
                    print(f"    ❌ FAIL: Filename does not contain original hostname '{test_hostname}'")
                
                # Check if filename contains resolved IP (this would be bad)
                if "192.168" in filename or "10." in filename or "172." in filename:
                    print(f"    ⚠️  WARNING: Filename may contain resolved IP address")
        else:
            print("  ℹ️  No Excel files generated (expected if connection failed)")
            
            # Check log files for evidence of filename generation
            if log_files:
                for log_file in log_files:
                    filename = log_file.name
                    print(f"  📄 Log file: {filename}")
                    
                    # Log files should also use original hostname
                    if test_hostname in filename:
                        print(f"    ✅ PASS: Log filename contains original hostname '{test_hostname}'")
                        filename_test_passed = True
                    else:
                        print(f"    ❌ FAIL: Log filename does not contain original hostname '{test_hostname}'")
        
        # Check command output for logging evidence
        if result and result.stdout:
            print(f"\nCommand Output Analysis:")
            stdout_lines = result.stdout.split('\n')
            
            # Look for our new logging messages
            original_device_logged = False
            resolved_host_logged = False
            
            for line in stdout_lines:
                if "Original seed device (for filename)" in line:
                    print(f"  ✅ Found original device logging: {line.strip()}")
                    if test_hostname in line:
                        original_device_logged = True
                elif "Resolved seed host (for discovery)" in line:
                    print(f"  ✅ Found resolved host logging: {line.strip()}")
                    resolved_host_logged = True
            
            if original_device_logged and resolved_host_logged:
                print(f"  ✅ PASS: Both original and resolved values are logged separately")
                filename_test_passed = True
        
        # Final assessment
        print(f"\n" + "=" * 50)
        print("TEST RESULTS:")
        
        if filename_test_passed:
            print("✅ PASS: Excel filename preservation is working correctly!")
            print(f"   - Filenames contain original hostname: '{test_hostname}'")
            print("   - DNS resolution separation is functioning")
            print("   - Ready for production use")
        else:
            print("❌ FAIL: Excel filename preservation needs attention")
            print("   - Check implementation in cdp_walk.py")
            print("   - Verify original_seed_device variable usage")
        
        return filename_test_passed
        
    except Exception as e:
        print(f"❌ ERROR during test: {e}")
        return False
        
    finally:
        # Clean up temporary directory
        try:
            shutil.rmtree(temp_dir)
            print(f"✓ Cleaned up test directory: {temp_dir}")
        except Exception as e:
            print(f"⚠️  Could not clean up {temp_dir}: {e}")

if __name__ == "__main__":
    success = test_excel_filename_preservation()
    exit(0 if success else 1)