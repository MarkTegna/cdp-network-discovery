#!/usr/bin/env python3
"""Debug the actual VisioExporter module."""

import sys
sys.path.insert(0, '.')

print("Step 1: Import the actual VisioExporter module...")
try:
    import cdp_walker.export.visio_exporter as ve_module
    print("✓ Module imported successfully")
    
    # Check what's in the module
    print("\nModule attributes:")
    for attr in dir(ve_module):
        if not attr.startswith('_'):
            value = getattr(ve_module, attr)
            print(f"  {attr}: {type(value)} = {value}")
    
    # Check if VSDX_AVAILABLE exists
    if hasattr(ve_module, 'VSDX_AVAILABLE'):
        print(f"\n✓ VSDX_AVAILABLE found: {ve_module.VSDX_AVAILABLE}")
    else:
        print("\n✗ VSDX_AVAILABLE not found in module")
    
    # Check if VisioFile is available
    if hasattr(ve_module, 'VisioFile'):
        print(f"✓ VisioFile found: {ve_module.VisioFile}")
    else:
        print("✗ VisioFile not found in module")
        
except Exception as e:
    print(f"✗ Module import failed: {e}")
    import traceback
    traceback.print_exc()

print("\nStep 2: Create VisioExporter instance...")
try:
    from cdp_walker.export.visio_exporter import VisioExporter
    exporter = VisioExporter()
    print("✓ VisioExporter instance created")
    
    # Check instance attributes
    print("\nInstance attributes:")
    for attr in dir(exporter):
        if not attr.startswith('_') and not callable(getattr(exporter, attr)):
            value = getattr(exporter, attr)
            print(f"  {attr}: {value}")
            
except Exception as e:
    print(f"✗ VisioExporter creation failed: {e}")
    import traceback
    traceback.print_exc()

print("\nStep 3: Check module source...")
try:
    import inspect
    source_file = inspect.getfile(ve_module)
    print(f"Module source file: {source_file}")
    
    # Read the first 50 lines to see the import section
    with open(source_file, 'r') as f:
        lines = f.readlines()
    
    print("\nFirst 30 lines of the module:")
    for i, line in enumerate(lines[:30], 1):
        print(f"{i:2d}: {line.rstrip()}")
        
except Exception as e:
    print(f"✗ Could not read module source: {e}")

print("\nStep 4: Test direct import in module context...")
try:
    # Execute the import in the same way as the module
    exec_globals = {}
    exec_code = """
try:
    from vsdx import VisioFile
    VSDX_AVAILABLE = True
    print("✓ vsdx import successful in exec context")
except ImportError as e:
    VSDX_AVAILABLE = False
    print(f"✗ vsdx import failed in exec context: {e}")
"""
    exec(exec_code, exec_globals)
    print(f"VSDX_AVAILABLE in exec context: {exec_globals.get('VSDX_AVAILABLE', 'NOT_FOUND')}")
    
except Exception as e:
    print(f"✗ Exec test failed: {e}")