#!/usr/bin/env python3
"""
Unit tests for Excel export functionality.

Tests sheet creation, formatting, data population, file writing,
and various network topologies and error scenarios.

Author: Mark Oldham
Requirements: 5.1, 5.2, 5.3, 5.4, 5.5
"""

import unittest
import tempfile
import shutil
import os
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from cdp_walker.export.excel_exporter import ExcelExporter
from cdp_walker.network.network_walker import NetworkLink, DeviceInventory

# Import openpyxl for validation
try:
    from openpyxl import load_workbook
    from openpyxl.styles import Font
except ImportError:
    load_workbook = None


class TestExcelExporter(unittest.TestCase):
    """Unit tests for ExcelExporter class."""

    def setUp(self):
        """Set up test fixtures."""
        # Create temporary directory for test outputs
        self.temp_dir = tempfile.mkdtemp()
        self.test_output_dir = Path(self.temp_dir) / "test_reports"
        
        # Sample network links for testing
        self.sample_links = [
            NetworkLink(
                local_device="CORE-SW01",
                local_interface="GigabitEthernet1/0/1",
                neighbor_device_id="ACCESS-SW01.domain.com",
                neighbor_ip_address="192.168.1.10",
                neighbor_platform="cisco WS-C2960X-48FPD-L",
                neighbor_interface="GigabitEthernet1/0/48",
                capabilities="Switch IGMP",
                holdtime=120,
                depth=0,
                collection_timestamp=datetime(2026, 1, 2, 10, 30, 0),
                status="success"
            ),
            NetworkLink(
                local_device="ACCESS-SW01",
                local_interface="GigabitEthernet1/0/48",
                neighbor_device_id="CORE-SW01.domain.com",
                neighbor_ip_address="192.168.1.1",
                neighbor_platform="cisco WS-C3850-48P",
                neighbor_interface="GigabitEthernet1/0/1",
                capabilities="Switch IGMP",
                holdtime=180,
                depth=1,
                collection_timestamp=datetime(2026, 1, 2, 10, 31, 0),
                status="success"
            ),
            NetworkLink(
                local_device="ACCESS-SW01",
                local_interface="GigabitEthernet1/0/1",
                neighbor_device_id="ROUTER-01.domain.com",
                neighbor_ip_address="192.168.1.254",
                neighbor_platform="cisco ISR4331/K9",
                neighbor_interface="GigabitEthernet0/0/1",
                capabilities="Router Switch IGMP",
                holdtime=150,
                depth=1,
                collection_timestamp=datetime(2026, 1, 2, 10, 31, 30),
                status="success"
            )
        ]
        
        # Sample device inventory for testing
        self.sample_inventory = [
            DeviceInventory(
                hostname="CORE-SW01",
                ip_address="192.168.1.1",
                platform="cisco WS-C3850-48P",
                hardware_model="WS-C3850-48P",
                serial_number="FCW1234A001",
                software_version="16.12.04",
                ios_version="16.12.04",
                last_reload_reason="PowerOn",
                system_restart_time="2025-12-01 08:00:00",
                uptime="32 days, 2 hours, 30 minutes",
                capabilities="Switch IGMP",
                collection_timestamp=datetime(2026, 1, 2, 10, 30, 0),
                depth=0,
                status="success"
            ),
            DeviceInventory(
                hostname="ACCESS-SW01",
                ip_address="192.168.1.10",
                platform="cisco WS-C2960X-48FPD-L",
                hardware_model="WS-C2960X-48FPD-L",
                serial_number="FCW5678B002",
                software_version="15.2(7)E3",
                ios_version="15.2(7)E3",
                last_reload_reason="Reload Command",
                system_restart_time="2025-12-15 14:30:00",
                uptime="18 days, 20 hours, 0 minutes",
                capabilities="Switch IGMP",
                collection_timestamp=datetime(2026, 1, 2, 10, 31, 0),
                depth=1,
                status="success"
            )
        ]

    def tearDown(self):
        """Clean up test fixtures."""
        # Remove temporary directory
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_exporter_initialization_default_output_dir(self):
        """Test ExcelExporter initialization with default output directory."""
        exporter = ExcelExporter()
        
        self.assertEqual(exporter.output_path, None)
        self.assertEqual(exporter.output_dir, Path("./reports"))
        self.assertIsNotNone(exporter.logger)

    def test_exporter_initialization_custom_output_dir(self):
        """Test ExcelExporter initialization with custom output directory."""
        custom_dir = str(self.test_output_dir)
        exporter = ExcelExporter(output_dir=custom_dir)
        
        self.assertEqual(exporter.output_path, None)
        self.assertEqual(exporter.output_dir, Path(custom_dir))
        self.assertTrue(self.test_output_dir.exists())

    def test_exporter_initialization_specific_output_path(self):
        """Test ExcelExporter initialization with specific output path."""
        output_path = str(self.test_output_dir / "specific_output.xlsx")
        exporter = ExcelExporter(output_path=output_path)
        
        self.assertEqual(exporter.output_path, output_path)

    def test_ensure_output_directory_creation(self):
        """Test output directory creation functionality."""
        test_dir = Path(self.temp_dir) / "new_directory"
        self.assertFalse(test_dir.exists())
        
        exporter = ExcelExporter()
        exporter._ensure_output_directory(test_dir)
        
        self.assertTrue(test_dir.exists())

    def test_ensure_output_directory_permission_error(self):
        """Test output directory creation with permission error."""
        exporter = ExcelExporter()
        
        # Mock Path.mkdir to raise PermissionError
        with patch.object(Path, 'mkdir', side_effect=PermissionError("Access denied")):
            with self.assertRaises(PermissionError):
                exporter._ensure_output_directory(Path("/invalid/path"))

    def test_clean_filename_invalid_characters(self):
        """Test filename cleaning for Windows compatibility."""
        exporter = ExcelExporter()
        
        # Test invalid characters
        dirty_filename = 'device<>:"/\\|?*name'
        clean_filename = exporter._clean_filename(dirty_filename)
        
        self.assertEqual(clean_filename, "device_________name")
        self.assertNotIn('<', clean_filename)
        self.assertNotIn('>', clean_filename)
        self.assertNotIn(':', clean_filename)

    def test_clean_filename_length_limit(self):
        """Test filename length limiting."""
        exporter = ExcelExporter()
        
        # Test long filename
        long_filename = "a" * 100
        clean_filename = exporter._clean_filename(long_filename)
        
        self.assertEqual(len(clean_filename), 50)

    def test_clean_sheet_name_invalid_characters(self):
        """Test sheet name cleaning for Excel compatibility."""
        exporter = ExcelExporter()
        
        # Test invalid characters for Excel sheets
        dirty_sheet_name = 'device[]:*?/\\name'
        clean_sheet_name = exporter._clean_sheet_name(dirty_sheet_name)
        
        self.assertEqual(clean_sheet_name, "device_______name")

    def test_clean_sheet_name_length_limit(self):
        """Test sheet name length limiting (Excel 31 character limit)."""
        exporter = ExcelExporter()
        
        # Test long sheet name
        long_sheet_name = "a" * 50
        clean_sheet_name = exporter._clean_sheet_name(long_sheet_name)
        
        self.assertEqual(len(clean_sheet_name), 31)

    def test_clean_sheet_name_empty_fallback(self):
        """Test sheet name fallback for empty names."""
        exporter = ExcelExporter()
        
        clean_sheet_name = exporter._clean_sheet_name("")
        self.assertEqual(clean_sheet_name, "Device")

    @unittest.skipIf(load_workbook is None, "openpyxl not available for validation")
    def test_export_topology_basic_functionality(self):
        """Test basic Excel export functionality."""
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        
        # Export topology
        output_file = exporter.export_topology(self.sample_links, "CORE-SW01")
        
        # Verify file was created
        self.assertTrue(os.path.exists(output_file))
        
        # Load and validate workbook
        workbook = load_workbook(output_file)
        
        # Check that consolidated sheet exists
        self.assertIn("Consolidated", workbook.sheetnames)
        
        # Check individual device sheets
        expected_devices = {"CORE-SW01", "ACCESS-SW01"}
        for device in expected_devices:
            # Sheet names might be cleaned, so check if any sheet contains the device name
            device_sheet_exists = any(device in sheet_name for sheet_name in workbook.sheetnames)
            self.assertTrue(device_sheet_exists, f"Device sheet for {device} not found")

    @unittest.skipIf(load_workbook is None, "openpyxl not available for validation")
    def test_export_topology_with_device_inventory(self):
        """Test Excel export with device inventory sheet."""
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        
        # Export topology with inventory
        output_file = exporter.export_topology(
            self.sample_links, 
            "CORE-SW01", 
            device_inventory=self.sample_inventory
        )
        
        # Verify file was created
        self.assertTrue(os.path.exists(output_file))
        
        # Load and validate workbook
        workbook = load_workbook(output_file)
        
        # Check that device inventory sheet exists
        self.assertIn("Device Inventory", workbook.sheetnames)
        
        # Validate inventory sheet content
        inventory_sheet = workbook["Device Inventory"]
        
        # Check headers
        expected_headers = [
            "Hostname", "IP Address", "Platform", "Hardware Model", "Serial Number",
            "Software Version", "IOS Version", "Last Reload Reason", "System Restart Time",
            "Uptime", "Capabilities", 
            "Collection Timestamp", "Depth", "Status"
        ]
        
        for col, expected_header in enumerate(expected_headers, 1):
            actual_header = inventory_sheet.cell(row=1, column=col).value
            self.assertEqual(actual_header, expected_header)

    @unittest.skipIf(load_workbook is None, "openpyxl not available for validation")
    def test_consolidated_sheet_content(self):
        """Test consolidated sheet data population."""
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        
        # Export topology
        output_file = exporter.export_topology(self.sample_links, "CORE-SW01")
        
        # Load workbook and get consolidated sheet
        workbook = load_workbook(output_file)
        consolidated_sheet = workbook["Consolidated"]
        
        # Check headers
        expected_headers = [
            "Local Device", "Local Interface", "Neighbor Device ID", 
            "Neighbor IP Address", "Neighbor Platform", "Neighbor Interface",
            "Capabilities", "Holdtime", "Depth", "Collection Timestamp", "Status"
        ]
        
        for col, expected_header in enumerate(expected_headers, 1):
            actual_header = consolidated_sheet.cell(row=1, column=col).value
            self.assertEqual(actual_header, expected_header)
        
        # Check data rows
        self.assertEqual(consolidated_sheet.max_row, len(self.sample_links) + 1)  # +1 for header
        
        # Verify first data row
        first_link = self.sample_links[0]
        self.assertEqual(consolidated_sheet.cell(row=2, column=1).value, first_link.local_device)
        self.assertEqual(consolidated_sheet.cell(row=2, column=2).value, first_link.local_interface)
        self.assertEqual(consolidated_sheet.cell(row=2, column=3).value, first_link.neighbor_device_id)

    @unittest.skipIf(load_workbook is None, "openpyxl not available for validation")
    def test_worksheet_formatting(self):
        """Test worksheet formatting (bold headers, autofilter)."""
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        
        # Export topology
        output_file = exporter.export_topology(self.sample_links, "CORE-SW01")
        
        # Load workbook and get consolidated sheet
        workbook = load_workbook(output_file)
        consolidated_sheet = workbook["Consolidated"]
        
        # Check that headers are bold
        for col in range(1, 12):  # 11 columns in consolidated sheet
            header_cell = consolidated_sheet.cell(row=1, column=col)
            self.assertTrue(header_cell.font.bold, f"Header in column {col} should be bold")
        
        # Check that autofilter is applied
        self.assertIsNotNone(consolidated_sheet.auto_filter.ref)

    def test_filename_generation_with_timestamp(self):
        """Test filename generation with timestamp format."""
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        
        # Mock datetime to control timestamp
        with patch('cdp_walker.export.excel_exporter.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2026, 1, 2, 14, 30, 45)
            mock_datetime.strftime = datetime.strftime
            
            output_file = exporter.export_topology(self.sample_links, "CORE-SW01")
            
            # Check filename format
            expected_filename = "cdp_walk_CORE-SW01_20260102-14-30.xlsx"
            self.assertTrue(output_file.endswith(expected_filename))

    def test_export_with_error_status_links(self):
        """Test export with links containing error statuses."""
        # Create links with various error statuses
        error_links = [
            NetworkLink(
                local_device="FAILED-DEVICE",
                local_interface="",
                neighbor_device_id="",
                neighbor_ip_address="",
                neighbor_platform="",
                neighbor_interface="",
                capabilities="",
                holdtime=0,
                depth=1,
                collection_timestamp=datetime(2026, 1, 2, 10, 30, 0),
                status="auth_failed"
            ),
            NetworkLink(
                local_device="TIMEOUT-DEVICE",
                local_interface="",
                neighbor_device_id="",
                neighbor_ip_address="",
                neighbor_platform="",
                neighbor_interface="",
                capabilities="",
                holdtime=0,
                depth=1,
                collection_timestamp=datetime(2026, 1, 2, 10, 30, 0),
                status="timeout"
            )
        ]
        
        all_links = self.sample_links + error_links
        
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        output_file = exporter.export_topology(all_links, "CORE-SW01")
        
        # Verify file was created
        self.assertTrue(os.path.exists(output_file))

    def test_export_empty_links_list(self):
        """Test export with empty links list."""
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        
        # Export with empty links
        output_file = exporter.export_topology([], "CORE-SW01")
        
        # Verify file was created
        self.assertTrue(os.path.exists(output_file))

    def test_export_single_device_topology(self):
        """Test export with single device topology."""
        single_link = [self.sample_links[0]]
        
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        output_file = exporter.export_topology(single_link, "CORE-SW01")
        
        # Verify file was created
        self.assertTrue(os.path.exists(output_file))

    def test_export_large_network_topology(self):
        """Test export with large network topology (simulated)."""
        # Create a larger set of links
        large_links = []
        for i in range(50):
            link = NetworkLink(
                local_device=f"DEVICE-{i:02d}",
                local_interface=f"GigabitEthernet1/0/{i % 48 + 1}",
                neighbor_device_id=f"NEIGHBOR-{i:02d}.domain.com",
                neighbor_ip_address=f"192.168.{i // 254}.{i % 254 + 1}",
                neighbor_platform="cisco WS-C2960X-48FPD-L",
                neighbor_interface=f"GigabitEthernet1/0/{(i + 1) % 48 + 1}",
                capabilities="Switch IGMP",
                holdtime=120 + (i % 60),
                depth=i % 3,
                collection_timestamp=datetime(2026, 1, 2, 10, 30, i % 60),
                status="success"
            )
            large_links.append(link)
        
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        output_file = exporter.export_topology(large_links, "CORE-SW01")
        
        # Verify file was created
        self.assertTrue(os.path.exists(output_file))

    def test_export_with_special_characters_in_device_names(self):
        """Test export with special characters in device names."""
        special_links = [
            NetworkLink(
                local_device="DEVICE-WITH-SPECIAL<>CHARS",
                local_interface="Gi1/0/1",
                neighbor_device_id="NEIGHBOR[]:*?/\\NAME",
                neighbor_ip_address="192.168.1.1",
                neighbor_platform="cisco WS-C2960X",
                neighbor_interface="Gi1/0/2",
                capabilities="Switch",
                holdtime=120,
                depth=0,
                collection_timestamp=datetime(2026, 1, 2, 10, 30, 0),
                status="success"
            )
        ]
        
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        output_file = exporter.export_topology(special_links, "DEVICE<>WITH:SPECIAL")
        
        # Verify file was created
        self.assertTrue(os.path.exists(output_file))

    def test_export_failure_handling(self):
        """Test export failure handling."""
        # Create exporter with invalid output directory (read-only)
        exporter = ExcelExporter(output_dir="/invalid/readonly/path")
        
        # Mock the directory creation to succeed but file writing to fail
        with patch.object(Path, 'mkdir'), \
             patch('openpyxl.Workbook.save', side_effect=PermissionError("Cannot write file")):
            
            with self.assertRaises(PermissionError):
                exporter.export_topology(self.sample_links, "CORE-SW01")

    def test_specific_output_path_override(self):
        """Test that specific output path overrides output directory."""
        specific_path = str(self.test_output_dir / "custom_name.xlsx")
        exporter = ExcelExporter(output_path=specific_path, output_dir="./different_dir")
        
        output_file = exporter.export_topology(self.sample_links, "CORE-SW01")
        
        # Verify the specific path was used
        self.assertEqual(output_file, specific_path)
        self.assertTrue(os.path.exists(specific_path))

    @patch('cdp_walker.export.excel_exporter.get_logger')
    def test_logging_during_export(self, mock_get_logger):
        """Test that appropriate logging occurs during export."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        exporter = ExcelExporter(output_dir=str(self.test_output_dir))
        exporter.export_topology(self.sample_links, "CORE-SW01")
        
        # Verify logging calls were made
        mock_logger.info.assert_called()
        
        # Check for specific log messages
        log_calls = [call.args[0] for call in mock_logger.info.call_args_list]
        self.assertTrue(any("Starting Excel export" in msg for msg in log_calls))
        self.assertTrue(any("Excel export completed successfully" in msg for msg in log_calls))


if __name__ == '__main__':
    unittest.main()