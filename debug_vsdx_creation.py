#!/usr/bin/env python3
"""Debug VSDX creation process."""

import os
import sys
import logging

# Add the project root to the path
sys.path.insert(0, '.')

from cdp_walker.export.visio_exporter import VisioExporter

# Set up logging to see what's happening
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')

def debug_vsdx_creation():
    """Debug the VSDX creation process step by step."""
    
    output_dir = "./debug_reports"
    os.makedirs(output_dir, exist_ok=True)
    
    exporter = VisioExporter(output_dir)
    
    # Test template creation
    template_path = os.path.join(output_dir, "debug_template.vsdx")
    
    print("Step 1: Testing template creation...")
    success = exporter._create_minimal_template(template_path)
    print(f"Template creation result: {success}")
    
    if success and os.path.exists(template_path):
        print(f"Template file created: {template_path} ({os.path.getsize(template_path)} bytes)")
        
        # Test opening with vsdx library
        print("\nStep 2: Testing vsdx library...")
        try:
            from vsdx import VisioFile
            print("vsdx library imported successfully")
            
            print("Attempting to open template...")
            vis = VisioFile(template_path)
            print("Template opened successfully!")
            
            print(f"Number of pages: {len(vis.pages)}")
            if vis.pages:
                page = vis.pages[0]
                print(f"First page name: {page.name}")
                print(f"Number of shapes: {len(page.shapes)}")
            
            vis.close_vsdx()
            print("Template test completed successfully!")
            
        except Exception as e:
            print(f"Error with vsdx library: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("Template creation failed")

if __name__ == "__main__":
    debug_vsdx_creation()