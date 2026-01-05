#!/usr/bin/env python3
"""Create a minimal VSDX template file."""

import zipfile
import os
from pathlib import Path

def create_minimal_vsdx_template(filename="minimal_template.vsdx"):
    """Create a minimal VSDX file structure."""
    
    # VSDX files are ZIP archives with specific XML structure
    # Let's create the minimal required structure
    
    # Content Types
    content_types_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="xml" ContentType="application/xml"/>
    <Override PartName="/visio/document.xml" ContentType="application/vnd.ms-visio.drawing.main+xml"/>
    <Override PartName="/visio/pages/page1.xml" ContentType="application/vnd.ms-visio.page+xml"/>
</Types>'''

    # Main relationships
    main_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/document" Target="visio/document.xml"/>
</Relationships>'''

    # Document XML
    document_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<VisioDocument xmlns="http://schemas.microsoft.com/office/visio/2012/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
    <Pages>
        <Page ID="0" NameU="Page-1" Name="Page-1">
            <PageSheet>
                <Cell N="PageWidth" V="11"/>
                <Cell N="PageHeight" V="8.5"/>
            </PageSheet>
        </Page>
    </Pages>
</VisioDocument>'''

    # Page XML
    page_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<PageContents xmlns="http://schemas.microsoft.com/office/visio/2012/main">
    <Shapes>
    </Shapes>
</PageContents>'''

    try:
        with zipfile.ZipFile(filename, 'w', zipfile.ZIP_DEFLATED) as zf:
            # Add required files
            zf.writestr('[Content_Types].xml', content_types_xml)
            zf.writestr('_rels/.rels', main_rels_xml)
            zf.writestr('visio/document.xml', document_xml)
            zf.writestr('visio/pages/page1.xml', page_xml)
            
        print(f"Created minimal VSDX template: {filename}")
        return filename
        
    except Exception as e:
        print(f"Error creating VSDX template: {e}")
        return None

def test_template():
    """Test the created template with vsdx library."""
    template_file = create_minimal_vsdx_template()
    
    if template_file and os.path.exists(template_file):
        try:
            from vsdx import VisioFile
            
            with VisioFile(template_file) as vis:
                print(f"Successfully opened template: {template_file}")
                print(f"Number of pages: {len(vis.pages)}")
                
                if vis.pages:
                    page = vis.pages[0]
                    print(f"First page name: {page.name}")
                    print(f"Number of shapes: {len(page.shapes)}")
                
        except Exception as e:
            print(f"Error testing template: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    test_template()