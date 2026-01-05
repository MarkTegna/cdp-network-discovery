"""
Property-based tests for error status documentation functionality.

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, assume, settings
from datetime import datetime
from pathlib import Path
import tempfile
import os

from cdp_walker.network.network_walker import NetworkWalker, NetworkLink
from cdp_walker.export.excel_exporter import ExcelExporter
from openpyxl import load_workbook


class TestErrorStatusDocumentationProperties:
    """Property-based tests for error status documentation in Excel output."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.auth_params = {
            'username': 'testuser',
            'password': 'testpass',
            'timeout': 30,
            'session_timeout': 60,
            'banner_timeout': 15,
            'conn_timeout': 10
        }
    
    @given(
        failed_devices=st.lists(
            st.tuples(
                st.sampled_from(['192.168.1.10', '192.168.1.20', '192.168.1.30', '10.0.0.5', '172.16.0.10']),
                st.sampled_from(['auth_failed', 'timeout', 'connection_failed', 'unreachable', 'cdp_collection_failed'])
            ),
            min_size=1,
            max_size=5,
            unique_by=lambda x: x[0]  # Unique by IP address
        ),
        seed_device=st.sampled_from(['192.168.1.1', '10.0.0.1', '172.16.0.1']),
        successful_devices=st.lists(
            st.sampled_from(['192.168.1.100', '192.168.1.101', '10.0.0.100']),
            min_size=0,
            max_size=3,
            unique=True
        )
    )
    @settings(max_examples=3)
    def test_error_status_documentation_in_excel(self, failed_devices, seed_device, successful_devices):
        """
        **Feature: cdp-network-discovery, Property 20: Error Status Documentation**
        
        For any network discovery session with failed devices, the Excel output should 
        include error status information for all failed devices.
        **Validates: Requirements 8.5**
        """
        # Create a mix of successful and failed network links
        links = []
        
        # Add successful links
        for i, device_ip in enumerate(successful_devices):
            link = NetworkLink(
                local_device=f'DEVICE-{i+1:02d}',
                local_interface=f'GigabitEthernet1/0/{i+1}',
                neighbor_device_id=f'NEIGHBOR-{i+1:02d}',
                neighbor_ip_address=device_ip,
                neighbor_platform='cisco WS-C2960X-48FPD-L',
                neighbor_interface=f'GigabitEthernet1/0/{i+10}',
                capabilities='Switch IGMP',
                holdtime=180,
                depth=i,
                collection_timestamp=datetime.now(),
                status='success'
            )
            links.append(link)
        
        # Add failed links with various error statuses
        for i, (device_ip, error_status) in enumerate(failed_devices):
            failed_link = NetworkLink(
                local_device=seed_device,
                local_interface=f'GigabitEthernet1/0/{i+20}',
                neighbor_device_id=f'FAILED-DEVICE-{i+1:02d}',
                neighbor_ip_address=device_ip,
                neighbor_platform='',  # Empty for failed devices
                neighbor_interface='',  # Empty for failed devices
                capabilities='',  # Empty for failed devices
                holdtime=0,  # Zero for failed devices
                depth=1,
                collection_timestamp=datetime.now(),
                status=error_status
            )
            links.append(failed_link)
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(links, seed_device)
            
            # Verify Excel file was created
            assert os.path.exists(excel_file_path), f"Excel file should be created at {excel_file_path}"
            
            # Load the Excel file and verify error status documentation
            workbook = load_workbook(excel_file_path)
            
            # Check consolidated sheet
            assert 'Consolidated' in workbook.sheetnames, "Consolidated sheet should exist"
            consolidated_sheet = workbook['Consolidated']
            
            # Verify headers include Status column
            headers = [cell.value for cell in consolidated_sheet[1]]
            assert 'Status' in headers, "Status column should be present in headers"
            status_col_index = headers.index('Status') + 1  # Excel is 1-indexed
            
            # Verify all links are documented with their status
            documented_statuses = []
            for row in range(2, consolidated_sheet.max_row + 1):  # Skip header row
                status_value = consolidated_sheet.cell(row=row, column=status_col_index).value
                documented_statuses.append(status_value)
            
            # Verify that all failed devices have their error status documented
            expected_failed_statuses = [status for _, status in failed_devices]
            for expected_status in expected_failed_statuses:
                assert expected_status in documented_statuses, \
                    f"Error status '{expected_status}' should be documented in Excel output"
            
            # Verify that successful devices have success status documented
            if successful_devices:
                assert 'success' in documented_statuses, \
                    "Success status should be documented for successful devices"
            
            # Verify that no status field is empty or None for any link
            for status in documented_statuses:
                assert status is not None, "Status field should not be None"
                assert isinstance(status, str), f"Status should be string, got {type(status)}"
                assert len(status.strip()) > 0, "Status field should not be empty"
            
            # Verify that error statuses are meaningful and not generic
            failed_statuses_in_excel = [status for status in documented_statuses if status != 'success']
            for status in failed_statuses_in_excel:
                # Error status should be descriptive
                assert status in ['auth_failed', 'timeout', 'connection_failed', 'unreachable', 'cdp_collection_failed'], \
                    f"Error status '{status}' should be a recognized error type"
            
            # Verify that the number of documented links matches input
            assert len(documented_statuses) == len(links), \
                f"Should document {len(links)} links, but found {len(documented_statuses)}"
            
            # Verify individual device sheets also contain error status information
            for device_name in workbook.sheetnames:
                if device_name not in ['Consolidated', 'Device Inventory']:
                    device_sheet = workbook[device_name]
                    if device_sheet.max_row > 1:  # Has data beyond headers
                        device_headers = [cell.value for cell in device_sheet[1]]
                        assert 'Status' in device_headers, \
                            f"Device sheet '{device_name}' should have Status column"
                        
                        device_status_col = device_headers.index('Status') + 1
                        for row in range(2, device_sheet.max_row + 1):
                            device_status = device_sheet.cell(row=row, column=device_status_col).value
                            assert device_status is not None, \
                                f"Device sheet '{device_name}' should have status for all rows"
                            assert isinstance(device_status, str) and len(device_status.strip()) > 0, \
                                f"Device sheet '{device_name}' should have meaningful status values"
    
    @given(
        error_types=st.lists(
            st.sampled_from(['auth_failed', 'timeout', 'connection_failed', 'unreachable', 'cdp_collection_failed']),
            min_size=1,
            max_size=5
        ),
        seed_device=st.sampled_from(['CORE-SWITCH', 'MAIN-ROUTER', 'ACCESS-SW01'])
    )
    @settings(max_examples=3)
    def test_error_status_completeness_in_excel(self, error_types, seed_device):
        """
        **Feature: cdp-network-discovery, Property 20: Error Status Documentation**
        
        For any set of error types encountered during discovery, all error types should 
        be properly documented in the Excel output with descriptive status values.
        **Validates: Requirements 8.5**
        """
        # Create failed links for each error type
        links = []
        for i, error_type in enumerate(error_types):
            failed_link = NetworkLink(
                local_device=seed_device,
                local_interface=f'GigabitEthernet1/0/{i+1}',
                neighbor_device_id=f'FAILED-{error_type.upper()}-{i+1:02d}',
                neighbor_ip_address=f'192.168.1.{10+i}',
                neighbor_platform='',
                neighbor_interface='',
                capabilities='',
                holdtime=0,
                depth=1,
                collection_timestamp=datetime.now(),
                status=error_type
            )
            links.append(failed_link)
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(links, seed_device)
            
            # Load the Excel file
            workbook = load_workbook(excel_file_path)
            consolidated_sheet = workbook['Consolidated']
            
            # Get status column data
            headers = [cell.value for cell in consolidated_sheet[1]]
            status_col_index = headers.index('Status') + 1
            
            documented_error_types = set()
            for row in range(2, consolidated_sheet.max_row + 1):
                status_value = consolidated_sheet.cell(row=row, column=status_col_index).value
                if status_value != 'success':
                    documented_error_types.add(status_value)
            
            # Verify all error types are documented
            for error_type in error_types:
                assert error_type in documented_error_types, \
                    f"Error type '{error_type}' should be documented in Excel output"
            
            # Verify error types are preserved exactly (no truncation or modification)
            for error_type in documented_error_types:
                assert error_type in ['auth_failed', 'timeout', 'connection_failed', 'unreachable', 'cdp_collection_failed'], \
                    f"Documented error type '{error_type}' should be a valid error status"
    
    @given(
        mixed_results=st.lists(
            st.tuples(
                st.sampled_from(['success', 'auth_failed', 'timeout', 'connection_failed']),
                st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_'))
            ),
            min_size=2,
            max_size=10
        )
    )
    @settings(max_examples=3)
    def test_error_status_mixed_results_documentation(self, mixed_results):
        """
        **Feature: cdp-network-discovery, Property 20: Error Status Documentation**
        
        For any network discovery with mixed successful and failed results, the Excel 
        output should accurately document the status of each device without losing 
        information about failures.
        **Validates: Requirements 8.5**
        """
        # Create links with mixed success/failure results
        links = []
        for i, (status, device_suffix) in enumerate(mixed_results):
            if status == 'success':
                link = NetworkLink(
                    local_device=f'DEVICE-{device_suffix}',
                    local_interface=f'GigabitEthernet1/0/{i+1}',
                    neighbor_device_id=f'NEIGHBOR-{device_suffix}',
                    neighbor_ip_address=f'192.168.1.{10+i}',
                    neighbor_platform='cisco WS-C2960X-48FPD-L',
                    neighbor_interface=f'GigabitEthernet1/0/{i+10}',
                    capabilities='Switch IGMP',
                    holdtime=180,
                    depth=i % 3,  # Vary depth
                    collection_timestamp=datetime.now(),
                    status=status
                )
            else:
                link = NetworkLink(
                    local_device=f'DEVICE-{device_suffix}',
                    local_interface=f'GigabitEthernet1/0/{i+1}',
                    neighbor_device_id=f'FAILED-{device_suffix}',
                    neighbor_ip_address=f'192.168.1.{10+i}',
                    neighbor_platform='',
                    neighbor_interface='',
                    capabilities='',
                    holdtime=0,
                    depth=i % 3,
                    collection_timestamp=datetime.now(),
                    status=status
                )
            links.append(link)
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology(links, 'SEED-DEVICE')
            
            # Load and verify Excel content
            workbook = load_workbook(excel_file_path)
            consolidated_sheet = workbook['Consolidated']
            
            # Extract all documented statuses
            headers = [cell.value for cell in consolidated_sheet[1]]
            status_col_index = headers.index('Status') + 1
            
            documented_statuses = []
            for row in range(2, consolidated_sheet.max_row + 1):
                status_value = consolidated_sheet.cell(row=row, column=status_col_index).value
                documented_statuses.append(status_value)
            
            # Verify that the distribution of statuses matches input
            input_statuses = [status for status, _ in mixed_results]
            input_status_counts = {status: input_statuses.count(status) for status in set(input_statuses)}
            documented_status_counts = {status: documented_statuses.count(status) for status in set(documented_statuses)}
            
            for status, expected_count in input_status_counts.items():
                actual_count = documented_status_counts.get(status, 0)
                assert actual_count == expected_count, \
                    f"Status '{status}' should appear {expected_count} times, but appears {actual_count} times in Excel"
            
            # Verify no status information is lost
            assert len(documented_statuses) == len(mixed_results), \
                f"Should document {len(mixed_results)} statuses, but found {len(documented_statuses)}"
            
            # Verify that failed devices don't have success status and vice versa
            for i, (expected_status, _) in enumerate(mixed_results):
                actual_status = documented_statuses[i]
                assert actual_status == expected_status, \
                    f"Link {i} should have status '{expected_status}', but has '{actual_status}'"
    
    def test_error_status_documentation_required_columns(self):
        """
        **Feature: cdp-network-discovery, Property 20: Error Status Documentation**
        
        The Excel output should always include a Status column in both consolidated 
        and individual device sheets to document error status information.
        **Validates: Requirements 8.5**
        """
        # Create a simple failed link
        failed_link = NetworkLink(
            local_device='TEST-DEVICE',
            local_interface='GigabitEthernet1/0/1',
            neighbor_device_id='FAILED-NEIGHBOR',
            neighbor_ip_address='192.168.1.10',
            neighbor_platform='',
            neighbor_interface='',
            capabilities='',
            holdtime=0,
            depth=1,
            collection_timestamp=datetime.now(),
            status='connection_failed'
        )
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology([failed_link], 'SEED-DEVICE')
            
            # Load and verify Excel structure
            workbook = load_workbook(excel_file_path)
            
            # Verify consolidated sheet has Status column
            consolidated_sheet = workbook['Consolidated']
            consolidated_headers = [cell.value for cell in consolidated_sheet[1]]
            assert 'Status' in consolidated_headers, \
                "Consolidated sheet must have Status column for error documentation"
            
            # Verify Status column is at the expected position (last column)
            assert consolidated_headers[-1] == 'Status', \
                "Status column should be the last column in consolidated sheet"
            
            # Verify individual device sheets also have Status column
            for sheet_name in workbook.sheetnames:
                if sheet_name not in ['Consolidated', 'Device Inventory']:
                    device_sheet = workbook[sheet_name]
                    device_headers = [cell.value for cell in device_sheet[1]]
                    assert 'Status' in device_headers, \
                        f"Device sheet '{sheet_name}' must have Status column for error documentation"
                    assert device_headers[-1] == 'Status', \
                        f"Status column should be the last column in device sheet '{sheet_name}'"
    
    @given(
        error_status=st.sampled_from(['auth_failed', 'timeout', 'connection_failed', 'unreachable', 'cdp_collection_failed'])
    )
    @settings(max_examples=3)
    def test_error_status_documentation_no_data_loss(self, error_status):
        """
        **Feature: cdp-network-discovery, Property 20: Error Status Documentation**
        
        For any error status, the Excel export process should preserve the exact error 
        status without modification, truncation, or data loss.
        **Validates: Requirements 8.5**
        """
        # Create failed link with specific error status
        failed_link = NetworkLink(
            local_device='SOURCE-DEVICE',
            local_interface='GigabitEthernet1/0/5',
            neighbor_device_id='TARGET-DEVICE',
            neighbor_ip_address='192.168.1.50',
            neighbor_platform='',
            neighbor_interface='',
            capabilities='',
            holdtime=0,
            depth=2,
            collection_timestamp=datetime.now(),
            status=error_status
        )
        
        # Create temporary directory for Excel output
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create Excel exporter
            exporter = ExcelExporter(output_dir=temp_dir)
            
            # Export topology to Excel
            excel_file_path = exporter.export_topology([failed_link], 'SEED-DEVICE')
            
            # Load and verify exact status preservation
            workbook = load_workbook(excel_file_path)
            consolidated_sheet = workbook['Consolidated']
            
            # Get the status value from Excel
            headers = [cell.value for cell in consolidated_sheet[1]]
            status_col_index = headers.index('Status') + 1
            documented_status = consolidated_sheet.cell(row=2, column=status_col_index).value
            
            # Verify exact preservation of error status
            assert documented_status == error_status, \
                f"Error status should be preserved exactly: expected '{error_status}', got '{documented_status}'"
            
            # Verify status is stored as string (not modified by Excel)
            assert isinstance(documented_status, str), \
                f"Error status should be stored as string, got {type(documented_status)}"
            
            # Verify no whitespace issues
            assert documented_status.strip() == error_status, \
                f"Error status should not have extra whitespace: '{documented_status}'"
            
            # Verify case preservation
            assert documented_status == error_status, \
                f"Error status case should be preserved: expected '{error_status}', got '{documented_status}'"