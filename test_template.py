#!/usr/bin/env python3
"""Test the provided Visio template."""

from vsdx import VisioFile
import os

def test_template():
    """Test the provided template file."""
    template_path = "templates/TGN-v2.0-Template.vsdx"
    
    if not os.path.exists(template_path):
        print(f"Template not found: {template_path}")
        return False
    
    try:
        print(f"Testing template: {template_path}")
        
        with VisioFile(template_path) as vis:
            print("✓ Successfully opened template with vsdx library!")
            
            print(f"Number of pages: {len(vis.pages)}")
            
            for i, page in enumerate(vis.pages):
                print(f"Page {i+1}: {page.name}")
                print(f"  - Number of shapes: {len(page.shapes)}")
                
                # Show some details about the shapes
                for j, shape in enumerate(page.shapes[:5]):  # Show first 5 shapes
                    print(f"    Shape {j+1}: ID={shape.ID}, Text='{shape.text}'")
                
                if len(page.shapes) > 5:
                    print(f"    ... and {len(page.shapes) - 5} more shapes")
            
            print("\n✓ Template is compatible with vsdx library!")
            return True
            
    except Exception as e:
        print(f"✗ Error testing template: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_template()
    if success:
        print("\nTemplate test successful! Ready to implement VSDX generation.")
    else:
        print("\nTemplate test failed. Will fall back to text-based export.")