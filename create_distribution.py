#!/usr/bin/env python3
"""
Create ZIP distribution package for CDP Network Discovery Tool.

This script packages the executable and supporting files into a ZIP file
with the version number included in the filename.

Author: Mark Oldham
"""

import os
import sys
import zipfile
from pathlib import Path
from datetime import datetime

# Add the project root to the path so we can import version info
sys.path.insert(0, str(Path(__file__).parent))

try:
    from cdp_walker.version import get_version, get_version_info
except ImportError:
    print("Error: Could not import version information from cdp_walker.version")
    print("Make sure the cdp_walker package is available in the current directory.")
    sys.exit(1)


def create_distribution_zip():
    """Create a ZIP distribution package with version number in filename."""
    
    # Get version information
    version = get_version()
    version_info = get_version_info()
    
    print(f"Creating distribution package for CDP Network Discovery Tool v{version}")
    print(f"Build Date: {version_info['build_date']}")
    
    # Define source directory (where the built files are)
    dist_dir = Path("dist")
    
    if not dist_dir.exists():
        print(f"Error: Distribution directory '{dist_dir}' does not exist.")
        print("Please run 'build_exe.bat' first to create the executable.")
        return False
    
    # Check if the main executable exists
    exe_file = dist_dir / "cdp_walk.exe"
    if not exe_file.exists():
        print(f"Error: Executable '{exe_file}' does not exist.")
        print("Please run 'build_exe.bat' first to create the executable.")
        return False
    
    # Create ZIP filename with version number and place in releases directory
    releases_dir = Path("releases")
    releases_dir.mkdir(exist_ok=True)
    zip_filename = f"cdp_network_discovery_v{version}.zip"
    zip_path = releases_dir / zip_filename
    
    # Remove existing ZIP file if it exists
    if zip_path.exists():
        print(f"Removing existing ZIP file: {zip_path}")
        zip_path.unlink()
    
    # Files to include in the distribution
    distribution_files = [
        "cdp_walk.exe",           # Main executable
        "README.md",              # Documentation
        "requirements.txt",       # Python dependencies (for reference)
        "cdp_walker_sample.ini",  # Sample configuration file
    ]
    
    # Optional files to include if they exist
    optional_files = [
        "cdp_walker.ini",         # Default configuration (if exists)
        "test_config.ini",        # Test configuration (if exists)
    ]
    
    try:
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            print(f"\nCreating ZIP file: {zip_path}")
            
            # Add required distribution files
            for filename in distribution_files:
                file_path = dist_dir / filename
                if file_path.exists():
                    print(f"  Adding: {filename}")
                    zipf.write(file_path, filename)
                else:
                    print(f"  Warning: Required file '{filename}' not found in dist directory")
            
            # Add optional files if they exist
            for filename in optional_files:
                file_path = dist_dir / filename
                if file_path.exists():
                    print(f"  Adding: {filename}")
                    zipf.write(file_path, filename)
                else:
                    print(f"  Skipping: {filename} (not found)")
            
            # Add version information file
            version_info_text = f"""CDP Network Discovery Tool - Distribution Package

Version: {version}
Build Date: {version_info['build_date']}
Author: {version_info['author']}
Compile Date: {version_info['compile_date']}
Repository: https://github.com/MarkTegna

Contents:
- cdp_walk.exe: Main executable
- README.md: Complete documentation and usage guide
- requirements.txt: Python dependencies (for reference)
- cdp_walker_sample.ini: Sample configuration file
- VERSION_INFO.txt: This file

Installation:
1. Extract all files to a directory (e.g., C:\\Tools\\CDP_Walker\\)
2. Run from command prompt: cdp_walk.exe --help
3. Copy cdp_walker_sample.ini to cdp_walker.ini and customize as needed

For complete documentation, see README.md
"""
            
            print("  Adding: VERSION_INFO.txt")
            zipf.writestr("VERSION_INFO.txt", version_info_text)
        
        # Get ZIP file size
        zip_size = zip_path.stat().st_size
        zip_size_mb = zip_size / (1024 * 1024)
        
        print(f"\nDistribution package created successfully!")
        print(f"File: {zip_path}")
        print(f"Size: {zip_size:,} bytes ({zip_size_mb:.1f} MB)")
        
        # List contents for verification
        print(f"\nPackage contents:")
        with zipfile.ZipFile(zip_path, 'r') as zipf:
            for info in zipf.infolist():
                file_size = info.file_size
                file_size_kb = file_size / 1024
                print(f"  {info.filename:<25} ({file_size:,} bytes, {file_size_kb:.1f} KB)")
        
        return True
        
    except Exception as e:
        print(f"Error creating ZIP file: {e}")
        return False


def main():
    """Main function."""
    print("CDP Network Discovery Tool - Distribution Package Creator")
    print("=" * 60)
    
    success = create_distribution_zip()
    
    if success:
        print("\n" + "=" * 60)
        print("Distribution package created successfully!")
        print("The ZIP file is ready for distribution.")
    else:
        print("\n" + "=" * 60)
        print("Failed to create distribution package.")
        sys.exit(1)


if __name__ == "__main__":
    main()