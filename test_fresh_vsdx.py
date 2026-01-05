#!/usr/bin/env python3
"""Fresh test of the updated VisioExporter in a new Python process."""

import sys
import os
sys.path.insert(0, '.')

# Force fresh import by removing from cache if present
module_name = 'cdp_walker.export.visio_exporter'
if module_name in sys.modules:
    del sys.modules[module_name]

print("Testing updated VisioExporter in fresh process...")

try:
    from cdp_walker.export.visio_exporter import VisioExporter, VSDX_AVAILABLE
    print(f"✓ Successfully imported VisioExporter")
    print(f"✓ VSDX_AVAILABLE: {VSDX_AVAILABLE}")
    
    # Create instance
    exporter = VisioExporter()
    print(f"✓ VisioExporter instance created")
    print(f"✓ Template path: {exporter.template_path}")
    
    # Check conditions
    can_create = VSDX_AVAILABLE and exporter.template_path and os.path.exists(exporter.template_path)
    print(f"✓ Can create VSDX: {can_create}")
    
    if can_create:
        print("SUCCESS: All conditions met for VSDX creation!")
    else:
        print("FAILED: Conditions not met")
        if not VSDX_AVAILABLE:
            print("  - vsdx library not available")
        if not exporter.template_path:
            print("  - template not found")
        elif not os.path.exists(exporter.template_path):
            print(f"  - template doesn't exist: {exporter.template_path}")
    
except ImportError as e:
    print(f"✗ Import failed: {e}")
    import traceback
    traceback.print_exc()
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()