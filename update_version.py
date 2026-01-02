#!/usr/bin/env python3
"""
Version management script for CDP Network Discovery Tool.

This script allows updating the major, minor, or patch version numbers
and can be used as part of the release process.

Author: Mark Oldham
"""

import sys
import os
import argparse
from pathlib import Path

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cdp_walker.version import update_version, get_version_info, print_version_info


def main():
    """Main entry point for the version update script."""
    
    parser = argparse.ArgumentParser(
        description='Update version numbers for CDP Network Discovery Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--major',
        type=int,
        help='Set major version number'
    )
    
    parser.add_argument(
        '--minor',
        type=int,
        help='Set minor version number'
    )
    
    parser.add_argument(
        '--patch',
        type=int,
        help='Set patch version number'
    )
    
    parser.add_argument(
        '--show',
        action='store_true',
        help='Show current version information'
    )
    
    args = parser.parse_args()
    
    print("CDP Network Discovery Tool - Version Management")
    print("=" * 50)
    
    # Show current version
    print("Current version:")
    print_version_info()
    print()
    
    # If only showing version, exit
    if args.show:
        return 0
    
    # Check if any version component was specified
    if args.major is None and args.minor is None and args.patch is None:
        print("No version component specified. Use --major, --minor, or --patch.")
        print("Use --show to display current version information.")
        return 1
    
    # Update version
    try:
        print("Updating version...")
        update_version(major=args.major, minor=args.minor, patch=args.patch)
        print("Version updated successfully!")
        print()
        
        # Show new version
        print("New version:")
        print_version_info()
        
        return 0
        
    except Exception as e:
        print(f"Error updating version: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())