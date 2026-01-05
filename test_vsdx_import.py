#!/usr/bin/env python3
"""Test vsdx import in the VisioExporter module."""

import sys
sys.path.insert(0, '.')

print("Testing vsdx import directly...")
try:
    from vsdx import VisioFile
    print("✓ Direct vsdx import successful")
except ImportError as e:
    print(f"✗ Direct vsdx import failed: {e}")

print("\nTesting VisioExporter module import...")
try:
    from cdp_walker.export.visio_exporter import VisioExporter
    print("✓ VisioExporter import successful")
    
    # Create an instance to see what happens
    exporter = VisioExporter()
    print(f"✓ VisioExporter instance created")
    
    # Check if the module has VSDX_AVAILABLE
    import cdp_walker.export.visio_exporter as ve_module
    if hasattr(ve_module, 'VSDX_AVAILABLE'):
        print(f"VSDX_AVAILABLE in module: {ve_module.VSDX_AVAILABLE}")
    else:
        print("VSDX_AVAILABLE not found in module")
        
    # Check the module's globals
    print("Module globals related to vsdx:")
    for key, value in ve_module.__dict__.items():
        if 'vsdx' in key.lower() or 'visio' in key.lower():
            print(f"  {key}: {value}")
            
except ImportError as e:
    print(f"✗ VisioExporter import failed: {e}")
    import traceback
    traceback.print_exc()