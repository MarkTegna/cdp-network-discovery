#!/usr/bin/env python3
"""
Test Visio COM interface availability.
"""

import sys

def test_visio_availability():
    """Test if Microsoft Visio is available via COM interface."""
    
    print("Testing Microsoft Visio availability...")
    print("=" * 50)
    
    # Test 1: Check if pywin32 is available
    try:
        import win32com.client
        import pythoncom
        print("✓ pywin32 library is available")
    except ImportError as e:
        print(f"✗ pywin32 library not available: {e}")
        return False
    
    # Test 2: Try to create Visio application
    try:
        print("Attempting to create Visio application...")
        pythoncom.CoInitialize()
        
        app = win32com.client.Dispatch("Visio.Application")
        print("✓ Microsoft Visio application created successfully")
        
        # Test 3: Try to create a document
        try:
            doc = app.Documents.Add("")
            print("✓ Visio document created successfully")
            
            # Clean up
            doc.Close()
            app.Quit()
            print("✓ Visio resources cleaned up successfully")
            
        except Exception as e:
            print(f"✗ Failed to create Visio document: {e}")
            try:
                app.Quit()
            except:
                pass
            return False
        
        pythoncom.CoUninitialize()
        
    except Exception as e:
        print(f"✗ Microsoft Visio is not installed or not accessible: {e}")
        print("Please install Microsoft Visio to generate VSDX diagrams")
        return False
    
    print("=" * 50)
    print("✓ Microsoft Visio is fully available and working!")
    return True

if __name__ == "__main__":
    success = test_visio_availability()
    if not success:
        print("\nVisio is not available. The --generate-visio flag will not work.")
        sys.exit(1)
    else:
        print("\nVisio is ready for diagram generation.")
        sys.exit(0)