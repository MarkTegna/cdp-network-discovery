#!/usr/bin/env python3
"""Test by directly executing the module code."""

import sys
sys.path.insert(0, '.')

print("Testing by directly executing the module code...")

# Read and execute the module code directly
with open('cdp_walker/export/visio_exporter.py', 'r') as f:
    module_code = f.read()

print("Module code length:", len(module_code))
print("First 200 characters:")
print(module_code[:200])

# Execute the code in a controlled environment
exec_globals = {}
exec_locals = {}

try:
    exec(module_code, exec_globals, exec_locals)
    print("✓ Module code executed successfully")
    
    # Check what was created
    print("\nCreated objects:")
    for name, obj in exec_locals.items():
        if not name.startswith('_'):
            print(f"  {name}: {type(obj)}")
    
    # Check for VSDX_AVAILABLE
    if 'VSDX_AVAILABLE' in exec_locals:
        print(f"✓ VSDX_AVAILABLE: {exec_locals['VSDX_AVAILABLE']}")
    else:
        print("✗ VSDX_AVAILABLE not found")
    
    # Check for VisioFile
    if 'VisioFile' in exec_locals:
        print(f"✓ VisioFile: {exec_locals['VisioFile']}")
    else:
        print("✗ VisioFile not found")
        
    # Try to create VisioExporter
    if 'VisioExporter' in exec_locals:
        VisioExporter = exec_locals['VisioExporter']
        exporter = VisioExporter()
        print("✓ VisioExporter created successfully")
        
        # Check attributes
        if hasattr(exporter, 'template_path'):
            print(f"✓ template_path: {exporter.template_path}")
        else:
            print("✗ template_path not found")
            
    else:
        print("✗ VisioExporter not found")
        
except Exception as e:
    print(f"✗ Execution failed: {e}")
    import traceback
    traceback.print_exc()