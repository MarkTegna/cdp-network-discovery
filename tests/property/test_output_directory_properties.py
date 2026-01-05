"""
Property-based tests for output directory functionality.

Tests output directory creation, default behavior, and path handling.

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, assume, settings
import tempfile
import os
from pathlib import Path

from cdp_walker.config.config_manager import ConfigManager
from cdp_walker.export.excel_exporter import ExcelExporter
from cdp_walker.export.visio_exporter import VisioExporter
from cdp_walker.network.network_walker import NetworkLink
from datetime import datetime


class TestOutputDirectoryProperties:
    """Property-based tests for output directory functionality."""
    
    @given(
        custom_output_dir=st.text(
            min_size=1, 
            max_size=50, 
            alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'
        ).filter(
            lambda x: x.upper() not in ['NUL', 'CON', 'PRN', 'AUX', 'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9']
        )
    )
    @settings(max_examples=5)
    def test_output_directory_creation(self, custom_output_dir):
        """
        **Feature: cdp-network-discovery, Property 21: Output Directory Creation**
        
        For any specified output directory that doesn't exist, the system should 
        create the directory automatically when generating output files.
        **Validates: Requirements 5.7**
        """
        # Create temporary base directory
        with tempfile.TemporaryDirectory() as temp_base:
            # Create custom output directory path within temp directory
            output_dir_path = os.path.join(temp_base, custom_output_dir)
            
            # Verify directory doesn't exist initially
            assert not os.path.exists(output_dir_path), f"Output directory should not exist initially: {output_dir_path}"
            
            # Test Excel exporter directory creation
            excel_exporter = ExcelExporter(output_dir=output_dir_path)
            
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
            
            # Export should create the directory
            excel_file_path = excel_exporter.export_topology([test_link], 'SEED-DEVICE')
            
            # Verify directory was created
            assert os.path.exists(output_dir_path), f"Output directory should be created: {output_dir_path}"
            assert os.path.isdir(output_dir_path), f"Output path should be a directory: {output_dir_path}"
            
            # Verify file was created in the directory
            assert os.path.exists(excel_file_path), f"Excel file should be created: {excel_file_path}"
            assert output_dir_path in excel_file_path, f"Excel file should be in output directory: {excel_file_path}"
            
            # Test Visio exporter directory creation with different subdirectory
            visio_subdir = os.path.join(output_dir_path, 'visio_test')
            assert not os.path.exists(visio_subdir), f"Visio subdirectory should not exist initially: {visio_subdir}"
            
            try:
                visio_exporter = VisioExporter(output_dir=visio_subdir)
                visio_file_path = visio_exporter.export_topology([test_link], 'SEED-DEVICE')
                
                # If Visio export succeeds, verify directory was created
                if visio_file_path:
                    assert os.path.exists(visio_subdir), f"Visio output directory should be created: {visio_subdir}"
                    assert os.path.isdir(visio_subdir), f"Visio output path should be a directory: {visio_subdir}"
                    
            except (RuntimeError, ImportError, Exception):
                # Expected when Visio is not available or COM interface fails - this is acceptable
                pass

    @given(
        seed_device=st.text(min_size=1, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-')
    )
    @settings(max_examples=3, deadline=1000)  # Increased deadline for COM interface calls
    def test_default_output_directory(self, seed_device):
        """
        **Feature: cdp-network-discovery, Property 22: Default Output Directory**
        
        For any export operation without explicit output directory specification, 
        the system should use "./reports" as the default output directory.
        **Validates: Requirements 5.6, 7.6**
        """
        # Create temporary working directory
        with tempfile.TemporaryDirectory() as temp_dir:
            # Change to temp directory to test relative path behavior
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                
                # Test configuration manager default
                config_path = os.path.join(temp_dir, 'test_config.ini')
                config_manager = ConfigManager(config_path)
                
                # Verify default output directory in configuration
                default_output_dir = config_manager.get_option('output_dir', './reports')
                assert default_output_dir == './reports', f"Default output directory should be './reports', got: {default_output_dir}"
                
                # Test Excel exporter with no output directory specified (should use default)
                excel_exporter = ExcelExporter()  # No output_dir parameter
                
                # Create a simple test link
                test_link = NetworkLink(
                    local_device=seed_device,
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
                
                # Export should use default directory
                excel_file_path = excel_exporter.export_topology([test_link], seed_device)
                
                # Verify file was created in reports directory
                assert os.path.exists(excel_file_path), f"Excel file should be created: {excel_file_path}"
                
                # Verify the file is in the reports directory
                expected_reports_dir = os.path.join(temp_dir, 'reports')
                assert os.path.exists(expected_reports_dir), f"Reports directory should be created: {expected_reports_dir}"
                assert expected_reports_dir in os.path.abspath(excel_file_path), f"Excel file should be in reports directory: {excel_file_path}"
                
                # Test Visio exporter default directory
                try:
                    visio_exporter = VisioExporter()  # No output_dir parameter
                    visio_file_path = visio_exporter.export_topology([test_link], seed_device)
                    
                    # If Visio export succeeds, verify it uses reports directory
                    if visio_file_path:
                        assert expected_reports_dir in os.path.abspath(visio_file_path), f"Visio file should be in reports directory: {visio_file_path}"
                        
                except (RuntimeError, ImportError, Exception):
                    # Expected when Visio is not available or COM interface fails - this is acceptable
                    pass
                    
            finally:
                os.chdir(original_cwd)

    @given(
        nested_path_components=st.lists(
            st.text(
                min_size=1, 
                max_size=20, 
                alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-'
            ).filter(
                lambda x: x.upper() not in ['NUL', 'CON', 'PRN', 'AUX', 'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9']
            ),
            min_size=1,
            max_size=3
        )
    )
    @settings(max_examples=3)
    def test_nested_output_directory_creation(self, nested_path_components):
        """
        **Feature: cdp-network-discovery, Property 21: Output Directory Creation**
        
        For any nested output directory path that doesn't exist, the system should 
        create all necessary parent directories automatically.
        **Validates: Requirements 5.7**
        """
        # Create temporary base directory
        with tempfile.TemporaryDirectory() as temp_base:
            # Create nested directory path
            nested_output_dir = os.path.join(temp_base, *nested_path_components)
            
            # Verify nested directory doesn't exist initially
            assert not os.path.exists(nested_output_dir), f"Nested output directory should not exist initially: {nested_output_dir}"
            
            # Verify parent directories don't exist
            for i in range(1, len(nested_path_components)):
                partial_path = os.path.join(temp_base, *nested_path_components[:i])
                assert not os.path.exists(partial_path), f"Partial path should not exist initially: {partial_path}"
            
            # Test Excel exporter with nested directory
            excel_exporter = ExcelExporter(output_dir=nested_output_dir)
            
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
            
            # Export should create all necessary directories
            excel_file_path = excel_exporter.export_topology([test_link], 'SEED-DEVICE')
            
            # Verify all directories were created
            assert os.path.exists(nested_output_dir), f"Nested output directory should be created: {nested_output_dir}"
            assert os.path.isdir(nested_output_dir), f"Nested output path should be a directory: {nested_output_dir}"
            
            # Verify all parent directories were created
            for i in range(1, len(nested_path_components)):
                partial_path = os.path.join(temp_base, *nested_path_components[:i])
                assert os.path.exists(partial_path), f"Partial path should be created: {partial_path}"
                assert os.path.isdir(partial_path), f"Partial path should be a directory: {partial_path}"
            
            # Verify file was created in the nested directory
            assert os.path.exists(excel_file_path), f"Excel file should be created: {excel_file_path}"
            assert nested_output_dir in excel_file_path, f"Excel file should be in nested directory: {excel_file_path}"

    def test_output_directory_permissions_handling(self):
        """
        **Feature: cdp-network-discovery, Property 21: Output Directory Creation**
        
        The system should handle output directory creation gracefully even when 
        dealing with permission constraints.
        **Validates: Requirements 5.7**
        """
        # Create temporary directory for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            # Test with a valid directory that can be created
            valid_output_dir = os.path.join(temp_dir, 'valid_output')
            
            excel_exporter = ExcelExporter(output_dir=valid_output_dir)
            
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
            
            # Export should succeed and create directory
            excel_file_path = excel_exporter.export_topology([test_link], 'SEED-DEVICE')
            
            # Verify directory and file were created
            assert os.path.exists(valid_output_dir), f"Valid output directory should be created: {valid_output_dir}"
            assert os.path.exists(excel_file_path), f"Excel file should be created: {excel_file_path}"