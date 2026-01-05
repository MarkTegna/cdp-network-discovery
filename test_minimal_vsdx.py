#!/usr/bin/env python3
"""Minimal test to debug vsdx import issue."""

print("Step 1: Testing vsdx import...")
try:
    from vsdx import VisioFile
    print("✓ vsdx import successful")
    VSDX_AVAILABLE = True
except ImportError as e:
    print(f"✗ vsdx import failed: {e}")
    VSDX_AVAILABLE = False

print(f"VSDX_AVAILABLE: {VSDX_AVAILABLE}")

print("\nStep 2: Creating a minimal VisioExporter-like class...")

class TestVisioExporter:
    def __init__(self):
        self.vsdx_available = VSDX_AVAILABLE
        print(f"TestVisioExporter initialized with vsdx_available: {self.vsdx_available}")
        
        if self.vsdx_available:
            print("✓ VSDX functionality should be available")
        else:
            print("✗ VSDX functionality not available")

# Test the class
exporter = TestVisioExporter()

print("\nStep 3: Testing template detection...")
import os

possible_template_paths = [
    "templates/TGN-v2.0-Template.vsdx",
    "TGN-v2.0-Template.vsdx",
    "./TGN-v2.0-Template.vsdx",
]

template_path = None
for path in possible_template_paths:
    exists = os.path.exists(path)
    print(f"  {path}: {'✓' if exists else '✗'}")
    if exists and not template_path:
        template_path = path

print(f"Selected template: {template_path}")

print("\nStep 4: Testing combined conditions...")
can_create_vsdx = VSDX_AVAILABLE and template_path and os.path.exists(template_path)
print(f"Can create VSDX: {can_create_vsdx}")

if can_create_vsdx:
    print("\nStep 5: Testing actual VSDX file creation...")
    try:
        with VisioFile(template_path) as vis:
            print(f"✓ Successfully opened template with {len(vis.pages)} pages")
            
            # Try to save to a test file
            test_output = "test_minimal_output.vsdx"
            vis.save_vsdx(test_output)
            print(f"✓ Successfully saved test file: {test_output}")
            
            # Clean up
            if os.path.exists(test_output):
                os.remove(test_output)
                print("✓ Cleaned up test file")
                
    except Exception as e:
        print(f"✗ VSDX creation failed: {e}")
        import traceback
        traceback.print_exc()
else:
    print("Cannot test VSDX creation - conditions not met")