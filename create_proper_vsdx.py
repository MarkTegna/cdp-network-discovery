#!/usr/bin/env python3
"""Create a proper VSDX template by understanding the required structure."""

import zipfile
import os
from pathlib import Path

def create_proper_vsdx_template(filename="network_template.vsdx"):
    """Create a proper VSDX file with all required components."""
    
    # More complete Content Types
    content_types_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="xml" ContentType="application/xml"/>
    <Override PartName="/visio/document.xml" ContentType="application/vnd.ms-visio.drawing.main+xml"/>
    <Override PartName="/visio/pages/page1.xml" ContentType="application/vnd.ms-visio.page+xml"/>
    <Override PartName="/visio/masters/masters.xml" ContentType="application/vnd.ms-visio.masters+xml"/>
    <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
    <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>'''

    # Main relationships
    main_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/document" Target="visio/document.xml"/>
    <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
    <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>'''

    # Document relationships
    document_rels_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.microsoft.com/visio/2010/relationships/page" Target="pages/page1.xml"/>
    <Relationship Id="rId2" Type="http://schemas.microsoft.com/visio/2010/relationships/masters" Target="masters/masters.xml"/>
</Relationships>'''

    # Document XML with proper structure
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
                <Cell N="ShdwOffsetX" V="0.125" U="IN"/>
                <Cell N="ShdwOffsetY" V="-0.125" U="IN"/>
                <Cell N="PageScale" V="1" U="IN_F"/>
                <Cell N="DrawingScale" V="1" U="IN_F"/>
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

    # App properties
    app_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
    <Application>Microsoft Visio</Application>
    <ScaleCrop>false</ScaleCrop>
    <Company>CDP Network Discovery</Company>
    <LinksUpToDate>false</LinksUpToDate>
    <SharedDoc>false</SharedDoc>
    <HyperlinksChanged>false</HyperlinksChanged>
    <AppVersion>16.0000</AppVersion>
</Properties>'''

    # Core properties
    core_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <dc:title>Network Topology</dc:title>
    <dc:creator>Mark Oldham</dc:creator>
    <cp:lastModifiedBy>CDP Network Discovery Tool</cp:lastModifiedBy>
    <dcterms:created xsi:type="dcterms:W3CDTF">2026-01-02T00:00:00Z</dcterms:created>
    <dcterms:modified xsi:type="dcterms:W3CDTF">2026-01-02T00:00:00Z</dcterms:modified>
</cp:coreProperties>'''

    try:
        with zipfile.ZipFile(filename, 'w', zipfile.ZIP_DEFLATED) as zf:
            # Add all required files
            zf.writestr('[Content_Types].xml', content_types_xml)
            zf.writestr('_rels/.rels', main_rels_xml)
            zf.writestr('visio/_rels/document.xml.rels', document_rels_xml)
            zf.writestr('visio/document.xml', document_xml)
            zf.writestr('visio/pages/page1.xml', page_xml)
            zf.writestr('visio/masters/masters.xml', masters_xml)
            zf.writestr('docProps/app.xml', app_xml)
            zf.writestr('docProps/core.xml', core_xml)
            
        print(f"Created proper VSDX template: {filename}")
        return filename
        
    except Exception as e:
        print(f"Error creating VSDX template: {e}")
        return None

def test_proper_template():
    """Test the proper template with vsdx library."""
    template_file = create_proper_vsdx_template()
    
    if template_file and os.path.exists(template_file):
        try:
            from vsdx import VisioFile
            
            print(f"Testing template: {template_file}")
            vis = VisioFile(template_file)
            print(f"Successfully opened template!")
            print(f"Number of pages: {len(vis.pages)}")
            
            if vis.pages:
                page = vis.pages[0]
                print(f"First page name: {page.name}")
                print(f"Number of shapes: {len(page.shapes)}")
                
                # Try to add a simple shape
                print("Attempting to add a shape...")
                # This might not work without proper master shapes, but let's try
                
            vis.close_vsdx()
            print("Template test completed successfully!")
                
        except Exception as e:
            print(f"Error testing template: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    test_proper_template()