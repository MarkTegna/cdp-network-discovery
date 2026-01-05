#!/usr/bin/env python3
"""Debug script to check VSDX conditions."""

import os

# Test vsdx library import
try:
    from vsdx import VisioFile
    VSDX_AVAILABLE = True
    print("✓ vsdx library is available")
except ImportError as e:
    VSDX_AVAILABLE = False
    print(f"✗ vsdx library not available: {e}")

# Test template paths
possible_template_paths = [
    "templates/TGN-v2.0-Template.vsdx",  # Development location
    "TGN-v2.0-Template.vsdx",            # Same directory as executable
    "./TGN-v2.0-Template.vsdx",          # Current directory
    os.path.join(os.path.dirname(__file__), "templates/TGN-v2.0-Template.vsdx"),  # Relative to script
]

template_path = None
print("\nChecking template paths:")
for path in possible_template_paths:
    exists = os.path.exists(path)
    print(f"  {path}: {'✓' if exists else '✗'}")
    if exists and not template_path:
        template_path = path

print(f"\nSelected template path: {template_path}")

# Test the combined condition
can_create_vsdx = VSDX_AVAILABLE and template_path and os.path.exists(template_path)
print(f"\nCan create VSDX files: {'✓' if can_create_vsdx else '✗'}")

if can_create_vsdx:
    print("All conditions met for VSDX creation!")
else:
    print("Missing conditions:")
    if not VSDX_AVAILABLE:
        print("  - vsdx library not available")
    if not template_path:
        print("  - template not found")
    elif not os.path.exists(template_path):
        print(f"  - template path doesn't exist: {template_path}")