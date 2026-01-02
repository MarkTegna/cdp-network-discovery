#!/usr/bin/env python3
"""
Basic validation tests for CDP Network Discovery Tool
Author: Mark Oldham
Version: 1.0.0

These tests validate that all modules can be imported and basic functionality works.
"""

import unittest
import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))


class TestBasicValidation(unittest.TestCase):
    """Basic validation tests for core functionality."""

    def test_all_modules_import(self):
        """Test that all core modules can be imported without errors."""
        try:
            import cdp_walker
            from cdp_walker.auth import AuthManager
            from cdp_walker.cli import CLIParser
            from cdp_walker.config import ConfigManager
            from cdp_walker.export import ExcelExporter
            from cdp_walker.network import NetworkWalker, SSHManager
            from cdp_walker.parser import CDPParser
            import cdp_walker.logging_config
        except ImportError as e:
            self.fail(f"Failed to import modules: {e}")

    def test_cli_parser_creation(self):
        """Test that CLIParser can be created and basic functionality works."""
        from cdp_walker.cli import CLIParser
        
        parser = CLIParser()
        self.assertIsNotNone(parser)
        
        # Test that help can be generated without errors
        try:
            args = parser.parse_arguments(['--help'])
        except SystemExit:
            # argparse calls sys.exit() for --help, which is expected
            pass

    def test_config_manager_creation(self):
        """Test that ConfigManager can be created."""
        from cdp_walker.config import ConfigManager
        
        # Use a temporary config file path
        config_manager = ConfigManager('test_temp.ini')
        self.assertIsNotNone(config_manager)

    def test_cdp_parser_creation(self):
        """Test that CDPParser can be created."""
        from cdp_walker.parser import CDPParser
        
        parser = CDPParser()
        self.assertIsNotNone(parser)

    def test_auth_manager_creation(self):
        """Test that AuthManager can be created."""
        from cdp_walker.auth import AuthManager
        
        auth_manager = AuthManager()
        self.assertIsNotNone(auth_manager)

    def test_excel_exporter_creation(self):
        """Test that ExcelExporter can be created."""
        from cdp_walker.export import ExcelExporter
        
        exporter = ExcelExporter('test_output.xlsx')
        self.assertIsNotNone(exporter)

    def test_ssh_manager_creation(self):
        """Test that SSHManager can be created."""
        from cdp_walker.network import SSHManager
        
        ssh_manager = SSHManager()
        self.assertIsNotNone(ssh_manager)

    def test_network_walker_creation(self):
        """Test that NetworkWalker can be created."""
        from cdp_walker.network import NetworkWalker
        
        auth_params = {
            'username': 'test',
            'password': 'test',
            'device_type': 'cisco_ios'
        }
        
        walker = NetworkWalker(max_depth=1, concurrency=1, auth_params=auth_params, 
                              exclude_platforms="", exclude_capabilities="")
        self.assertIsNotNone(walker)


if __name__ == '__main__':
    unittest.main()