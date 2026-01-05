#!/usr/bin/env python3
"""Test the vsdx import directly in the module context."""

import sys
sys.path.insert(0, '.')

print("Testing vsdx import in module context...")

# Test the exact import as in the module
try:
    from vsdx import VisioFile
    print("✓ vsdx import successful")
    VSDX_AVAILABLE = True
except ImportError as e:
    print(f"✗ vsdx import failed: {e}")
    VSDX_AVAILABLE = False

print(f"VSDX_AVAILABLE: {VSDX_AVAILABLE}")

# Now test importing the module
print("\nTesting module import...")
try:
    import cdp_walker.export.visio_exporter as ve
    print("✓ Module imported")
    
    # Check what's actually in the module
    print("Module contents:")
    for name in dir(ve):
        if not name.startswith('_'):
            obj = getattr(ve, name)
            print(f"  {name}: {type(obj)}")
    
    # Try to access VSDX_AVAILABLE
    if hasattr(ve, 'VSDX_AVAILABLE'):
        print(f"✓ VSDX_AVAILABLE in module: {ve.VSDX_AVAILABLE}")
    else:
        print("✗ VSDX_AVAILABLE not in module")
        
    # Check module globals
    print("\nModule __dict__ keys:")
    for key in ve.__dict__.keys():
        if 'vsdx' in key.lower() or 'available' in key.lower():
            print(f"  {key}: {ve.__dict__[key]}")
            
except Exception as e:
    print(f"✗ Module import error: {e}")
    import traceback
    traceback.print_exc()

# Test creating an instance
print("\nTesting VisioExporter creation...")
try:
    from cdp_walker.export.visio_exporter import VisioExporter
    exporter = VisioExporter()
    print("✓ VisioExporter created successfully")
    
    # Check instance attributes
    print("Instance attributes:")
    for attr in ['output_dir', 'logger', 'template_path']:
        if hasattr(exporter, attr):
            value = getattr(exporter, attr)
            print(f"  {attr}: {value}")
        else:
            print(f"  {attr}: NOT FOUND")
            
except Exception as e:
    print(f"✗ VisioExporter creation failed: {e}")
    import traceback
    traceback.print_exc()