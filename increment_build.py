#!/usr/bin/env python3
"""
Build increment script for CDP Network Discovery Tool.

This script increments the patch version (third digit) following the steering
document requirement to increment the third digit for every successful build.

Author: Mark Oldham
"""

import sys
import os
from pathlib import Path

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cdp_walker.version import increment_patch_version, get_version_info, print_version_info


def main():
    """Main entry point for the build increment script."""
    
    print("CDP Network Discovery Tool - Build Increment")
    print("=" * 50)
    
    # Show current version
    print("Current version:")
    print_version_info()
    print()
    
    # Increment patch version (third digit) as per steering document
    try:
        print("Incrementing patch version (third digit)...")
        new_version = increment_patch_version()
        print(f"Patch version incremented successfully to: {new_version}")
        print()
        
        # Show new version
        print("New version:")
        print_version_info()
        
        return 0
        
    except Exception as e:
        print(f"Error incrementing patch version: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())