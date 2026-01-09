"""Excel export functionality for CDP Network Discovery Tool.

This module provides the ExcelExporter class for generating formatted Excel
reports from discovered network topology data with performance monitoring.

Author: Mark Oldham
"""

import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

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
        self._format_worksheet(sheet)
    
    def _create_device_inventory_sheet(self, workbook: Workbook, device_inventory: List, seed_device: str) -> None:
        """Create device inventory sheet with comprehensive device information.
        
        Args:
            workbook: Excel workbook to add sheet to
            device_inventory: List of DeviceInventory objects
            seed_device: Name/IP of the seed device (will be placed first)
        """
        sheet = workbook.create_sheet("Device Inventory", 1)
        
        # Define headers for device inventory
        headers = [
            "Hostname", "IP Address", "Platform", "Hardware Model", "Serial Number",
            "Software Version", "VTP Version", "Last Reload Reason", "System Restart Time",
            "Uptime", "Capabilities", 
            "Collection Timestamp", "Depth", "Status"
        ]
        
        # Add headers
        for col, header in enumerate(headers, 1):
            cell = sheet.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
        
        # Sort device inventory: seed device first, then alphabetically by hostname
        sorted_inventory = self._sort_device_inventory(device_inventory, seed_device)
        
        # Add data rows
        for row, inventory in enumerate(sorted_inventory, 2):
            sheet.cell(row=row, column=1, value=inventory.hostname)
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
            
            # Format timestamp
            if inventory.collection_timestamp:
                timestamp_str = inventory.collection_timestamp.strftime("%Y-%m-%d %H:%M:%S")
            else:
                timestamp_str = ""
            sheet.cell(row=row, column=12, value=timestamp_str)
            
            sheet.cell(row=row, column=13, value=inventory.depth)
            sheet.cell(row=row, column=14, value=inventory.status)
        
        # Format worksheet
        self._format_worksheet(sheet)
    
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
            self._format_worksheet(sheet)
        
        self.logger.info(f"Completed creating {total_devices} device sheets")
    
    def _format_worksheet(self, worksheet) -> None:
        """Apply formatting to worksheet.
        
        Args:
            worksheet: Excel worksheet to format
        """
        # Auto-adjust column widths
        for column in worksheet.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            # Set column width with some padding
            adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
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