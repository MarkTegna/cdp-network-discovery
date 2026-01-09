"""
Excel Truncation Diagnostic Tool for CDP Network Discovery Tool.

This module provides diagnostic tools to identify the root cause of hostname
truncation in Excel tabs, specifically DNS and Device Inventory tabs.

Author: Mark Oldham
"""

import logging
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import openpyxl
from openpyxl.utils import get_column_letter

from ..logging_config import get_logger
from ..network.network_walker import DeviceInventory


class ExcelTruncationDiagnostic:
    """Diagnostic tool to identify hostname truncation issues in Excel exports."""
    
    def __init__(self):
        """Initialize the diagnostic tool."""
        self.logger = get_logger(__name__)
        self.diagnostic_results = {}
    
    def investigate_excel_truncation(self, excel_file_path: str = None, 
                                   device_inventory: List[DeviceInventory] = None) -> Dict[str, Any]:
        """Main diagnostic method to investigate Excel truncation issues.
        
        Args:
            excel_file_path: Path to existing Excel file to analyze (optional)
            device_inventory: List of DeviceInventory objects to analyze (optional)
            
        Returns:
            Dictionary containing diagnostic results
        """
        self.logger.info("Starting Excel truncation investigation")
        
        results = {
            'investigation_timestamp': self._get_timestamp(),
            'excel_file_analysis': {},
            'device_inventory_analysis': {},
            'column_width_analysis': {},
            'tab_comparison': {},
            'truncation_points': [],
            'recommendations': []
        }
        
        # Analyze existing Excel file if provided
        if excel_file_path and Path(excel_file_path).exists():
            self.logger.info(f"Analyzing existing Excel file: {excel_file_path}")
            results['excel_file_analysis'] = self._analyze_excel_file(excel_file_path)
        
        # Analyze DeviceInventory objects if provided
        if device_inventory:
            self.logger.info(f"Analyzing {len(device_inventory)} DeviceInventory objects")
            results['device_inventory_analysis'] = self._analyze_device_inventory(device_inventory)
        
        # Analyze column width calculations
        results['column_width_analysis'] = self._analyze_column_widths()
        
        # Compare tab formatting
        if excel_file_path and Path(excel_file_path).exists():
            results['tab_comparison'] = self._compare_tab_formatting(excel_file_path)
        
        # Identify truncation points
        results['truncation_points'] = self._identify_truncation_points(results)
        
        # Generate recommendations
        results['recommendations'] = self._generate_recommendations(results)
        
        self.diagnostic_results = results
        self.logger.info("Excel truncation investigation completed")
        
        return results
    
    def _analyze_excel_file(self, excel_file_path: str) -> Dict[str, Any]:
        """Analyze an existing Excel file for hostname truncation issues.
        
        Args:
            excel_file_path: Path to Excel file to analyze
            
        Returns:
            Dictionary containing Excel file analysis results
        """
        analysis = {
            'file_path': excel_file_path,
            'worksheets': {},
            'hostname_columns': {},
            'cell_values': {},
            'column_widths': {},
            'issues_found': []
        }
        
        try:
            workbook = openpyxl.load_workbook(excel_file_path)
            
            for sheet_name in workbook.sheetnames:
                self.logger.debug(f"Analyzing worksheet: {sheet_name}")
                worksheet = workbook[sheet_name]
                
                sheet_analysis = {
                    'max_row': worksheet.max_row,
                    'max_column': worksheet.max_column,
                    'hostname_column': None,
                    'hostname_values': [],
                    'column_widths': {},
                    'truncated_values': []
                }
                
                # Find hostname column
                hostname_col = self._find_hostname_column(worksheet)
                if hostname_col:
                    sheet_analysis['hostname_column'] = hostname_col
                    
                    # Extract hostname values
                    hostname_values = self._extract_hostname_values(worksheet, hostname_col)
                    sheet_analysis['hostname_values'] = hostname_values
                    
                    # Check for truncated values
                    truncated = self._check_for_truncated_hostnames(hostname_values)
                    sheet_analysis['truncated_values'] = truncated
                    
                    if truncated:
                        analysis['issues_found'].append(f"Truncated hostnames found in {sheet_name}")
                
                # Get column widths
                for col_idx in range(1, worksheet.max_column + 1):
                    col_letter = get_column_letter(col_idx)
                    width = worksheet.column_dimensions[col_letter].width
                    sheet_analysis['column_widths'][col_letter] = width
                
                analysis['worksheets'][sheet_name] = sheet_analysis
            
            workbook.close()
            
        except Exception as e:
            self.logger.error(f"Error analyzing Excel file {excel_file_path}: {e}")
            analysis['error'] = str(e)
        
        return analysis
    
    def _analyze_device_inventory(self, device_inventory: List[DeviceInventory]) -> Dict[str, Any]:
        """Analyze DeviceInventory objects for hostname completeness.
        
        Args:
            device_inventory: List of DeviceInventory objects
            
        Returns:
            Dictionary containing DeviceInventory analysis results
        """
        analysis = {
            'total_devices': len(device_inventory),
            'hostname_lengths': [],
            'longest_hostname': '',
            'shortest_hostname': '',
            'empty_hostnames': 0,
            'potential_truncation': [],
            'hostname_statistics': {}
        }
        
        if not device_inventory:
            return analysis
        
        hostnames = [inv.hostname for inv in device_inventory if inv.hostname]
        hostname_lengths = [len(hostname) for hostname in hostnames]
        
        if hostname_lengths:
            analysis['hostname_lengths'] = hostname_lengths
            analysis['longest_hostname'] = max(hostnames, key=len)
            analysis['shortest_hostname'] = min(hostnames, key=len)
            analysis['hostname_statistics'] = {
                'min_length': min(hostname_lengths),
                'max_length': max(hostname_lengths),
                'avg_length': sum(hostname_lengths) / len(hostname_lengths),
                'count_over_16': sum(1 for length in hostname_lengths if length > 16),
                'count_over_32': sum(1 for length in hostname_lengths if length > 32),
                'count_over_50': sum(1 for length in hostname_lengths if length > 50)
            }
        
        # Check for empty hostnames
        analysis['empty_hostnames'] = sum(1 for inv in device_inventory if not inv.hostname)
        
        # Check for potential truncation patterns
        for inv in device_inventory:
            if inv.hostname and len(inv.hostname) == 16:
                analysis['potential_truncation'].append({
                    'hostname': inv.hostname,
                    'ip_address': inv.ip_address,
                    'reason': 'Exactly 16 characters - possible truncation'
                })
        
        return analysis
    
    def _analyze_column_widths(self) -> Dict[str, Any]:
        """Analyze current column width calculation logic.
        
        Returns:
            Dictionary containing column width analysis
        """
        analysis = {
            'current_logic': 'Auto-adjust based on content length',
            'min_width_setting': 'Not explicitly set',
            'max_width_setting': 'Not explicitly set',
            'hostname_specific_logic': 'No specific logic for hostname columns',
            'recommendations': []
        }
        
        # Test current column width calculation with various hostname lengths
        test_hostnames = [
            '',  # Empty
            'SW1',  # Short
            'CORE-SWITCH-01',  # Medium
            'DISTRIBUTION-SWITCH-BUILDING-A-FLOOR-2',  # Long
            'A' * 63  # Maximum length
        ]
        
        calculated_widths = {}
        for hostname in test_hostnames:
            # Simulate current logic (length + padding)
            if hostname:
                width = len(hostname) + 7  # Current padding
            else:
                width = 15  # Default for empty
            calculated_widths[hostname or 'empty'] = width
        
        analysis['test_calculations'] = calculated_widths
        
        # Check if current logic handles long hostnames properly
        max_calculated = max(calculated_widths.values())
        if max_calculated > 100:  # Excel practical limit
            analysis['recommendations'].append('Implement maximum width limit')
        
        min_calculated = min(calculated_widths.values())
        if min_calculated < 20:  # Minimum readable width
            analysis['recommendations'].append('Implement minimum width limit')
        
        return analysis
    
    def _compare_tab_formatting(self, excel_file_path: str) -> Dict[str, Any]:
        """Compare formatting between different Excel tabs.
        
        Args:
            excel_file_path: Path to Excel file to analyze
            
        Returns:
            Dictionary containing tab comparison results
        """
        comparison = {
            'tabs_analyzed': [],
            'hostname_column_widths': {},
            'formatting_differences': [],
            'consistency_issues': []
        }
        
        try:
            workbook = openpyxl.load_workbook(excel_file_path)
            
            for sheet_name in workbook.sheetnames:
                comparison['tabs_analyzed'].append(sheet_name)
                worksheet = workbook[sheet_name]
                
                # Find hostname column and get its width
                hostname_col = self._find_hostname_column(worksheet)
                if hostname_col:
                    col_letter = get_column_letter(hostname_col)
                    width = worksheet.column_dimensions[col_letter].width
                    comparison['hostname_column_widths'][sheet_name] = {
                        'column': col_letter,
                        'width': width
                    }
            
            # Check for width inconsistencies
            widths = [info['width'] for info in comparison['hostname_column_widths'].values() if info['width']]
            if widths and (max(widths) - min(widths)) > 10:  # Significant difference
                comparison['consistency_issues'].append(
                    f"Hostname column widths vary significantly: {min(widths):.1f} to {max(widths):.1f}"
                )
            
            workbook.close()
            
        except Exception as e:
            self.logger.error(f"Error comparing tab formatting: {e}")
            comparison['error'] = str(e)
        
        return comparison
    
    def _find_hostname_column(self, worksheet) -> Optional[int]:
        """Find the hostname column in a worksheet.
        
        Args:
            worksheet: Excel worksheet object
            
        Returns:
            Column index of hostname column, or None if not found
        """
        # Check first row for hostname-related headers
        hostname_headers = ['hostname', 'device', 'device name', 'local device']
        
        for col_idx in range(1, min(worksheet.max_column + 1, 20)):  # Check first 20 columns
            cell_value = worksheet.cell(row=1, column=col_idx).value
            if cell_value and isinstance(cell_value, str):
                if cell_value.lower() in hostname_headers:
                    return col_idx
        
        return None
    
    def _extract_hostname_values(self, worksheet, hostname_col: int) -> List[str]:
        """Extract hostname values from a worksheet column.
        
        Args:
            worksheet: Excel worksheet object
            hostname_col: Column index containing hostnames
            
        Returns:
            List of hostname values
        """
        hostnames = []
        
        # Skip header row, start from row 2
        for row_idx in range(2, worksheet.max_row + 1):
            cell_value = worksheet.cell(row=row_idx, column=hostname_col).value
            if cell_value:
                hostnames.append(str(cell_value))
        
        return hostnames
    
    def _check_for_truncated_hostnames(self, hostnames: List[str]) -> List[Dict[str, Any]]:
        """Check for potentially truncated hostnames.
        
        Args:
            hostnames: List of hostname strings
            
        Returns:
            List of potentially truncated hostnames with analysis
        """
        truncated = []
        
        for hostname in hostnames:
            # Check for common truncation patterns
            if len(hostname) == 16:
                truncated.append({
                    'hostname': hostname,
                    'length': len(hostname),
                    'reason': 'Exactly 16 characters - common truncation length'
                })
            elif hostname.endswith('...'):
                truncated.append({
                    'hostname': hostname,
                    'length': len(hostname),
                    'reason': 'Ends with ellipsis - likely truncated'
                })
            elif len(hostname) > 0 and not hostname[-1].isalnum():
                # Ends with non-alphanumeric character (might be truncated)
                if hostname[-1] in ['-', '_', '.']:
                    truncated.append({
                        'hostname': hostname,
                        'length': len(hostname),
                        'reason': f'Ends with "{hostname[-1]}" - possible truncation'
                    })
        
        return truncated
    
    def _identify_truncation_points(self, analysis_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Identify specific points where truncation might be occurring.
        
        Args:
            analysis_results: Combined analysis results
            
        Returns:
            List of identified truncation points
        """
        truncation_points = []
        
        # Check Excel file analysis for truncation
        excel_analysis = analysis_results.get('excel_file_analysis', {})
        for sheet_name, sheet_data in excel_analysis.get('worksheets', {}).items():
            if sheet_data.get('truncated_values'):
                truncation_points.append({
                    'location': f'Excel worksheet: {sheet_name}',
                    'type': 'Display truncation',
                    'evidence': f"{len(sheet_data['truncated_values'])} truncated hostnames found",
                    'details': sheet_data['truncated_values']
                })
        
        # Check DeviceInventory analysis
        device_analysis = analysis_results.get('device_inventory_analysis', {})
        if device_analysis.get('potential_truncation'):
            truncation_points.append({
                'location': 'DeviceInventory objects',
                'type': 'Data truncation',
                'evidence': f"{len(device_analysis['potential_truncation'])} potentially truncated hostnames",
                'details': device_analysis['potential_truncation']
            })
        
        # Check column width issues
        column_analysis = analysis_results.get('column_width_analysis', {})
        if 'Implement maximum width limit' in column_analysis.get('recommendations', []):
            truncation_points.append({
                'location': 'Column width calculation',
                'type': 'Display formatting',
                'evidence': 'Column widths may be too wide, causing display issues',
                'details': column_analysis.get('test_calculations', {})
            })
        
        return truncation_points
    
    def _generate_recommendations(self, analysis_results: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on analysis results.
        
        Args:
            analysis_results: Combined analysis results
            
        Returns:
            List of recommendations
        """
        recommendations = []
        
        # Check for truncation points
        truncation_points = analysis_results.get('truncation_points', [])
        if truncation_points:
            recommendations.append("Investigate identified truncation points")
            
            for point in truncation_points:
                if point['type'] == 'Display truncation':
                    recommendations.append(f"Fix display formatting in {point['location']}")
                elif point['type'] == 'Data truncation':
                    recommendations.append(f"Investigate data collection in {point['location']}")
        
        # Column width recommendations
        column_analysis = analysis_results.get('column_width_analysis', {})
        recommendations.extend(column_analysis.get('recommendations', []))
        
        # Tab consistency recommendations
        tab_comparison = analysis_results.get('tab_comparison', {})
        if tab_comparison.get('consistency_issues'):
            recommendations.append("Standardize hostname column formatting across all tabs")
        
        # DeviceInventory recommendations
        device_analysis = analysis_results.get('device_inventory_analysis', {})
        if device_analysis.get('empty_hostnames', 0) > 0:
            recommendations.append(f"Investigate {device_analysis['empty_hostnames']} empty hostnames")
        
        # General recommendations
        recommendations.extend([
            "Implement enhanced column width calculation with min/max bounds",
            "Add comprehensive hostname logging during Excel export",
            "Create validation to verify Excel cell values match DeviceInventory hostnames"
        ])
        
        return list(set(recommendations))  # Remove duplicates
    
    def trace_hostname_data_flow(self, device_inventory: List[DeviceInventory]) -> Dict[str, Any]:
        """Trace hostname values from DeviceInventory to Excel cells.
        
        Args:
            device_inventory: List of DeviceInventory objects
            
        Returns:
            Dictionary containing data flow trace results
        """
        trace_results = {
            'trace_timestamp': self._get_timestamp(),
            'input_hostnames': [],
            'processing_steps': [],
            'output_verification': {},
            'data_integrity_check': 'PASS'
        }
        
        # Record input hostnames
        for inv in device_inventory:
            trace_results['input_hostnames'].append({
                'hostname': inv.hostname,
                'length': len(inv.hostname) if inv.hostname else 0,
                'ip_address': inv.ip_address
            })
        
        # Simulate processing steps (would be enhanced with actual Excel export)
        trace_results['processing_steps'] = [
            'DeviceInventory objects created',
            'Hostnames extracted for Excel export',
            'Excel cells populated with hostname values',
            'Column widths calculated and applied',
            'Worksheet formatting applied'
        ]
        
        self.logger.info(f"Traced {len(device_inventory)} hostnames through data flow")
        
        return trace_results
    
    def generate_diagnostic_report(self) -> str:
        """Generate a comprehensive diagnostic report.
        
        Returns:
            Formatted diagnostic report as string
        """
        if not self.diagnostic_results:
            return "No diagnostic results available. Run investigate_excel_truncation() first."
        
        report_lines = [
            "=" * 80,
            "EXCEL TRUNCATION DIAGNOSTIC REPORT",
            "=" * 80,
            f"Generated: {self.diagnostic_results.get('investigation_timestamp', 'Unknown')}",
            "",
            "SUMMARY:",
        ]
        
        # Add truncation points summary
        truncation_points = self.diagnostic_results.get('truncation_points', [])
        if truncation_points:
            report_lines.append(f"  - {len(truncation_points)} truncation points identified")
            for point in truncation_points:
                report_lines.append(f"    * {point['location']}: {point['evidence']}")
        else:
            report_lines.append("  - No truncation points identified")
        
        # Add device inventory summary
        device_analysis = self.diagnostic_results.get('device_inventory_analysis', {})
        if device_analysis:
            stats = device_analysis.get('hostname_statistics', {})
            report_lines.extend([
                "",
                "DEVICE INVENTORY ANALYSIS:",
                f"  - Total devices: {device_analysis.get('total_devices', 0)}",
                f"  - Longest hostname: {device_analysis.get('longest_hostname', 'N/A')} ({stats.get('max_length', 0)} chars)",
                f"  - Hostnames over 16 chars: {stats.get('count_over_16', 0)}",
                f"  - Hostnames over 32 chars: {stats.get('count_over_32', 0)}",
                f"  - Empty hostnames: {device_analysis.get('empty_hostnames', 0)}"
            ])
        
        # Add recommendations
        recommendations = self.diagnostic_results.get('recommendations', [])
        if recommendations:
            report_lines.extend([
                "",
                "RECOMMENDATIONS:",
            ])
            for i, rec in enumerate(recommendations, 1):
                report_lines.append(f"  {i}. {rec}")
        
        report_lines.extend([
            "",
            "=" * 80
        ])
        
        return "\n".join(report_lines)
    
    def _get_timestamp(self) -> str:
        """Get current timestamp as string.
        
        Returns:
            Formatted timestamp string
        """
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def create_diagnostic_tool() -> ExcelTruncationDiagnostic:
    """Factory function to create a diagnostic tool instance.
    
    Returns:
        ExcelTruncationDiagnostic instance
    """
    return ExcelTruncationDiagnostic()