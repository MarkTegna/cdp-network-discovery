"""
Version management for CDP Network Discovery Tool.

This module provides centralized version information and build management
for the CDP Walker application following semantic versioning standards.

Author: Mark Oldham
"""

import os
import re
from datetime import datetime
from pathlib import Path


# Version information following semantic versioning (MAJOR.MINOR.PATCH)
__version__ = "2.3.1"
__author__ = "Mark Oldham"
__compile_date__ = "2026-01-02"
__build_number__ = 2


def get_version() -> str:
    """Get the current version string.
    
    Returns:
        Version string in format "MAJOR.MINOR.PATCH"
    """
    return __version__


def get_version_info() -> dict:
    """Get complete version information as a dictionary.
    
    Returns:
        Dictionary containing all version information
    """
    return {
        "version": __version__,
        "author": __author__,
        "compile_date": __compile_date__,
        "build_number": __build_number__,
        "build_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


def increment_patch_version() -> str:
    """Increment the patch version (third digit) and update the version file.
    
    This function follows the steering document requirement to increment
    the third digit for every successful build.
    
    Returns:
        New version string after increment
        
    Raises:
        Exception: If version file cannot be updated
    """
    global __version__, __build_number__
    
    # Parse current version
    version_parts = __version__.split('.')
    if len(version_parts) != 3:
        raise ValueError(f"Invalid version format: {__version__}")
    
    try:
        major = int(version_parts[0])
        minor = int(version_parts[1])
        patch = int(version_parts[2])
    except ValueError:
        raise ValueError(f"Invalid version format: {__version__}")
    
    # Increment patch version (third digit) and build number
    new_patch = patch + 1
    new_build_number = __build_number__ + 1
    new_version = f"{major}.{minor}.{new_patch}"
    
    # Update the version file
    _update_version_file(new_version, new_build_number)
    
    # Update the global variables
    __version__ = new_version
    __build_number__ = new_build_number
    
    return new_version


def increment_build_number() -> int:
    """Increment the build number without changing the version.
    
    Returns:
        New build number after increment
        
    Raises:
        Exception: If version file cannot be updated
    """
    global __build_number__
    
    # Increment build number
    new_build_number = __build_number__ + 1
    
    # Update the version file
    _update_version_file(__version__, new_build_number)
    
    # Update the global variable
    __build_number__ = new_build_number
    
    return new_build_number


def update_version(major: int = None, minor: int = None, patch: int = None) -> str:
    """Update the version number manually.
    
    Args:
        major: New major version number (optional)
        minor: New minor version number (optional)  
        patch: New patch version number (optional)
        
    Returns:
        New version string after update
        
    Note:
        When major is incremented, minor and patch are reset to 0
        When minor is incremented, patch is reset to 0
        Build number is reset to 1 when version changes
    """
    global __version__, __build_number__
    
    # Parse current version
    version_parts = __version__.split('.')
    current_major = int(version_parts[0])
    current_minor = int(version_parts[1])
    current_patch = int(version_parts[2])
    
    # Update version parts with reset logic
    if major is not None:
        new_major = major
        new_minor = 0  # Reset minor when major changes
        new_patch = 0  # Reset patch when major changes
        new_build_number = 1  # Reset build number when version changes
    elif minor is not None:
        new_major = current_major
        new_minor = minor
        new_patch = 0  # Reset patch when minor changes
        new_build_number = 1  # Reset build number when version changes
    elif patch is not None:
        new_major = current_major
        new_minor = current_minor
        new_patch = patch
        new_build_number = 1  # Reset build number when version changes
    else:
        raise ValueError("At least one version component must be specified")
    
    # Create new version string
    new_version = f"{new_major}.{new_minor}.{new_patch}"
    
    # Update the version file
    _update_version_file(new_version, new_build_number)
    
    # Update the global variables
    __version__ = new_version
    __build_number__ = new_build_number
    
    return new_version


def _update_version_file(new_version: str, new_build_number: int = None) -> None:
    """Update the version number and optionally build number in the version file.
    
    Args:
        new_version: New version string to write
        new_build_number: New build number to write (optional)
        
    Raises:
        Exception: If file cannot be updated
    """
    # Get the path to this file
    version_file = Path(__file__)
    
    try:
        # Read the current file content
        with open(version_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # Find and replace the version and build number lines
        updated_lines = []
        version_updated = False
        build_number_updated = False
        
        for line in lines:
            # Look for the actual version definition line (not in comments or strings)
            if line.strip().startswith('__version__ = "') and not line.strip().startswith('#'):
                # Extract the current version and replace it
                updated_line = re.sub(r'^(\s*)__version__ = "[^"]*"', 
                                    rf'\1__version__ = "{new_version}"', line)
                updated_lines.append(updated_line)
                version_updated = True
            elif new_build_number is not None and line.strip().startswith('__build_number__ = ') and not line.strip().startswith('#'):
                # Extract the current build number and replace it
                updated_line = re.sub(r'^(\s*)__build_number__ = \d+', 
                                    rf'\1__build_number__ = {new_build_number}', line)
                updated_lines.append(updated_line)
                build_number_updated = True
            else:
                updated_lines.append(line)
        
        if not version_updated:
            raise Exception("Could not find version definition line to update")
        
        if new_build_number is not None and not build_number_updated:
            raise Exception("Could not find build number definition line to update")
        
        # Write the updated content back to the file
        with open(version_file, 'w', encoding='utf-8') as f:
            f.writelines(updated_lines)
            
    except Exception as e:
        raise Exception(f"Failed to update version file: {e}")


def validate_version_format(version: str) -> bool:
    """Validate that version string follows MAJOR.MINOR.PATCH format.
    
    Args:
        version: Version string to validate
        
    Returns:
        True if valid, False otherwise
    """
    try:
        parts = version.split('.')
        if len(parts) != 3:
            return False
        
        # Check that all parts are non-negative integers
        for part in parts:
            if not part.isdigit() or int(part) < 0:
                return False
        
        return True
    except:
        return False


def print_version_info() -> None:
    """Print version information to console."""
    info = get_version_info()
    print(f"CDP Network Discovery Tool v{info['version']}")
    print(f"Author: {info['author']}")
    print(f"Compile Date: {info['compile_date']}")
    print(f"Build Date: {info['build_date']}")


if __name__ == "__main__":
    # When run directly, print version information
    print_version_info()