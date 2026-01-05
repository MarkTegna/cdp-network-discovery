#!/usr/bin/env python3
"""Test creating a minimal Visio template."""

import os
import tempfile
from vsdx import VisioFile

def create_minimal_template():
    """Try to understand the vsdx library better."""
    
    # Let's see if we can find any example files or create a minimal one
    print("Testing vsdx library capabilities...")
    
    # Check if there are any sample files in the package
    import vsdx
    print(f"vsdx package location: {vsdx.__file__}")
    
    # Try to create a very basic structure
    try:
        # Maybe we can copy from an existing template if available
        # For now, let's see what happens if we try to create with a non-existent file
        temp_file = "minimal_template.vsdx"
        
        # This might fail, but let's see what the error tells us
        vis = VisioFile(temp_file)
        print(f"Successfully created VisioFile with {temp_file}")
        
    except Exception as e:
        print(f"Error creating VisioFile: {e}")
        
        # Let's try to understand the structure better
        print("\nLet's check what files might be available...")
        
        # Check current directory for any .vsdx files
        vsdx_files = [f for f in os.listdir('.') if f.endswith('.vsdx')]
        print(f"VSDX files in current directory: {vsdx_files}")

if __name__ == "__main__":
    create_minimal_template()