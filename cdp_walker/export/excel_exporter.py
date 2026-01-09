"""Excel export functionality for CDP Network Discovery Tool.

This module provides the ExcelExporter class for generating formatted Excel
reports from discovered network topology data with performance monitoring.

Author: Mark Oldham
"""

import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.formatting.rule import CellIsRule

from ..logging_config import get_logger
from ..version import get_version_info
from ..utils.performance_profiler import profile_performance, PerformanceContext


class ExcelExporter:
    """Exports network topology data to formatted Excel files.
    
    Creates comprehensive Excel reports with consolidated topology view
    and individual device sheets, following Windows filename conventions.
    """
    
    def __init__(self, output_path: Optional[str] = None, output_dir: str = "./reports"):
        """Initialize ExcelExporter with output configuration.
        
        Args:
            output_path: Specific output file path (overrides output_dir)
            output_dir: Directory for output files (default: "./reports")
        """
        self.output_path = output_path
        self.output_dir = Path(output_dir)
        self.logger = get_logger(__name__)
        
        # Ensure output directory exists
        self._ensure_output_directory(self.output_dir)
    
    def _ensure_output_directory(self, directory: Path) -> None:
        """Create output directory if it doesn't exist.
        
        Args:
            directory: Directory path to create
            
        Raises:
            OSError: If directory cannot be created
        """
        try:
            directory.mkdir(parents=True, exist_ok=True)
            self.logger.debug(f"Output directory ensured: {directory}")
        except (OSError, PermissionError) as e:
            self.logger.error(f"Failed to create output directory {directory}: {e}")
            raise
    
    @profile_performance(operation="excel_export", include_context=True)
    def export_topology(self, links: List, seed_device: str, device_inventory: List = None) -> str:
        """Export network topology to Excel file.
        
        Args:
            links: List of NetworkLink objects representing discovered topology
            seed_device: Name/IP of the seed device used for discovery
            device_inventory: List of DeviceInventory objects (optional)
            
        Returns:
            Path to the created Excel file
            
        Raises:
            Exception: If Excel export fails
        """
        try:
            self.logger.info(f"Starting Excel export with {len(links)} network links")
            
            # Determine output file path
            if self.output_path:
                excel_file = Path(self.output_path)
            else:
                # Generate filename with timestamp
                timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
                # Clean seed device name for filename
                clean_seed = self._clean_filename(seed_device)
                filename = f"cdp_walk_{clean_seed}_{timestamp}.xlsx"
                excel_file = self.output_dir / filename
            
            # Ensure parent directory exists
            excel_file.parent.mkdir(parents=True, exist_ok=True)
            
            self.logger.info(f"Creating Excel workbook: {excel_file}")
            
            # Create workbook
            workbook = Workbook()
            
            # Remove default sheet
            if 'Sheet' in workbook.sheetnames:
                workbook.remove(workbook['Sheet'])
            
            # Create consolidated sheet
            self.logger.info("Creating consolidated topology sheet...")
            self._create_consolidated_sheet(workbook, links)
            
            # Create device inventory sheet if inventory data is available
            if device_inventory and len(device_inventory) > 0:
                self.logger.info(f"Creating device inventory sheet with {len(device_inventory)} devices...")
                self._create_device_inventory_sheet(workbook, device_inventory, seed_device)
                
                # Create DNS verification sheet if DNS verification was performed
                dns_enabled_devices = [inv for inv in device_inventory 
                                     if getattr(inv, 'dns_forward_status', 'DISABLED') != 'DISABLED']
                if dns_enabled_devices:
                    self.logger.info(f"Creating DNS verification sheet with {len(dns_enabled_devices)} devices...")
                    self._create_dns_verification_sheet(workbook, dns_enabled_devices)
            
            # Create individual device sheets
            device_count = len(set(link.local_device for link in links if link.status == "success"))
            self.logger.info(f"Creating {device_count} individual device sheets...")
            self._create_device_sheets(workbook, links)
            
            # Save workbook
            self.logger.info(f"Saving Excel file: {excel_file}")
            workbook.save(excel_file)
            
            self.logger.info(f"Excel export completed successfully: {excel_file}")
            return str(excel_file)
            
        except Exception as e:
            self.logger.error(f"Excel export failed: {e}")
            raise
    
    def _create_consolidated_sheet(self, workbook: Workbook, links: List) -> None:
        """Create consolidated sheet with all network links.
        
        Args:
            workbook: Excel workbook to add sheet to
            links: List of NetworkLink objects
        """
        sheet = workbook.create_sheet("Consolidated", 0)
        
        # Define headers
        headers = [
            "Local Device", "Local Interface", "Neighbor Device ID", 
            "Neighbor IP Address", "Neighbor Platform", "Neighbor Interface",
            "Capabilities", "Holdtime", "Depth", "Collection Timestamp", "Status"
        ]
        
        # Add headers
        for col, header in enumerate(headers, 1):
            cell = sheet.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
        
        # Add data rows
        for row, link in enumerate(links, 2):
            sheet.cell(row=row, column=1, value=link.local_device)
            sheet.cell(row=row, column=2, value=link.local_interface)
            sheet.cell(row=row, column=3, value=link.neighbor_device_id)
            sheet.cell(row=row, column=4, value=link.neighbor_ip_address)
            sheet.cell(row=row, column=5, value=link.neighbor_platform)
            sheet.cell(row=row, column=6, value=link.neighbor_interface)
            sheet.cell(row=row, column=7, value=link.capabilities)
            sheet.cell(row=row, column=8, value=link.holdtime)
            sheet.cell(row=row, column=9, value=link.depth)
            sheet.cell(row=row, column=10, value=link.collection_timestamp.strftime("%Y-%m-%d %H:%M:%S"))
            sheet.cell(row=row, column=11, value=link.status)
        
        # Format worksheet
        self._format_worksheet(sheet, None)
    
    def _create_device_inventory_sheet(self, workbook: Workbook, device_inventory: List, seed_device: str) -> None:
        """Create device inventory sheet with comprehensive device information.
        
        Args:
            workbook: Excel workbook to add sheet to
            device_inventory: List of DeviceInventory objects
            seed_device: Name/IP of the seed device (will be placed first)
        """
        sheet = workbook.create_sheet("Device Inventory", 1)
        
        # Define headers for device inventory (including DNS verification columns)
        headers = [
            "Hostname", "IP Address", "Platform", "Hardware Model", "Serial Number",
            "Software Version", "VTP Version", "Last Reload Reason", "System Restart Time",
            "Uptime", "Capabilities", 
            "Forward DNS", "Reverse DNS", "Original CDP IP", "Connection IP", "Address Resolution",
            "Collection Timestamp", "Depth", "Status"
        ]
        
        # Add headers
        for col, header in enumerate(headers, 1):
            cell = sheet.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
        
        # Sort device inventory: seed device first, then alphabetically by hostname
        sorted_inventory = self._sort_device_inventory(device_inventory, seed_device)
        
        # Log hostname values being written to Excel for debugging
        self.logger.info(f"Writing {len(sorted_inventory)} hostnames to device inventory sheet")
        
        # Add data rows
        for row, inventory in enumerate(sorted_inventory, 2):
            # Enhanced hostname logging and validation
            hostname_value = inventory.hostname
            if hostname_value:
                self.logger.debug(f"Device inventory sheet - Writing hostname: '{hostname_value}' (length: {len(hostname_value)}) to row {row}")
                
                # Verify hostname is complete (not truncated)
                if len(hostname_value) >= 63:
                    self.logger.info(f"Device inventory sheet - Long hostname detected: '{hostname_value}' ({len(hostname_value)} chars)")
                elif len(hostname_value) == 16:
                    self.logger.warning(f"Device inventory sheet - Potentially truncated hostname: '{hostname_value}' (exactly 16 chars)")
            else:
                self.logger.warning(f"Device inventory sheet - Empty hostname for device at IP {inventory.ip_address}")
                hostname_value = inventory.ip_address  # Fallback to IP address
            
            # Write hostname to Excel cell with validation
            sheet.cell(row=row, column=1, value=hostname_value)
            
            # Verify the cell value was written correctly
            written_value = sheet.cell(row=row, column=1).value
            if written_value != hostname_value:
                self.logger.error(f"Device inventory sheet - Cell value mismatch! Expected: '{hostname_value}', Got: '{written_value}'")
            
            sheet.cell(row=row, column=2, value=inventory.ip_address)
            sheet.cell(row=row, column=3, value=inventory.platform)
            sheet.cell(row=row, column=4, value=inventory.hardware_model)
            sheet.cell(row=row, column=5, value=inventory.serial_number)
            sheet.cell(row=row, column=6, value=inventory.software_version)
            sheet.cell(row=row, column=7, value=inventory.vtp_version)
            sheet.cell(row=row, column=8, value=inventory.last_reload_reason)
            sheet.cell(row=row, column=9, value=inventory.system_restart_time)
            sheet.cell(row=row, column=10, value=inventory.uptime)
            sheet.cell(row=row, column=11, value=inventory.capabilities)
            
            # DNS verification columns
            forward_dns_value = self._format_dns_status(inventory.dns_forward_status, inventory.dns_forward_error)
            reverse_dns_value = self._format_dns_status(inventory.dns_reverse_status, inventory.dns_reverse_error)
            
            sheet.cell(row=row, column=12, value=forward_dns_value)
            sheet.cell(row=row, column=13, value=reverse_dns_value)
            sheet.cell(row=row, column=14, value=getattr(inventory, 'original_cdp_ip', inventory.ip_address))
            sheet.cell(row=row, column=15, value=getattr(inventory, 'resolved_connection_ip', inventory.ip_address))
            sheet.cell(row=row, column=16, value=getattr(inventory, 'address_resolution_reason', 'No resolution performed'))
            
            # Format timestamp
            if inventory.collection_timestamp:
                timestamp_str = inventory.collection_timestamp.strftime("%Y-%m-%d %H:%M:%S")
            else:
                timestamp_str = ""
            sheet.cell(row=row, column=17, value=timestamp_str)
            
            sheet.cell(row=row, column=18, value=inventory.depth)
            sheet.cell(row=row, column=19, value=inventory.status)
        
        # Apply DNS conditional formatting
        self._apply_dns_conditional_formatting(sheet, len(sorted_inventory))
        
        # Format worksheet with enhanced hostname column width calculation
        self._format_worksheet(sheet, sorted_inventory)
    
    def _sort_device_inventory(self, device_inventory: List, seed_device: str) -> List:
        """Sort device inventory with seed device first, then alphabetically.
        
        Args:
            device_inventory: List of DeviceInventory objects
            seed_device: Name/IP of the seed device to place first
            
        Returns:
            Sorted list with seed device first, others alphabetical by hostname
        """
        seed_devices = []
        other_devices = []
        
        # Separate seed device from others
        for inventory in device_inventory:
            # Check if this device matches the seed device
            # Compare hostname, IP address, or cleaned versions
            is_seed = (
                inventory.hostname == seed_device or
                inventory.ip_address == seed_device or
                self._clean_device_name(inventory.hostname) == self._clean_device_name(seed_device) or
                (inventory.hostname and seed_device and 
                 inventory.hostname.lower().strip() == seed_device.lower().strip())
            )
            
            if is_seed:
                seed_devices.append(inventory)
            else:
                other_devices.append(inventory)
        
        # Sort other devices alphabetically by hostname
        other_devices.sort(key=lambda x: (x.hostname or "").lower())
        
        # Return seed devices first, then others
        return seed_devices + other_devices
    
    def _clean_device_name(self, device_name: str) -> str:
        """Clean device name for comparison by removing domain suffixes.
        
        Args:
            device_name: Original device name
            
        Returns:
            Cleaned device name without domain suffixes
        """
        if not device_name:
            return ""
        
        # Common domain suffixes to remove for comparison
        domain_suffixes = [
            '.default',
            '.local',
            '.company.com',
            '.corp.com',
            '.internal',
            '.lan',
            '.domain.com',
            '.example.com',
            '.test.com',
            '.dev.com'
        ]
        
        cleaned_name = device_name.strip()
        
        # Remove domain suffixes (case-insensitive)
        for suffix in domain_suffixes:
            if cleaned_name.lower().endswith(suffix.lower()):
                cleaned_name = cleaned_name[:-len(suffix)]
                break  # Only remove one suffix
        
        return cleaned_name.strip()
    
    def calculate_hostname_column_width(self, hostnames: List[str]) -> float:
        """Calculate optimal column width for hostname display.
        
        Args:
            hostnames: List of hostnames to accommodate
            
        Returns:
            Column width in Excel units (minimum 20, maximum 70)
        """
        if not hostnames:
            return 20.0  # Minimum width for empty hostname list
        
        # Find the longest hostname
        max_hostname_length = max(len(hostname) for hostname in hostnames if hostname)
        
        # Add padding for readability (7 characters)
        padded_width = max_hostname_length + 7
        
        # Ensure within bounds: minimum 20, maximum 70
        calculated_width = max(20.0, min(float(padded_width), 70.0))
        
        self.logger.debug(f"Calculated hostname column width: {calculated_width} (max hostname length: {max_hostname_length})")
        
        return calculated_width
    
    def verify_excel_cell_values(self, excel_file_path: str, device_inventory: List) -> Dict[str, Any]:
        """Verify Excel cell values match DeviceInventory hostnames.
        
        Args:
            excel_file_path: Path to Excel file to verify
            device_inventory: List of DeviceInventory objects to compare against
            
        Returns:
            Dictionary containing verification results
        """
        verification_results = {
            'verification_timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'excel_file': excel_file_path,
            'total_devices': len(device_inventory),
            'device_inventory_sheet': {'verified': False, 'mismatches': []},
            'dns_verification_sheet': {'verified': False, 'mismatches': []},
            'overall_status': 'UNKNOWN'
        }
        
        try:
            import openpyxl
            workbook = openpyxl.load_workbook(excel_file_path)
            
            # Create hostname lookup for comparison
            hostname_lookup = {inv.ip_address: inv.hostname for inv in device_inventory}
            original_hostnames = [inv.hostname for inv in device_inventory]
            
            # Verify Device Inventory sheet
            if "Device Inventory" in workbook.sheetnames:
                device_sheet = workbook["Device Inventory"]
                device_mismatches = []
                
                # Extract hostnames from Excel (starting from row 2, column A)
                for row_idx in range(2, 2 + len(device_inventory)):
                    excel_hostname = device_sheet.cell(row=row_idx, column=1).value
                    excel_ip = device_sheet.cell(row=row_idx, column=2).value
                    
                    # Find corresponding DeviceInventory object
                    expected_hostname = hostname_lookup.get(excel_ip)
                    
                    if excel_hostname != expected_hostname:
                        device_mismatches.append({
                            'row': row_idx,
                            'ip_address': excel_ip,
                            'expected_hostname': expected_hostname,
                            'excel_hostname': excel_hostname,
                            'mismatch_type': 'value_mismatch'
                        })
                        self.logger.warning(f"Device Inventory hostname mismatch at row {row_idx}: "
                                          f"Expected '{expected_hostname}', Got '{excel_hostname}'")
                
                verification_results['device_inventory_sheet'] = {
                    'verified': len(device_mismatches) == 0,
                    'mismatches': device_mismatches
                }
            
            # Verify DNS Verification sheet
            if "DNS Verification" in workbook.sheetnames:
                dns_sheet = workbook["DNS Verification"]
                dns_mismatches = []
                data_start_row = 8  # Based on implementation
                
                # Extract hostnames from Excel
                for row_idx in range(data_start_row + 1, data_start_row + 1 + len(device_inventory)):
                    excel_hostname = dns_sheet.cell(row=row_idx, column=1).value
                    excel_ip = dns_sheet.cell(row=row_idx, column=2).value
                    
                    # Find corresponding DeviceInventory object
                    expected_hostname = hostname_lookup.get(excel_ip)
                    
                    if excel_hostname != expected_hostname:
                        dns_mismatches.append({
                            'row': row_idx,
                            'ip_address': excel_ip,
                            'expected_hostname': expected_hostname,
                            'excel_hostname': excel_hostname,
                            'mismatch_type': 'value_mismatch'
                        })
                        self.logger.warning(f"DNS Verification hostname mismatch at row {row_idx}: "
                                          f"Expected '{expected_hostname}', Got '{excel_hostname}'")
                
                verification_results['dns_verification_sheet'] = {
                    'verified': len(dns_mismatches) == 0,
                    'mismatches': dns_mismatches
                }
            else:
                # DNS verification sheet doesn't exist - this is OK if no DNS-enabled devices
                verification_results['dns_verification_sheet'] = {
                    'verified': True,  # No sheet means no mismatches
                    'mismatches': [],
                    'note': 'DNS Verification sheet not present (no DNS-enabled devices)'
                }
            
            # Determine overall status
            device_verified = verification_results['device_inventory_sheet']['verified']
            dns_verified = verification_results['dns_verification_sheet']['verified']
            
            if device_verified and dns_verified:
                verification_results['overall_status'] = 'PASS'
            elif not device_verified or not dns_verified:
                verification_results['overall_status'] = 'FAIL'
            else:
                verification_results['overall_status'] = 'PARTIAL'
            
            workbook.close()
            
            self.logger.info(f"Excel cell value verification completed: {verification_results['overall_status']}")
            
        except Exception as e:
            self.logger.error(f"Excel cell value verification failed: {e}")
            verification_results['error'] = str(e)
            verification_results['overall_status'] = 'ERROR'
        
        return verification_results
    
    def _create_device_sheets(self, workbook: Workbook, links: List) -> None:
        """Create individual sheets for each discovered device.
        
        Args:
            workbook: Excel workbook to add sheets to
            links: List of NetworkLink objects
        """
        # Group links by local device
        device_links = {}
        for link in links:
            device_name = self._clean_sheet_name(link.local_device)
            if device_name not in device_links:
                device_links[device_name] = []
            device_links[device_name].append(link)
        
        total_devices = len(device_links)
        processed_devices = 0
        
        # Create sheet for each device
        for device_name, device_link_list in device_links.items():
            processed_devices += 1
            progress_percent = (processed_devices / total_devices) * 100
            
            self.logger.info(f"Creating device sheet {processed_devices}/{total_devices} ({progress_percent:.1f}%): {device_name}")
            
            sheet = workbook.create_sheet(device_name)
            
            # Define headers (same as consolidated)
            headers = [
                "Local Device", "Local Interface", "Neighbor Device ID", 
                "Neighbor IP Address", "Neighbor Platform", "Neighbor Interface",
                "Capabilities", "Holdtime", "Depth", "Collection Timestamp", "Status"
            ]
            
            # Add headers
            for col, header in enumerate(headers, 1):
                cell = sheet.cell(row=1, column=col, value=header)
                cell.font = Font(bold=True)
            
            # Add data rows for this device
            for row, link in enumerate(device_link_list, 2):
                sheet.cell(row=row, column=1, value=link.local_device)
                sheet.cell(row=row, column=2, value=link.local_interface)
                sheet.cell(row=row, column=3, value=link.neighbor_device_id)
                sheet.cell(row=row, column=4, value=link.neighbor_ip_address)
                sheet.cell(row=row, column=5, value=link.neighbor_platform)
                sheet.cell(row=row, column=6, value=link.neighbor_interface)
                sheet.cell(row=row, column=7, value=link.capabilities)
                sheet.cell(row=row, column=8, value=link.holdtime)
                sheet.cell(row=row, column=9, value=link.depth)
                sheet.cell(row=row, column=10, value=link.collection_timestamp.strftime("%Y-%m-%d %H:%M:%S"))
                sheet.cell(row=row, column=11, value=link.status)
            
            # Format worksheet
            self._format_worksheet(sheet, None)
        
        self.logger.info(f"Completed creating {total_devices} device sheets")
    
    def _format_worksheet(self, worksheet, device_inventory: List = None) -> None:
        """Apply formatting to worksheet.
        
        Args:
            worksheet: Excel worksheet to format
            device_inventory: Optional list of DeviceInventory objects for enhanced hostname column width calculation
        """
        # Enhanced column width calculation for hostname column (column A)
        if device_inventory:
            hostnames = [inv.hostname for inv in device_inventory if inv.hostname]
            if hostnames:
                hostname_column_width = self.calculate_hostname_column_width(hostnames)
                worksheet.column_dimensions['A'].width = hostname_column_width
                self.logger.debug(f"Set hostname column width to {hostname_column_width}")
                
                # Ensure text wrapping is disabled for hostname column
                from openpyxl.styles import Alignment
                for row in range(1, worksheet.max_row + 1):
                    cell = worksheet.cell(row=row, column=1)
                    cell.alignment = Alignment(wrap_text=False)
        
        # Auto-adjust column widths for other columns
        for column in worksheet.columns:
            column_letter = get_column_letter(column[0].column)
            
            # Skip column A if we already handled it with enhanced calculation
            if column_letter == 'A' and device_inventory:
                continue
                
            max_length = 0
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            # Set column width with some padding
            # Ensure minimum width for device name columns (up to 63 characters + padding)
            min_width = 15  # Minimum readable width
            max_width = 70  # Accommodate 63-character device names + padding
            adjusted_width = max(min_width, min(max_length + 7, max_width))
            worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Add autofilter if there's data
        if worksheet.max_row > 1:
            worksheet.auto_filter.ref = f"A1:{get_column_letter(worksheet.max_column)}{worksheet.max_row}"
        
        # Freeze top row and first column for better navigation
        worksheet.freeze_panes = 'B2'
    
    def _clean_filename(self, filename: str) -> str:
        """Clean filename for Windows compatibility.
        
        Args:
            filename: Original filename
            
        Returns:
            Cleaned filename safe for Windows
        """
        # Replace invalid characters
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')
        
        # Remove leading/trailing spaces and dots
        filename = filename.strip(' .')
        
        # Limit length
        return filename[:50] if len(filename) > 50 else filename
    
    def _clean_sheet_name(self, sheet_name: str) -> str:
        """Clean sheet name for Excel compatibility.
        
        Args:
            sheet_name: Original sheet name
            
        Returns:
            Cleaned sheet name safe for Excel
        """
        # Replace invalid characters for Excel sheet names
        invalid_chars = '[]:*?/\\'
        for char in invalid_chars:
            sheet_name = sheet_name.replace(char, '_')
        
        # Limit length (Excel sheet names max 31 characters)
        if len(sheet_name) > 31:
            sheet_name = sheet_name[:31]
        
        # Ensure not empty
        return sheet_name if sheet_name else "Device"
    
    def _format_dns_status(self, status: str, error_message: str = "") -> str:
        """Format DNS status for display in Excel.
        
        Args:
            status: DNS status (PASS, FAIL, DISABLED)
            error_message: Error message if status is FAIL
            
        Returns:
            Formatted status string for Excel display
        """
        if status == "PASS":
            return "PASS"
        elif status == "FAIL":
            if error_message:
                return f"FAIL: {error_message}"
            else:
                return "FAIL"
        elif status == "DISABLED":
            return "DISABLED"
        else:
            return status or "UNKNOWN"
    
    def _apply_dns_conditional_formatting(self, worksheet, data_rows: int) -> None:
        """Apply conditional formatting to DNS verification columns.
        
        Args:
            worksheet: Excel worksheet to format
            data_rows: Number of data rows (excluding header)
        """
        # TEMPORARILY DISABLED: Conditional formatting causes Excel repair dialogs
        # The openpyxl conditional formatting implementation appears to have compatibility
        # issues with certain Excel versions, causing "Removed Records: Conditional formatting"
        # repair dialogs when opening files.
        # 
        # TODO: Investigate alternative approaches:
        # - Use direct cell styling instead of conditional formatting
        # - Use simpler conditional formatting rules
        # - Test with different openpyxl versions
        
        self.logger.debug(f"DNS conditional formatting temporarily disabled for {data_rows} rows")
        return
    
    def _create_dns_verification_sheet(self, workbook: Workbook, device_inventory: List) -> None:
        """Create dedicated DNS verification sheet with detailed DNS analysis.
        
        Args:
            workbook: Excel workbook to add sheet to
            device_inventory: List of DeviceInventory objects with DNS verification data
        """
        sheet = workbook.create_sheet("DNS Verification")
        
        # Add DNS summary statistics at the top
        summary_stats = self._calculate_dns_summary_statistics(device_inventory)
        self._add_dns_summary_to_sheet(sheet, summary_stats)
        
        # Start data table after summary (leave some space)
        data_start_row = 8
        
        # Define headers for DNS verification sheet
        headers = [
            "Hostname", "IP Address", "Original CDP IP", "Connection IP",
            "Forward DNS Status", "Forward DNS IPs", "Forward DNS Time (ms)", "Forward DNS Error",
            "Reverse DNS Status", "Reverse DNS Hostname", "Reverse DNS Time (ms)", "Reverse DNS Error",
            "Address Resolution Reason", "DNS Verification Time"
        ]
        
        # Add headers
        for col, header in enumerate(headers, 1):
            cell = sheet.cell(row=data_start_row, column=col, value=header)
            cell.font = Font(bold=True)
        
        # Log hostname values being written to Excel for debugging
        self.logger.info(f"Writing {len(device_inventory)} hostnames to DNS verification sheet")
        
        # Add data rows
        for row_idx, inventory in enumerate(device_inventory):
            row = data_start_row + 1 + row_idx
            
            # Enhanced hostname logging and validation
            hostname_value = inventory.hostname
            if hostname_value:
                self.logger.debug(f"DNS verification sheet - Writing hostname: '{hostname_value}' (length: {len(hostname_value)}) to row {row}")
                
                # Verify hostname is complete (not truncated)
                if len(hostname_value) >= 63:
                    self.logger.info(f"DNS verification sheet - Long hostname detected: '{hostname_value}' ({len(hostname_value)} chars)")
                elif len(hostname_value) == 16:
                    self.logger.warning(f"DNS verification sheet - Potentially truncated hostname: '{hostname_value}' (exactly 16 chars)")
            else:
                self.logger.warning(f"DNS verification sheet - Empty hostname for device at IP {inventory.ip_address}")
                hostname_value = inventory.ip_address  # Fallback to IP address
            
            # Write hostname to Excel cell with validation
            sheet.cell(row=row, column=1, value=hostname_value)
            
            # Verify the cell value was written correctly
            written_value = sheet.cell(row=row, column=1).value
            if written_value != hostname_value:
                self.logger.error(f"DNS verification sheet - Cell value mismatch! Expected: '{hostname_value}', Got: '{written_value}'")
            
            sheet.cell(row=row, column=2, value=inventory.ip_address)
            sheet.cell(row=row, column=3, value=getattr(inventory, 'original_cdp_ip', inventory.ip_address))
            sheet.cell(row=row, column=4, value=getattr(inventory, 'resolved_connection_ip', inventory.ip_address))
            
            # Forward DNS information
            sheet.cell(row=row, column=5, value=getattr(inventory, 'dns_forward_status', 'DISABLED'))
            sheet.cell(row=row, column=6, value=self._format_dns_resolved_ips(inventory))
            sheet.cell(row=row, column=7, value=self._format_dns_response_time(inventory, 'forward'))
            sheet.cell(row=row, column=8, value=getattr(inventory, 'dns_forward_error', ''))
            
            # Reverse DNS information
            sheet.cell(row=row, column=9, value=getattr(inventory, 'dns_reverse_status', 'DISABLED'))
            sheet.cell(row=row, column=10, value=self._format_dns_resolved_hostname(inventory))
            sheet.cell(row=row, column=11, value=self._format_dns_response_time(inventory, 'reverse'))
            sheet.cell(row=row, column=12, value=getattr(inventory, 'dns_reverse_error', ''))
            
            # Address resolution information
            sheet.cell(row=row, column=13, value=getattr(inventory, 'address_resolution_reason', 'No resolution performed'))
            
            # DNS verification timestamp
            if inventory.collection_timestamp:
                timestamp_str = inventory.collection_timestamp.strftime("%Y-%m-%d %H:%M:%S")
            else:
                timestamp_str = ""
            sheet.cell(row=row, column=14, value=timestamp_str)
        
        # Apply DNS conditional formatting to status columns (adjust for data start row)
        self._apply_dns_verification_formatting(sheet, len(device_inventory), data_start_row)
        
        # Add autofilter to data table
        if len(device_inventory) > 0:
            filter_range = f"A{data_start_row}:{get_column_letter(len(headers))}{data_start_row + len(device_inventory)}"
            sheet.auto_filter.ref = filter_range
        
        # Format worksheet with enhanced hostname column width calculation
        self._format_dns_verification_worksheet(sheet, data_start_row, device_inventory)
    
    def _format_dns_resolved_ips(self, inventory) -> str:
        """Format resolved IP addresses for display.
        
        Args:
            inventory: DeviceInventory object
            
        Returns:
            Formatted string of resolved IP addresses
        """
        resolved_ips = getattr(inventory, 'dns_forward_resolved_ips', [])
        if resolved_ips:
            return ", ".join(resolved_ips)
        return ""
    
    def _format_dns_resolved_hostname(self, inventory) -> str:
        """Format resolved hostname for display.
        
        Args:
            inventory: DeviceInventory object
            
        Returns:
            Formatted resolved hostname
        """
        resolved_hostname = getattr(inventory, 'dns_reverse_resolved_hostname', '')
        return resolved_hostname or ""
    
    def _format_dns_response_time(self, inventory, lookup_type: str) -> str:
        """Format DNS response time for display.
        
        Args:
            inventory: DeviceInventory object
            lookup_type: 'forward' or 'reverse'
            
        Returns:
            Formatted response time string
        """
        if lookup_type == 'forward':
            response_time = getattr(inventory, 'dns_forward_response_time_ms', 0.0)
        elif lookup_type == 'reverse':
            response_time = getattr(inventory, 'dns_reverse_response_time_ms', 0.0)
        else:
            return ""
        
        if response_time > 0:
            return f"{response_time:.1f}"
        return ""
    
    def _calculate_dns_summary_statistics(self, device_inventory: List) -> dict:
        """Calculate DNS verification summary statistics.
        
        Args:
            device_inventory: List of DeviceInventory objects
            
        Returns:
            Dictionary containing DNS summary statistics
        """
        stats = {
            'total_devices': len(device_inventory),
            'forward_pass': 0,
            'forward_fail': 0,
            'forward_disabled': 0,
            'reverse_pass': 0,
            'reverse_fail': 0,
            'reverse_disabled': 0,
            'address_changes': 0,
            'rfc1918_original': 0,
            'public_original': 0
        }
        
        for inventory in device_inventory:
            # Forward DNS statistics
            forward_status = getattr(inventory, 'dns_forward_status', 'DISABLED')
            if forward_status == 'PASS':
                stats['forward_pass'] += 1
            elif forward_status == 'FAIL':
                stats['forward_fail'] += 1
            else:
                stats['forward_disabled'] += 1
            
            # Reverse DNS statistics
            reverse_status = getattr(inventory, 'dns_reverse_status', 'DISABLED')
            if reverse_status == 'PASS':
                stats['reverse_pass'] += 1
            elif reverse_status == 'FAIL':
                stats['reverse_fail'] += 1
            else:
                stats['reverse_disabled'] += 1
            
            # Address resolution statistics
            original_ip = getattr(inventory, 'original_cdp_ip', inventory.ip_address)
            connection_ip = getattr(inventory, 'resolved_connection_ip', inventory.ip_address)
            
            if original_ip != connection_ip:
                stats['address_changes'] += 1
            
            # RFC-1918 vs public address statistics
            if self._is_rfc1918_address(original_ip):
                stats['rfc1918_original'] += 1
            else:
                stats['public_original'] += 1
        
        # Calculate percentages
        if stats['total_devices'] > 0:
            stats['forward_pass_pct'] = (stats['forward_pass'] / stats['total_devices']) * 100
            stats['forward_fail_pct'] = (stats['forward_fail'] / stats['total_devices']) * 100
            stats['reverse_pass_pct'] = (stats['reverse_pass'] / stats['total_devices']) * 100
            stats['reverse_fail_pct'] = (stats['reverse_fail'] / stats['total_devices']) * 100
            stats['address_change_pct'] = (stats['address_changes'] / stats['total_devices']) * 100
            stats['rfc1918_pct'] = (stats['rfc1918_original'] / stats['total_devices']) * 100
        else:
            stats['forward_pass_pct'] = 0
            stats['forward_fail_pct'] = 0
            stats['reverse_pass_pct'] = 0
            stats['reverse_fail_pct'] = 0
            stats['address_change_pct'] = 0
            stats['rfc1918_pct'] = 0
        
        return stats
    
    def _is_rfc1918_address(self, ip_address: str) -> bool:
        """Check if IP address is within RFC-1918 private ranges.
        
        Args:
            ip_address: IP address string to check
            
        Returns:
            True if address is RFC-1918 private, False otherwise
        """
        try:
            import ipaddress
            ip = ipaddress.IPv4Address(ip_address)
            
            # RFC-1918 networks
            rfc1918_networks = [
                ipaddress.IPv4Network('10.0.0.0/8'),
                ipaddress.IPv4Network('172.16.0.0/12'),
                ipaddress.IPv4Network('192.168.0.0/16'),
            ]
            
            for network in rfc1918_networks:
                if ip in network:
                    return True
            
            return False
            
        except (ipaddress.AddressValueError, ValueError):
            return False
    
    def _add_dns_summary_to_sheet(self, worksheet, stats: dict) -> None:
        """Add DNS summary statistics to the top of the worksheet.
        
        Args:
            worksheet: Excel worksheet to add summary to
            stats: Dictionary containing DNS statistics
        """
        # Title
        title_cell = worksheet.cell(row=1, column=1, value="DNS Verification Summary")
        title_cell.font = Font(bold=True, size=14)
        
        # Summary statistics
        summary_data = [
            ("Total Devices:", stats['total_devices']),
            ("", ""),  # Empty row
            ("Forward DNS Results:", ""),
            (f"  PASS: {stats['forward_pass']} ({stats['forward_pass_pct']:.1f}%)", ""),
            (f"  FAIL: {stats['forward_fail']} ({stats['forward_fail_pct']:.1f}%)", ""),
            (f"  DISABLED: {stats['forward_disabled']}", ""),
            ("", ""),  # Empty row
            ("Reverse DNS Results:", ""),
            (f"  PASS: {stats['reverse_pass']} ({stats['reverse_pass_pct']:.1f}%)", ""),
            (f"  FAIL: {stats['reverse_fail']} ({stats['reverse_fail_pct']:.1f}%)", ""),
            (f"  DISABLED: {stats['reverse_disabled']}", ""),
            ("", ""),  # Empty row
            ("Address Resolution:", ""),
            (f"  Address Changes: {stats['address_changes']} ({stats['address_change_pct']:.1f}%)", ""),
            (f"  RFC-1918 Addresses: {stats['rfc1918_original']} ({stats['rfc1918_pct']:.1f}%)", ""),
            (f"  Public Addresses: {stats['public_original']}", "")
        ]
        
        # Add summary data starting from row 2
        for row_idx, (label, value) in enumerate(summary_data, 2):
            worksheet.cell(row=row_idx, column=1, value=label)
            if value:
                worksheet.cell(row=row_idx, column=2, value=value)
    
    def _apply_dns_verification_formatting(self, worksheet, data_rows: int, data_start_row: int = 1) -> None:
        """Apply conditional formatting to DNS verification sheet.
        
        Args:
            worksheet: Excel worksheet to format
            data_rows: Number of data rows (excluding header)
            data_start_row: Row where data table starts
        """
        # TEMPORARILY DISABLED: Conditional formatting causes Excel repair dialogs
        # The openpyxl conditional formatting implementation appears to have compatibility
        # issues with certain Excel versions, causing "Removed Records: Conditional formatting"
        # repair dialogs when opening files.
        # 
        # TODO: Investigate alternative approaches:
        # - Use direct cell styling instead of conditional formatting
        # - Use simpler conditional formatting rules
        # - Test with different openpyxl versions
        
        self.logger.debug(f"DNS verification formatting temporarily disabled for {data_rows} rows starting at row {data_start_row}")
        return
    
    def _format_dns_verification_worksheet(self, worksheet, data_start_row: int, device_inventory: List = None) -> None:
        """Apply formatting to DNS verification worksheet.
        
        Args:
            worksheet: Excel worksheet to format
            data_start_row: Row where data table starts
            device_inventory: List of DeviceInventory objects for hostname column width calculation
        """
        # Enhanced column width calculation for hostname column (column A)
        if device_inventory:
            hostnames = [inv.hostname for inv in device_inventory if inv.hostname]
            hostname_column_width = self.calculate_hostname_column_width(hostnames)
            worksheet.column_dimensions['A'].width = hostname_column_width
            self.logger.debug(f"DNS verification sheet - Set hostname column width to {hostname_column_width}")
        
        # Auto-adjust column widths for other data table columns
        if worksheet.max_row > data_start_row:
            for col_idx in range(2, worksheet.max_column + 1):  # Skip column A (hostname)
                column_letter = get_column_letter(col_idx)
                max_length = 0
                
                # Check data rows only (skip summary section)
                for row_idx in range(data_start_row, worksheet.max_row + 1):
                    cell = worksheet.cell(row=row_idx, column=col_idx)
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                
                # Set column width with some padding
                adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Freeze panes at data table header
        if data_start_row > 1:
            freeze_cell = f"B{data_start_row + 1}"
            worksheet.freeze_panes = freeze_cell