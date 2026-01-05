#!/usr/bin/env python3
"""Fresh import test."""

import sys
import os

# Clear Python cache
import importlib
import subprocess

# Clear __pycache__ directories
subprocess.run(['powershell', '-Command', 'Get-ChildItem -Path . -Recurse -Name __pycache__ | Remove-Item -Recurse -Force'], shell=True)

# Add path
sys.path.insert(0, '.')

# Import and test
print("Importing VisioExporter...")
from cdp_walker.export.visio_exporter import VisioExporter

print(f"Class docstring: {VisioExporter.__doc__}")
print(f"Template path attribute exists: {hasattr(VisioExporter(output_dir='test'), 'template_path')}")

# Create instance and check methods
exporter = VisioExporter(output_dir='test')
print(f"Template path: {getattr(exporter, 'template_path', 'NOT FOUND')}")
print(f"VSDX_AVAILABLE: {hasattr(exporter, 'VSDX_AVAILABLE')}")

# Check the actual export_topology method
import inspect
source = inspect.getsource(exporter.export_topology)
print(f"Method source contains 'template': {'template' in source}")
print(f"Method source contains 'VSDX file creation': {'VSDX file creation' in source}")