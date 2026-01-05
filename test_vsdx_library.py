#!/usr/bin/env python3
"""Test script to verify vsdx library works with the provided template."""

import os
from vsdx import VisioFile

def test_template_access():
    """Test if we can open and modify the template."""
    template_path = "templates/TGN-v2.0-Template.vsdx"
    
    if not os.path.exists(template_path):
        print(f"ERROR: Template not found at {template_path}")
        return False
    
    try:
        print(f"Opening template: {template_path}")
        with VisioFile(template_path) as vis:
            print(f"Template opened successfully")
            print(f"Number of pages: {len(vis.pages)}")
            
            for i, page in enumerate(vis.pages):
                print(f"  Page {i+1}: {page.name}")
                print(f"    Shapes: {len(page.child_shapes)}")
                
                # Look for shapes with text
                for j, shape in enumerate(page.child_shapes[:5]):  # First 5 shapes
                    if shape.text:
                        print(f"      Shape {j+1}: '{shape.text[:50]}...'")
            
            # Try to save to a test file
            test_output = "test_template_output.vsdx"
            vis.save_vsdx(test_output)
            print(f"Successfully saved test file: {test_output}")
            
            # Clean up
            if os.path.exists(test_output):
                os.remove(test_output)
                print("Cleaned up test file")
            
        return True
        
    except Exception as e:
        print(f"ERROR: Failed to work with template: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Testing vsdx library with TEGNA template...")
    success = test_template_access()
    print(f"Test {'PASSED' if success else 'FAILED'}")