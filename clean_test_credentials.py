#!/usr/bin/env python3
"""
Clean Test Credentials Utility

This script removes test credentials from configuration files before distribution.
Run this before creating ZIP files or pushing to GitHub.

Author: Mark Oldham
Version: 1.0.0
"""

import os
import configparser
import glob
from pathlib import Path


def clean_config_file(config_path: str) -> bool:
    """
    Clean test credentials from a single config file.
    
    Args:
        config_path: Path to the config file
        
    Returns:
        True if file was modified, False otherwise
    """
    try:
        config = configparser.ConfigParser()
        config.read(config_path)
        
        modified = False
        
        # Remove testing section entirely if it exists
        if 'testing' in config.sections():
            config.remove_section('testing')
            modified = True
            print(f"  - Removed [testing] section from {config_path}")
        
        # Check for any remaining credential-related keys in other sections
        credential_keys = ['test_username', 'test_password', 'save_test_credentials', 'username', 'password']
        
        for section_name in config.sections():
            section = config[section_name]
            for key in list(section.keys()):
                if key in credential_keys:
                    config.remove_option(section_name, key)
                    modified = True
                    print(f"  - Removed {key} from [{section_name}] in {config_path}")
        
        # Write back if modified
        if modified:
            with open(config_path, 'w') as config_file:
                config.write(config_file)
            print(f"✓ Cleaned {config_path}")
        else:
            print(f"✓ No credentials found in {config_path}")
        
        return modified
        
    except Exception as e:
        print(f"✗ Error cleaning {config_path}: {e}")
        return False


def main():
    """Main function to clean all config files."""
    print("CDP Network Discovery Tool - Test Credential Cleaner")
    print("=" * 60)
    print("Removing test credentials from configuration files...")
    print()
    
    # Find all .ini files in current directory and subdirectories
    ini_files = []
    
    # Common config file patterns
    patterns = [
        "*.ini",
        "**/*.ini",
        "cdp_walker.ini"
    ]
    
    for pattern in patterns:
        ini_files.extend(glob.glob(pattern, recursive=True))
    
    # Remove duplicates and sort
    ini_files = sorted(list(set(ini_files)))
    
    # Exclude test_creds.ini from cleaning (keep it in development directory)
    ini_files = [f for f in ini_files if not f.endswith('test_creds.ini')]
    
    if not ini_files:
        print("No .ini files found to clean.")
        return
    
    print(f"Found {len(ini_files)} configuration files to clean:")
    for ini_file in ini_files:
        print(f"  - {ini_file}")
    
    # Note about excluded files
    excluded_files = [f for f in glob.glob("**/*.ini", recursive=True) if f.endswith('test_creds.ini')]
    if excluded_files:
        print(f"\nExcluded from cleaning (development only):")
        for excluded_file in excluded_files:
            print(f"  - {excluded_file}")
    
    print()
    
    # Clean each file
    total_modified = 0
    for ini_file in ini_files:
        if clean_config_file(ini_file):
            total_modified += 1
    
    print()
    print("=" * 60)
    if total_modified > 0:
        print(f"✓ Cleaned {total_modified} configuration files")
        print("✓ Test credentials removed - safe for distribution")
    else:
        print("✓ No test credentials found - already clean")
    
    print()
    print("IMPORTANT REMINDERS:")
    print("- Always run this script before creating distribution packages")
    print("- Always run this script before pushing to GitHub")
    print("- test_creds.ini is preserved for development use")
    print("- Never distribute files containing real credentials")


if __name__ == "__main__":
    main()