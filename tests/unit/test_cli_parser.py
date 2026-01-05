#!/usr/bin/env python3
"""
Unit tests for CLI argument validation in CDP Network Discovery Tool
Author: Mark Oldham

Tests CLI argument parsing, validation, and error handling.
Requirements: 7.1, 7.3, 7.4
"""

import unittest
import sys
import os
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock
from io import StringIO

# Add the project root to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from cdp_walker.cli import CLIParser
from cdp_walker.config import ConfigManager


class TestCLIParser(unittest.TestCase):
    """Test CLI argument parsing and validation."""

    def setUp(self):
        """Set up test fixtures."""
        # Create temporary directory for test files
        self.test_dir = tempfile.mkdtemp()
        self.test_config_path = os.path.join(self.test_dir, 'test_config.ini')
        self.config_manager = ConfigManager(self.test_config_path)
        self.cli_parser = CLIParser(self.config_manager)

    def tearDown(self):
        """Clean up test fixtures."""
        # Remove temporary directory
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_parser_creation(self):
        """Test that CLIParser can be created successfully."""
        parser = CLIParser()
        self.assertIsNotNone(parser)
        self.assertIsNotNone(parser.parser)

    def test_default_values_from_config(self):
        """Test that default values are loaded from configuration.
        
        Requirements: 7.3 - Default values
        """
        # Create config with custom defaults
        config_data = {
            'max_depth': 3,
            'concurrency': 5,
            'output_dir': './custom_reports',
            'dns_lookup': True
        }
        self.config_manager.save_config(config_data)
        
        # Create new parser with this config
        parser = CLIParser(self.config_manager)
        
        # Parse minimal arguments
        args = parser.parse_arguments(['--seed-host', '192.168.1.1'])
        
        # Verify defaults from config are used
        self.assertEqual(args.max_depth, 3)
        self.assertEqual(args.concurrency, 5)
        self.assertEqual(args.output_dir, './custom_reports')
        self.assertTrue(args.dns_lookup)

    def test_cli_overrides_config_defaults(self):
        """Test that CLI arguments override configuration defaults.
        
        Requirements: 7.3 - CLI override behavior
        """
        # Create config with defaults
        config_data = {
            'max_depth': 1,
            'concurrency': 10,
            'output_dir': './reports'
        }
        self.config_manager.save_config(config_data)
        
        # Create parser and override with CLI args
        parser = CLIParser(self.config_manager)
        args = parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--max-depth', '5',
            '--concurrency', '20',
            '--output-dir', './custom'
        ])
        
        # Verify CLI args override config
        self.assertEqual(args.max_depth, 5)
        self.assertEqual(args.concurrency, 20)
        self.assertEqual(args.output_dir, './custom')

    def test_valid_platform_parameter(self):
        """Test valid platform parameter values.
        
        Requirements: 7.1 - Platform parameter validation
        """
        valid_platforms = ['ios', 'iosxe', 'nxos']
        
        for platform in valid_platforms:
            with self.subTest(platform=platform):
                args = self.cli_parser.parse_arguments([
                    '--seed-host', '192.168.1.1',
                    '--seed-platform', platform
                ])
                self.assertEqual(args.seed_platform, platform)

    def test_invalid_platform_parameter(self):
        """Test invalid platform parameter values.
        
        Requirements: 7.4 - Invalid input validation
        """
        invalid_platforms = ['invalid', 'cisco', 'juniper', '']
        
        for platform in invalid_platforms:
            with self.subTest(platform=platform):
                with self.assertRaises(SystemExit):
                    self.cli_parser.parse_arguments([
                        '--seed-host', '192.168.1.1',
                        '--seed-platform', platform
                    ])

    def test_max_depth_validation(self):
        """Test max-depth parameter validation.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Test valid values
        valid_depths = [0, 1, 5, 10]
        for depth in valid_depths:
            with self.subTest(depth=depth):
                args = self.cli_parser.parse_arguments([
                    '--seed-host', '192.168.1.1',
                    '--max-depth', str(depth)
                ])
                self.assertEqual(args.max_depth, depth)

        # Test invalid values
        invalid_depths = [-1, -5]
        for depth in invalid_depths:
            with self.subTest(depth=depth):
                with self.assertRaises(SystemExit):
                    self.cli_parser.parse_arguments([
                        '--seed-host', '192.168.1.1',
                        '--max-depth', str(depth)
                    ])

    def test_concurrency_validation(self):
        """Test concurrency parameter validation.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Test valid values
        valid_concurrency = [1, 5, 10, 50, 100]
        for concurrency in valid_concurrency:
            with self.subTest(concurrency=concurrency):
                args = self.cli_parser.parse_arguments([
                    '--seed-host', '192.168.1.1',
                    '--concurrency', str(concurrency)
                ])
                self.assertEqual(args.concurrency, concurrency)

        # Test invalid values
        invalid_concurrency = [0, -1, 101, 200]
        for concurrency in invalid_concurrency:
            with self.subTest(concurrency=concurrency):
                with self.assertRaises(SystemExit):
                    self.cli_parser.parse_arguments([
                        '--seed-host', '192.168.1.1',
                        '--concurrency', str(concurrency)
                    ])

    def test_ssh_key_file_validation(self):
        """Test SSH key file validation.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Test with valid key file
        key_file = os.path.join(self.test_dir, 'test_key')
        Path(key_file).touch()  # Create empty file
        
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--key', key_file
        ])
        self.assertEqual(args.key, key_file)

        # Test with non-existent key file
        non_existent_key = os.path.join(self.test_dir, 'non_existent_key')
        with self.assertRaises(SystemExit):
            self.cli_parser.parse_arguments([
                '--seed-host', '192.168.1.1',
                '--key', non_existent_key
            ])

        # Test with directory instead of file
        key_dir = os.path.join(self.test_dir, 'key_dir')
        os.makedirs(key_dir)
        with self.assertRaises(SystemExit):
            self.cli_parser.parse_arguments([
                '--seed-host', '192.168.1.1',
                '--key', key_dir
            ])

    def test_output_path_validation(self):
        """Test output path validation.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Test valid .xlsx file
        valid_output = os.path.join(self.test_dir, 'output.xlsx')
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--out', valid_output
        ])
        self.assertEqual(args.out_path, valid_output)

        # Test invalid extension
        invalid_output = os.path.join(self.test_dir, 'output.txt')
        with self.assertRaises(SystemExit):
            self.cli_parser.parse_arguments([
                '--seed-host', '192.168.1.1',
                '--out', invalid_output
            ])

        # Test non-existent parent directory
        invalid_dir_output = os.path.join(self.test_dir, 'nonexistent', 'output.xlsx')
        with self.assertRaises(SystemExit):
            self.cli_parser.parse_arguments([
                '--seed-host', '192.168.1.1',
                '--out', invalid_dir_output
            ])

    def test_output_directory_validation(self):
        """Test output directory validation and creation.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Test with existing directory
        existing_dir = os.path.join(self.test_dir, 'existing')
        os.makedirs(existing_dir)
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--output-dir', existing_dir
        ])
        self.assertEqual(args.output_dir, existing_dir)

        # Test with non-existent directory (should be created)
        new_dir = os.path.join(self.test_dir, 'new_dir')
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--output-dir', new_dir
        ])
        self.assertEqual(args.output_dir, new_dir)
        self.assertTrue(os.path.exists(new_dir))

    def test_log_file_validation(self):
        """Test log file path validation.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Test valid log file path
        valid_log = os.path.join(self.test_dir, 'test.log')
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--log-file', valid_log
        ])
        self.assertEqual(args.log_file, valid_log)

        # Test log file in non-existent directory
        invalid_log = os.path.join(self.test_dir, 'nonexistent', 'test.log')
        with self.assertRaises(SystemExit):
            self.cli_parser.parse_arguments([
                '--seed-host', '192.168.1.1',
                '--log-file', invalid_log
            ])

    @patch('builtins.input')
    def test_required_seed_host_prompt(self, mock_input):
        """Test that missing seed host prompts user for input.
        
        Requirements: 7.1 - Required parameter validation
        """
        mock_input.return_value = '192.168.1.100'
        
        args = self.cli_parser.parse_arguments([])
        self.cli_parser.validate_required_options(args, self.config_manager)
        
        # Verify seed_host was set from user input
        self.assertEqual(args.seed_host, '192.168.1.100')
        mock_input.assert_called_once()

    @patch('builtins.input')
    def test_empty_seed_host_input_error(self, mock_input):
        """Test that empty seed host input causes error.
        
        Requirements: 7.1 - Required parameter validation
        """
        mock_input.return_value = ''
        
        args = self.cli_parser.parse_arguments([])
        
        with self.assertRaises(SystemExit):
            self.cli_parser.validate_required_options(args, self.config_manager)

    @patch('builtins.input')
    def test_keyboard_interrupt_during_prompt(self, mock_input):
        """Test handling of keyboard interrupt during seed host prompt.
        
        Requirements: 7.1 - Required parameter validation
        """
        mock_input.side_effect = KeyboardInterrupt()
        
        args = self.cli_parser.parse_arguments([])
        
        with self.assertRaises(SystemExit):
            self.cli_parser.validate_required_options(args, self.config_manager)

    def test_boolean_flag_defaults(self):
        """Test boolean flag default values.
        
        Requirements: 7.3 - Default values
        """
        args = self.cli_parser.parse_arguments(['--seed-host', '192.168.1.1'])
        
        # Test default boolean values
        self.assertFalse(args.dns_lookup)
        self.assertFalse(args.strict_hostkey_check)
        self.assertFalse(args.save_test_credentials)
        self.assertFalse(args.generate_graphviz)
        self.assertFalse(args.generate_powerpoint)
        self.assertFalse(args.generate_diagrams)

    def test_boolean_flag_activation(self):
        """Test boolean flag activation.
        
        Requirements: 7.3 - Boolean flag behavior
        """
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--dns-lookup',
            '--strict-hostkey-check',
            '--save-test-credentials',
            '--generate-graphviz',
            '--generate-powerpoint'
        ])
        
        # Test activated boolean values
        self.assertTrue(args.dns_lookup)
        self.assertTrue(args.strict_hostkey_check)
        self.assertTrue(args.save_test_credentials)
        self.assertTrue(args.generate_graphviz)
        self.assertTrue(args.generate_powerpoint)

    def test_help_text_generation(self):
        """Test that help text can be generated without errors.
        
        Requirements: 7.3 - Help functionality
        """
        help_text = self.cli_parser.get_help_text()
        self.assertIsInstance(help_text, str)
        self.assertIn('CDP Network Discovery Tool', help_text)
        self.assertIn('--seed-host', help_text)

    def test_version_argument(self):
        """Test version argument functionality.
        
        Requirements: 7.3 - Version display
        """
        with self.assertRaises(SystemExit):
            # Version argument should cause SystemExit (normal behavior)
            self.cli_parser.parse_arguments(['--version'])

    def test_configuration_update_after_validation(self):
        """Test that configuration is updated after successful validation.
        
        Requirements: 7.3 - Configuration management
        """
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--max-depth', '3',
            '--concurrency', '15',
            '--dns-lookup'
        ])
        
        # Validate and update configuration
        self.cli_parser.validate_required_options(args, self.config_manager)
        
        # Verify configuration was updated
        config = self.config_manager.load_config()
        self.assertEqual(config.get('max_depth'), 3)
        self.assertEqual(config.get('concurrency'), 15)
        self.assertTrue(config.get('dns_lookup'))

    def test_multiple_validation_errors(self):
        """Test handling of multiple validation errors at once.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Create arguments with multiple validation errors
        with self.assertRaises(SystemExit):
            self.cli_parser.parse_arguments([
                '--seed-host', '192.168.1.1',
                '--max-depth', '-1',  # Invalid: negative
                '--concurrency', '0',  # Invalid: zero
                '--key', '/nonexistent/key',  # Invalid: file doesn't exist
                '--out', 'invalid.txt'  # Invalid: wrong extension
            ])

    def test_edge_case_numeric_values(self):
        """Test edge case numeric values for validation.
        
        Requirements: 7.4 - Invalid input validation
        """
        # Test boundary values for max_depth
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--max-depth', '0'  # Minimum valid value
        ])
        self.assertEqual(args.max_depth, 0)

        # Test boundary values for concurrency
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--concurrency', '1'  # Minimum valid value
        ])
        self.assertEqual(args.concurrency, 1)

        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--concurrency', '100'  # Maximum valid value
        ])
        self.assertEqual(args.concurrency, 100)

    def test_diagram_generation_flags(self):
        """Test diagram generation flag functionality.
        
        Requirements: 7.10 - Visio diagram generation flag
        """
        # Test Visio diagram flag
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--generate-visio'
        ])
        self.assertTrue(args.generate_visio)

        # Test without Visio flag (should be False by default)
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1'
        ])
        self.assertFalse(args.generate_visio)
        self.assertFalse(args.generate_visio)

    def test_visio_flag_explicit(self):
        """Test that --generate-visio flag works correctly.
        
        Requirements: 7.10 - Visio diagram generation flag
        """
        # Test with explicit Visio flag
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--generate-visio'
        ])
        self.assertTrue(args.generate_visio)
        
        # Test without any flags (should default to False)
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1'
        ])
        self.assertFalse(args.generate_visio)

    @patch('builtins.print')
    def test_default_visio_generation(self, mock_print):
        """Test default Visio generation when no diagram flags specified.
        
        Requirements: 7.11 - Excel reports by default
        """
        args = self.cli_parser.parse_arguments(['--seed-host', '192.168.1.1'])
        
        # Initially Visio flag should be disabled by default
        self.assertFalse(args.generate_visio)
        
        # After validation, Visio should remain disabled by default
        self.cli_parser.validate_required_options(args, self.config_manager)
        self.assertFalse(args.generate_visio)
        
        # Should not print message about defaulting to Visio (since it's disabled by default)
        # No print calls expected for diagram defaults

    def test_multiple_diagram_flags(self):
        """Test multiple diagram generation flags can be specified simultaneously.
        
        Requirements: 7.15 - Multiple diagram formats
        """
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--generate-visio',
            '--generate-graphviz',
            '--generate-powerpoint'
        ])
        
        self.assertTrue(args.generate_visio)
        self.assertTrue(args.generate_graphviz)
        self.assertTrue(args.generate_powerpoint)

    def test_diagram_flags_configuration_update(self):
        """Test that diagram flags are saved to configuration.
        
        Requirements: 7.3 - Configuration management
        """
        args = self.cli_parser.parse_arguments([
            '--seed-host', '192.168.1.1',
            '--generate-visio',
            '--generate-graphviz'
        ])
        
        # Validate and update configuration
        self.cli_parser.validate_required_options(args, self.config_manager)
        
        # Verify configuration was updated
        config = self.config_manager.load_config()
        self.assertTrue(config.get('generate_visio'))
        self.assertTrue(config.get('generate_graphviz'))
        self.assertFalse(config.get('generate_powerpoint'))
        self.assertFalse(config.get('generate_diagrams'))


if __name__ == '__main__':
    unittest.main()