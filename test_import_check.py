#!/usr/bin/env python3
"""Check which file is being imported."""

import os
import sys

# Add path
sys.path.insert(0, '.')

from cdp_walker.export.visio_exporter import VisioExporter
import inspect

def test_import():
    """Check which file is being imported."""
    
    print("Checking import...")
    
    # Get the file path of the imported module
    file_path = inspect.getfile(VisioExporter)
    print(f"VisioExporter imported from: {file_path}")
    
    # Check if the file contains our debug statements
    with open(file_path, 'r') as f:
        content = f.read()
        if 'DEBUG:' in content:
            print("✓ File contains DEBUG statements")
        else:
            print("✗ File does NOT contain DEBUG statements")
    
    # Check the _add_network_topology_to_page method
    method = getattr(VisioExporter, '_add_network_topology_to_page', None)
    if method:
        print("✓ _add_network_topology_to_page method exists")
        source = inspect.getsource(method)
        if 'DEBUG:' in source:
            print("✓ Method contains DEBUG statements")
        else:
            print("✗ Method does NOT contain DEBUG statements")
    else:
        print("✗ _add_network_topology_to_page method does NOT exist")

if __name__ == "__main__":
    test_import()