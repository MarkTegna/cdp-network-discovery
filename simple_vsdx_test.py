#!/usr/bin/env python3
"""Simple test of VSDX creation without importing the module."""

import zipfile
from datetime import datetime

def create_simple_vsdx(filename="simple_test.vsdx"):
    """Create a simple VSDX file."""
    
    # Minimal content types
    content_types_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="xml" ContentType="application/xml"/>
    <Override PartName="/visio/document.xml" ContentType="application/vnd.ms-visio.drawing.main+xml"/>
    <Override PartName="/visio/pages/page1.xml" ContentType="application/vnd.ms-visio.page+xml"/>
    <Override PartName="/visio/masters/masters.xml" ContentType="application/vnd.ms-visio.masters+xml"/>
</Types>'''

    # Main relationships
    main_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/document" Target="visio/document.xml"/>
</Relationships>'''

    # Document relationships
    document_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/page" Target="pages/page1.xml"/>
    <Relationship Id="rId2" Type="http://schemas.microsoft.com/visio/2010/relationships/masters" Target="masters/masters.xml"/>
</Relationships>'''

    # Document XML
    document_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<VisioDocument xmlns="http://schemas.microsoft.com/office/visio/2012/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
    <DocumentSettings DefaultTabStyle="0" DefaultTextStyle="0" DefaultGuideStyle="0"/>
    <Colors>
        <ColorEntry IX="0" RGB="#000000"/>
        <ColorEntry IX="1" RGB="#FFFFFF"/>
    </Colors>
    <Pages>
        <Page ID="0" NameU="Page-1" Name="Page-1">
            <PageSheet>
                <Cell N="PageWidth" V="11" U="IN"/>
                <Cell N="PageHeight" V="8.5" U="IN"/>
            </PageSheet>
        </Page>
    </Pages>
</VisioDocument>'''

    # Page XML
    page_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<PageContents xmlns="http://schemas.microsoft.com/office/visio/2012/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
    <Shapes>
    </Shapes>
</PageContents>'''

    # Masters XML
    masters_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Masters xmlns="http://schemas.microsoft.com/office/visio/2012/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
</Masters>'''

    try:
        with zipfile.ZipFile(filename, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('[Content_Types].xml', content_types_xml)
            zf.writestr('_rels/.rels', main_rels_xml)
            zf.writestr('visio/_rels/document.xml.rels', document_rels_xml)
            zf.writestr('visio/document.xml', document_xml)
            zf.writestr('visio/pages/page1.xml', page_xml)
            zf.writestr('visio/masters/masters.xml', masters_xml)
            
        print(f"Created VSDX file: {filename}")
        return filename
        
    except Exception as e:
        print(f"Error creating VSDX: {e}")
        return None

def test_with_vsdx_library(filename):
    """Test the created file with vsdx library."""
    try:
        from vsdx import VisioFile
        
        print(f"Testing {filename} with vsdx library...")
        vis = VisioFile(filename)
        print("Successfully opened with vsdx library!")
        
        print(f"Number of pages: {len(vis.pages)}")
        if vis.pages:
            page = vis.pages[0]
            print(f"Page name: {page.name}")
            print(f"Number of shapes: {len(page.shapes)}")
        
        vis.close_vsdx()
        return True
        
    except Exception as e:
        print(f"Error with vsdx library: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    filename = create_simple_vsdx()
    if filename:
        success = test_with_vsdx_library(filename)
        if success:
            print("VSDX creation and testing successful!")
        else:
            print("VSDX creation succeeded but vsdx library failed to open it")
    else:
        print("VSDX creation failed")