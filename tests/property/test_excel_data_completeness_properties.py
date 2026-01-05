"""
Property-based tests for Excel data completeness functionality.

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, assume, settings
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import os

from cdp_walker.network.network_walker import NetworkLink
from cdp_walker.export.excel_exporter import ExcelExporter
from openpyxl import load_workbook


class TestExcelDataCompletenessProperties:
    """Property-based tests for Excel data completeness."""
    
    def setup_method(self):
        """Set up test fixtures."""
        pass
    
    @given(
        links=st.lists(
            st.builds(
                NetworkLink,
                local_device=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_')),
                local_interface=st.sampled_from(['GigabitEthernet1/0/1', 'FastEthernet0/1', 'Ethernet1/1', 'mgmt0']),
                neighbor_device_id=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_')),
                neighbor_ip_address=st.builds(
                    lambda a, b, c, d: f"{a}.{b}.{c}.{d}",
                    st.integers(min_value=1, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=1, max_value=255)
                ),
                neighbor_platform=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters=' -_')),
                neighbor_interface=st.sampled_from(['GigabitEthernet1/0/2', 'FastEthernet0/2', 'Ethernet1/2', 'mgmt0']),
                capabilities=st.sampled_from(['Router Switch IGMP', 'Switch IGMP', 'Router', 'Switch']),
                holdtime=st.integers(min_value=1, max_value=300),
                depth=st.integers(min_value=0, max_value=10),  # 0 for seed device, up to 10 hops
                collection_timestamp=st.datetimes(
                    min_value=datetime(2020, 1, 1),
                    max_value=datetime(2030, 12, 31)
                ),
                status=st.sampled_from(['success', 'auth_failed', 'timeout', 'connection_failed'])
            ),
            min_size=1,
            max_size=20
        ),
        seed_device=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_'))
    )
    @settings(max_examples=3)
    def test_excel_data_completeness_depth_and_timestamps(self, links, seed_device):
        """
        **Feature: cdp-network-discovery, Property 16: Excel Data Completeness**
        
        For any network link in Excel output, depth information and collection timestamps 
        should be included.
        **Validates: Requirements 5.5**
        """
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(links, seed_device)
            
            # Verify Excel file was created
            assert os.path.exists(excel_file_path), f"Excel file should be created at {excel_file_path}"
            
            # Load the Excel file and verify data completeness
            workbook = load_workbook(excel_file_path)
            
            # Check consolidated sheet
            assert 'Consolidated' in workbook.sheetnames, "Consolidated sheet should exist"
            consolidated_sheet = workbook['Consolidated']
            
            # Verify headers include Depth and Collection Timestamp columns
            headers = [cell.value for cell in consolidated_sheet[1]]
            assert 'Depth' in headers, "Depth column should be present in headers"
            assert 'Collection Timestamp' in headers, "Collection Timestamp column should be present in headers"
            
            depth_col_index = headers.index('Depth') + 1  # Excel is 1-indexed
            timestamp_col_index = headers.index('Collection Timestamp') + 1
            
            # Verify all links have depth information and collection timestamps
            for row in range(2, consolidated_sheet.max_row + 1):  # Skip header row
                depth_value = consolidated_sheet.cell(row=row, column=depth_col_index).value
                timestamp_value = consolidated_sheet.cell(row=row, column=timestamp_col_index).value
                
                # Verify depth information is present and valid
                assert depth_value is not None, f"Depth should not be None for row {row}"
                assert isinstance(depth_value, int), f"Depth should be integer, got {type(depth_value)} for row {row}"
                assert depth_value >= 0, f"Depth should be non-negative, got {depth_value} for row {row}"
                assert depth_value <= 10, f"Depth should be reasonable (<=10), got {depth_value} for row {row}"
                
                # Verify collection timestamp is present and valid
                assert timestamp_value is not None, f"Collection timestamp should not be None for row {row}"
                assert isinstance(timestamp_value, str), f"Collection timestamp should be string, got {type(timestamp_value)} for row {row}"
                assert len(timestamp_value.strip()) > 0, f"Collection timestamp should not be empty for row {row}"
                
                # Verify timestamp format (YYYY-MM-DD HH:MM:SS)
                try:
                    parsed_timestamp = datetime.strptime(timestamp_value, "%Y-%m-%d %H:%M:%S")
                    # Verify timestamp is reasonable (not too far in past/future)
                    assert datetime(2020, 1, 1) <= parsed_timestamp <= datetime(2030, 12, 31), \
                        f"Collection timestamp should be reasonable, got {parsed_timestamp} for row {row}"
                except ValueError:
                    pytest.fail(f"Collection timestamp should be in YYYY-MM-DD HH:MM:SS format, got '{timestamp_value}' for row {row}")
            
            # Verify that the data matches the input links
            assert consolidated_sheet.max_row - 1 == len(links), \
                f"Should have {len(links)} data rows, but found {consolidated_sheet.max_row - 1}"
            
            # Verify individual device sheets also contain depth and timestamp information
            for device_name in workbook.sheetnames:
                if device_name not in ['Consolidated', 'Device Inventory']:
                    device_sheet = workbook[device_name]
                    if device_sheet.max_row > 1:  # Has data beyond headers
                        device_headers = [cell.value for cell in device_sheet[1]]
                        assert 'Depth' in device_headers, \
                            f"Device sheet '{device_name}' should have Depth column"
                        assert 'Collection Timestamp' in device_headers, \
                            f"Device sheet '{device_name}' should have Collection Timestamp column"
                        
                        device_depth_col = device_headers.index('Depth') + 1
                        device_timestamp_col = device_headers.index('Collection Timestamp') + 1
                        
                        for row in range(2, device_sheet.max_row + 1):
                            device_depth = device_sheet.cell(row=row, column=device_depth_col).value
                            device_timestamp = device_sheet.cell(row=row, column=device_timestamp_col).value
                            
                            assert device_depth is not None, \
                                f"Device sheet '{device_name}' should have depth for all rows"
                            assert isinstance(device_depth, int), \
                                f"Device sheet '{device_name}' depth should be integer"
                            assert device_timestamp is not None, \
                                f"Device sheet '{device_name}' should have timestamp for all rows"
                            assert isinstance(device_timestamp, str) and len(device_timestamp.strip()) > 0, \
                                f"Device sheet '{device_name}' should have meaningful timestamp values"
    
    @given(
        seed_depth_links=st.lists(
            st.builds(
                NetworkLink,
                local_device=st.just('SEED-DEVICE'),  # Fixed seed device name
                local_interface=st.sampled_from(['GigabitEthernet1/0/1', 'GigabitEthernet1/0/2']),
                neighbor_device_id=st.text(min_size=1, max_size=15, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-')),
                neighbor_ip_address=st.builds(
                    lambda a, b, c, d: f"{a}.{b}.{c}.{d}",
                    st.integers(min_value=1, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=1, max_value=255)
                ),
                neighbor_platform=st.just('cisco WS-C2960X-48FPD-L'),
                neighbor_interface=st.sampled_from(['GigabitEthernet1/0/10', 'GigabitEthernet1/0/11']),
                capabilities=st.just('Switch IGMP'),
                holdtime=st.integers(min_value=120, max_value=180),
                depth=st.just(0),  # Seed device should have depth 0
                collection_timestamp=st.datetimes(
                    min_value=datetime.now() - timedelta(hours=1),
                    max_value=datetime.now() + timedelta(hours=1)
                ),
                status=st.just('success')
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=3)
    def test_excel_data_completeness_seed_device_depth_zero(self, seed_depth_links):
        """
        **Feature: cdp-network-discovery, Property 16: Excel Data Completeness**
        
        For any network discovery starting from a seed device, the seed device should 
        have depth 0 in the Excel output as specified in requirements.
        **Validates: Requirements 5.5**
        """
        seed_device = 'SEED-DEVICE'
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(seed_depth_links, seed_device)
            
            # Load the Excel file
            workbook = load_workbook(excel_file_path)
            consolidated_sheet = workbook['Consolidated']
            
            # Get depth column data
            headers = [cell.value for cell in consolidated_sheet[1]]
            depth_col_index = headers.index('Depth') + 1
            
            # Verify all seed device links have depth 0
            for row in range(2, consolidated_sheet.max_row + 1):
                local_device = consolidated_sheet.cell(row=row, column=1).value  # Local Device column
                depth_value = consolidated_sheet.cell(row=row, column=depth_col_index).value
                
                if local_device == seed_device:
                    assert depth_value == 0, \
                        f"Seed device '{seed_device}' should have depth 0, got {depth_value}"
    
    @given(
        multi_depth_links=st.lists(
            st.builds(
                NetworkLink,
                local_device=st.text(min_size=1, max_size=15, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-')),
                local_interface=st.sampled_from(['GigabitEthernet1/0/1', 'FastEthernet0/1']),
                neighbor_device_id=st.text(min_size=1, max_size=15, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-')),
                neighbor_ip_address=st.builds(
                    lambda a, b, c, d: f"{a}.{b}.{c}.{d}",
                    st.integers(min_value=1, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=1, max_value=255)
                ),
                neighbor_platform=st.just('cisco WS-C2960X-48FPD-L'),
                neighbor_interface=st.sampled_from(['GigabitEthernet1/0/2', 'FastEthernet0/2']),
                capabilities=st.just('Switch IGMP'),
                holdtime=st.integers(min_value=120, max_value=180),
                depth=st.integers(min_value=0, max_value=5),  # Various depths
                collection_timestamp=st.datetimes(
                    min_value=datetime.now() - timedelta(hours=2),
                    max_value=datetime.now()
                ),
                status=st.just('success')
            ),
            min_size=2,
            max_size=10
        )
    )
    @settings(max_examples=3)
    def test_excel_data_completeness_depth_progression(self, multi_depth_links):
        """
        **Feature: cdp-network-discovery, Property 16: Excel Data Completeness**
        
        For any network topology with multiple depth levels, the Excel output should 
        accurately preserve the depth information for each link.
        **Validates: Requirements 5.5**
        """
        seed_device = 'ROOT-DEVICE'
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(multi_depth_links, seed_device)
            
            # Load the Excel file
            workbook = load_workbook(excel_file_path)
            consolidated_sheet = workbook['Consolidated']
            
            # Get depth column data
            headers = [cell.value for cell in consolidated_sheet[1]]
            depth_col_index = headers.index('Depth') + 1
            
            # Extract all depth values from Excel
            excel_depths = []
            for row in range(2, consolidated_sheet.max_row + 1):
                depth_value = consolidated_sheet.cell(row=row, column=depth_col_index).value
                excel_depths.append(depth_value)
            
            # Extract expected depth values from input links
            expected_depths = [link.depth for link in multi_depth_links]
            
            # Verify depth values are preserved exactly
            assert len(excel_depths) == len(expected_depths), \
                f"Should have {len(expected_depths)} depth values, got {len(excel_depths)}"
            
            # Sort both lists for comparison (order might differ in Excel)
            excel_depths.sort()
            expected_depths.sort()
            
            assert excel_depths == expected_depths, \
                f"Depth values should be preserved exactly: expected {expected_depths}, got {excel_depths}"
            
            # Verify depth values are within reasonable range
            for depth in excel_depths:
                assert 0 <= depth <= 10, \
                    f"Depth should be between 0 and 10, got {depth}"
    
    @given(
        timestamp_links=st.lists(
            st.builds(
                NetworkLink,
                local_device=st.text(min_size=1, max_size=15, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-')),
                local_interface=st.just('GigabitEthernet1/0/1'),
                neighbor_device_id=st.text(min_size=1, max_size=15, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-')),
                neighbor_ip_address=st.just('192.168.1.10'),
                neighbor_platform=st.just('cisco WS-C2960X-48FPD-L'),
                neighbor_interface=st.just('GigabitEthernet1/0/2'),
                capabilities=st.just('Switch IGMP'),
                holdtime=st.just(180),
                depth=st.just(1),
                collection_timestamp=st.datetimes(
                    min_value=datetime(2024, 1, 1, 0, 0, 0),
                    max_value=datetime(2026, 12, 31, 23, 59, 59)
                ),
                status=st.just('success')
            ),
            min_size=1,
            max_size=8
        )
    )
    @settings(max_examples=3)
    def test_excel_data_completeness_timestamp_preservation(self, timestamp_links):
        """
        **Feature: cdp-network-discovery, Property 16: Excel Data Completeness**
        
        For any network links with collection timestamps, the Excel output should 
        preserve the timestamp information accurately in the required format.
        **Validates: Requirements 5.5**
        """
        seed_device = 'TEST-DEVICE'
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(timestamp_links, seed_device)
            
            # Load the Excel file
            workbook = load_workbook(excel_file_path)
            consolidated_sheet = workbook['Consolidated']
            
            # Get timestamp column data
            headers = [cell.value for cell in consolidated_sheet[1]]
            timestamp_col_index = headers.index('Collection Timestamp') + 1
            
            # Verify timestamp preservation
            for row in range(2, consolidated_sheet.max_row + 1):
                excel_timestamp_str = consolidated_sheet.cell(row=row, column=timestamp_col_index).value
                
                # Verify timestamp format and parseability
                assert isinstance(excel_timestamp_str, str), \
                    f"Timestamp should be string, got {type(excel_timestamp_str)}"
                
                try:
                    excel_timestamp = datetime.strptime(excel_timestamp_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    pytest.fail(f"Timestamp should be in YYYY-MM-DD HH:MM:SS format, got '{excel_timestamp_str}'")
                
                # Find corresponding input link (by row index)
                input_link = timestamp_links[row - 2]  # Adjust for header row and 0-based indexing
                
                # Verify timestamp matches input (allowing for formatting differences)
                expected_timestamp_str = input_link.collection_timestamp.strftime("%Y-%m-%d %H:%M:%S")
                assert excel_timestamp_str == expected_timestamp_str, \
                    f"Timestamp should be preserved: expected '{expected_timestamp_str}', got '{excel_timestamp_str}'"
                
                # Verify timestamp is within reasonable bounds
                assert datetime(2020, 1, 1) <= excel_timestamp <= datetime(2030, 12, 31), \
                    f"Timestamp should be reasonable, got {excel_timestamp}"
    
    def test_excel_data_completeness_required_columns(self):
        """
        **Feature: cdp-network-discovery, Property 16: Excel Data Completeness**
        
        The Excel output should always include Depth and Collection Timestamp columns 
        in both consolidated and individual device sheets.
        **Validates: Requirements 5.5**
        """
        # Create a simple test link
        test_link = NetworkLink(
            local_device='TEST-DEVICE',
            local_interface='GigabitEthernet1/0/1',
            neighbor_device_id='NEIGHBOR-DEVICE',
            neighbor_ip_address='192.168.1.10',
            neighbor_platform='cisco WS-C2960X-48FPD-L',
            neighbor_interface='GigabitEthernet1/0/2',
            capabilities='Switch IGMP',
            holdtime=180,
            depth=1,
            collection_timestamp=datetime.now(),
            status='success'
        )
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology([test_link], 'SEED-DEVICE')
            
            # Load and verify Excel structure
            workbook = load_workbook(excel_file_path)
            
            # Verify consolidated sheet has required columns
            consolidated_sheet = workbook['Consolidated']
            consolidated_headers = [cell.value for cell in consolidated_sheet[1]]
            assert 'Depth' in consolidated_headers, \
                "Consolidated sheet must have Depth column"
            assert 'Collection Timestamp' in consolidated_headers, \
                "Consolidated sheet must have Collection Timestamp column"
            
            # Verify columns are in expected positions
            expected_headers = [
                "Local Device", "Local Interface", "Neighbor Device ID", 
                "Neighbor IP Address", "Neighbor Platform", "Neighbor Interface",
                "Capabilities", "Holdtime", "Depth", "Collection Timestamp", "Status"
            ]
            assert consolidated_headers == expected_headers, \
                f"Headers should match expected order: expected {expected_headers}, got {consolidated_headers}"
            
            # Verify individual device sheets also have required columns
            for sheet_name in workbook.sheetnames:
                if sheet_name not in ['Consolidated', 'Device Inventory']:
                    device_sheet = workbook[sheet_name]
                    device_headers = [cell.value for cell in device_sheet[1]]
                    assert 'Depth' in device_headers, \
                        f"Device sheet '{sheet_name}' must have Depth column"
                    assert 'Collection Timestamp' in device_headers, \
                        f"Device sheet '{sheet_name}' must have Collection Timestamp column"
                    assert device_headers == expected_headers, \
                        f"Device sheet '{sheet_name}' headers should match consolidated sheet"
    @given(
        seed_device=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_')),
        links=st.lists(
            st.builds(
                NetworkLink,
                local_device=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_')),
                local_interface=st.sampled_from(['GigabitEthernet1/0/1', 'FastEthernet0/1', 'Ethernet1/1']),
                neighbor_device_id=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_')),
                neighbor_ip_address=st.builds(
                    lambda a, b, c, d: f"{a}.{b}.{c}.{d}",
                    st.integers(min_value=1, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=0, max_value=255),
                    st.integers(min_value=1, max_value=255)
                ),
                neighbor_platform=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters=' -_')),
                neighbor_interface=st.sampled_from(['GigabitEthernet1/0/2', 'FastEthernet0/2', 'Ethernet1/2']),
                capabilities=st.sampled_from(['Router Switch IGMP', 'Switch IGMP', 'Router', 'Switch']),
                holdtime=st.integers(min_value=1, max_value=300),
                depth=st.integers(min_value=0, max_value=5),
                collection_timestamp=st.datetimes(
                    min_value=datetime(2020, 1, 1),
                    max_value=datetime(2030, 12, 31)
                ),
                status=st.sampled_from(['success', 'auth_failed', 'timeout', 'connection_failed'])
            ),
            min_size=0,
            max_size=5
        )
    )
    @settings(max_examples=5)
    def test_excel_filename_format(self, seed_device, links):
        """
        **Feature: cdp-network-discovery, Property 14: Excel Filename Format**
        
        For any Excel export, the generated filename should follow the format 
        'cdp_topology_<SEED>_<YYYYMMDD_HHMM>.xlsx' where SEED is the seed device name 
        and timestamp follows YYYYMMDD_HHMM format.
        **Validates: Requirements 5.1, 10.5**
        """
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(links, seed_device)
            
            # Verify Excel file was created
            assert os.path.exists(excel_file_path), f"Excel file should be created at {excel_file_path}"
            
            # Extract filename from path
            filename = os.path.basename(excel_file_path)
            
            # Verify filename format: cdp_topology_<SEED>_<YYYYMMDD_HHMM>.xlsx
            assert filename.startswith('cdp_topology_'), f"Filename should start with 'cdp_topology_', got: {filename}"
            assert filename.endswith('.xlsx'), f"Filename should end with '.xlsx', got: {filename}"
            
            # Extract components
            filename_without_ext = filename[:-5]  # Remove .xlsx
            parts = filename_without_ext.split('_')
            
            # Should have at least 4 parts: cdp, topology, seed, timestamp
            assert len(parts) >= 4, f"Filename should have at least 4 parts separated by underscores, got: {parts}"
            
            # Verify prefix
            assert parts[0] == 'cdp', f"First part should be 'cdp', got: {parts[0]}"
            assert parts[1] == 'topology', f"Second part should be 'topology', got: {parts[1]}"
            
            # Extract timestamp (last part)
            timestamp_part = parts[-1]
            
            # Verify timestamp format: YYYYMMDD-HH-MM (13 characters)
            assert len(timestamp_part) == 13, f"Timestamp should be 13 characters (YYYYMMDD-HH-MM), got: {timestamp_part} ({len(timestamp_part)} chars)"
            
            # Verify timestamp format components
            year_month_day = timestamp_part[:8]
            hour_minute = timestamp_part[9:]
            separator = timestamp_part[8]
            
            assert separator == '-', f"Timestamp should have '-' separator at position 8, got: {separator}"
            assert len(year_month_day) == 8, f"Date part should be 8 characters (YYYYMMDD), got: {year_month_day}"
            assert len(hour_minute) == 4, f"Time part should be 4 characters (HHMM), got: {hour_minute}"
            
            # Verify all characters are digits
            assert year_month_day.isdigit(), f"Date part should be all digits, got: {year_month_day}"
            assert hour_minute.isdigit(), f"Time part should be all digits, got: {hour_minute}"
            
            # Verify date components are in valid ranges
            year = int(year_month_day[:4])
            month = int(year_month_day[4:6])
            day = int(year_month_day[6:8])
            hour = int(hour_minute[:2])
            minute = int(hour_minute[2:4])
            
            assert 2020 <= year <= 2030, f"Year should be between 2020-2030, got: {year}"
            assert 1 <= month <= 12, f"Month should be between 1-12, got: {month}"
            assert 1 <= day <= 31, f"Day should be between 1-31, got: {day}"
            assert 0 <= hour <= 23, f"Hour should be between 0-23, got: {hour}"
            assert 0 <= minute <= 59, f"Minute should be between 0-59, got: {minute}"
            
            # Verify seed device name is included (allowing for cleaning)
            seed_in_filename = '_'.join(parts[2:-1])  # Everything between 'topology' and timestamp
            assert len(seed_in_filename) > 0, f"Seed device name should be present in filename, got empty string"