#!/usr/bin/env python3
"""Test with a fixed version of VisioExporter logic."""

import os
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

# Test the vsdx import exactly as in the VisioExporter
try:
    from vsdx import VisioFile
    VSDX_AVAILABLE = True
    print("✓ vsdx library imported successfully")
except ImportError as e:
    VSDX_AVAILABLE = False
    print(f"✗ vsdx library import failed: {e}")

print(f"VSDX_AVAILABLE: {VSDX_AVAILABLE}")

class TestVisioExporter:
    """Test version of VisioExporter with debug output."""
    
    def __init__(self, output_dir: str = "./reports"):
        """Initialize the Visio exporter."""
        self.output_dir = output_dir
        self.logger = logging.getLogger(__name__)
        
        # Look for template in multiple locations
        possible_template_paths = [
            "templates/TGN-v2.0-Template.vsdx",  # Development location
            "TGN-v2.0-Template.vsdx",            # Same directory as executable
            "./TGN-v2.0-Template.vsdx",          # Current directory
            os.path.join(os.path.dirname(__file__), "../../templates/TGN-v2.0-Template.vsdx"),  # Relative to module
        ]
        
        self.template_path = None
        for path in possible_template_paths:
            if os.path.exists(path):
                self.template_path = path
                print(f"✓ Found template at: {path}")
                break
            else:
                print(f"✗ Template not found at: {path}")
        
        # Check if vsdx library is available
        if not VSDX_AVAILABLE:
            print("✗ vsdx library not available. Falling back to text-based export.")
        else:
            print("✓ vsdx library available for VSDX file generation.")
            
        # Check if template is available
        if not self.template_path:
            print("✗ Template not found in any expected location. Will use fallback export.")
        else:
            print(f"✓ Found template at: {self.template_path}")
    
    def can_create_vsdx(self):
        """Check if VSDX creation is possible."""
        return VSDX_AVAILABLE and self.template_path and os.path.exists(self.template_path)
    
    def test_vsdx_creation(self):
        """Test VSDX file creation."""
        if not self.can_create_vsdx():
            print("Cannot create VSDX - conditions not met")
            return False
        
        try:
            print("Testing VSDX file creation...")
            with VisioFile(self.template_path) as vis:
                print(f"✓ Successfully opened template with {len(vis.pages)} pages")
                
                # Find the Demo page
                demo_page = None
                for page in vis.pages:
                    print(f"  Found page: {page.name}")
                    if page.name == "Demo":
                        demo_page = page
                        break
                
                if demo_page:
                    print(f"✓ Found Demo page with {len(demo_page.child_shapes)} shapes")
                    
                    # Try to modify the title
                    for shape in demo_page.child_shapes:
                        if shape.text and "Title goes here" in shape.text:
                            shape.text = "Network Topology - Test Device"
                            print("✓ Updated title shape")
                            break
                else:
                    print("✗ Demo page not found")
                
                # Save test file
                test_output = "test_vsdx_creation.vsdx"
                vis.save_vsdx(test_output)
                print(f"✓ Successfully saved VSDX file: {test_output}")
                
                # Verify file exists
                if os.path.exists(test_output):
                    file_size = os.path.getsize(test_output)
                    print(f"✓ VSDX file created successfully ({file_size} bytes)")
                    
                    # Clean up
                    os.remove(test_output)
                    print("✓ Cleaned up test file")
                    return True
                else:
                    print("✗ VSDX file was not created")
                    return False
                    
        except Exception as e:
            print(f"✗ VSDX creation failed: {e}")
            import traceback
            traceback.print_exc()
            return False

# Test the fixed version
print("Testing fixed VisioExporter logic...")
exporter = TestVisioExporter()

print(f"\nConditions check:")
print(f"  VSDX_AVAILABLE: {VSDX_AVAILABLE}")
print(f"  Template path: {exporter.template_path}")
print(f"  Can create VSDX: {exporter.can_create_vsdx()}")

if exporter.can_create_vsdx():
    success = exporter.test_vsdx_creation()
    print(f"\nTest result: {'PASSED' if success else 'FAILED'}")
else:
    print("\nSkipping VSDX creation test - conditions not met")