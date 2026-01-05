#!/usr/bin/env python3
"""Test basic vsdx library functionality."""

from vsdx import VisioFile

def test_basic_vsdx():
    """Test creating a basic Visio file."""
    try:
        # Create a new Visio file
        with VisioFile() as vis:
            print(f"Created VisioFile: {vis}")
            
            # Get the first page
            page = vis.pages[0] if vis.pages else None
            print(f"First page: {page}")
            
            if page:
                print(f"Page name: {page.name}")
                print(f"Page shapes: {len(page.shapes)}")
            
            # Save to a test file
            vis.save_vsdx('test_output.vsdx')
            print("Successfully created test_output.vsdx")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_basic_vsdx()