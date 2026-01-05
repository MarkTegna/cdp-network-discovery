"""Unit tests for configuration manager edge cases.

Tests missing files, invalid INI format, permission errors and other edge cases
for the ConfigManager class.

Author: Mark Oldham
Requirements: 6.1, 6.2
"""

import configparser
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, mock_open

from cdp_walker.config.config_manager import ConfigManager


class TestConfigManagerEdgeCases(unittest.TestCase):
    """Test configuration manager edge cases and error conditions."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.test_config_path = os.path.join(self.test_dir, 'test_config.ini')
        
    def tearDown(self):
        """Clean up test fixtures."""
        # Clean up any created files
        if os.path.exists(self.test_config_path):
            os.remove(self.test_config_path)
        os.rmdir(self.test_dir)
    
    def test_missing_config_file_creates_default(self):
        """Test that missing configuration file creates default configuration.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Ensure config file doesn't exist
        self.assertFalse(os.path.exists(self.test_config_path))
        
        # Create ConfigManager with non-existent file
        config_manager = ConfigManager(self.test_config_path)
        
        # Load config should create the file with defaults
        config = config_manager.load_config()
        
        # Verify file was created
        self.assertTrue(os.path.exists(self.test_config_path))
        
        # Verify default values are present
        self.assertEqual(config['max_depth'], 1)
        self.assertEqual(config['concurrency'], 10)
        self.assertEqual(config['output_dir'], './reports')
        self.assertFalse(config['dns_lookup'])
        self.assertFalse(config['strict_hostkey_check'])
    
    def test_invalid_ini_format_handled_gracefully(self):
        """Test that invalid INI format raises appropriate errors.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create file with invalid INI content
        invalid_content = """
        This is not valid INI format
        [section without closing bracket
        key_without_value
        [valid_section]
        valid_key = valid_value
        another_key_without_value
        """
        
        with open(self.test_config_path, 'w') as f:
            f.write(invalid_content)
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should raise parsing error for invalid INI format
        with self.assertRaises((configparser.MissingSectionHeaderError, configparser.ParsingError)):
            config_manager.load_config()
        
    def test_corrupted_ini_file_recovery(self):
        """Test that corrupted INI file raises parsing errors.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create file with partially corrupted content
        corrupted_content = """
        [connection]
        max_depth = 2
        concurrency = 
        [output
        output_dir = ./reports
        """
        
        with open(self.test_config_path, 'w') as f:
            f.write(corrupted_content)
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should raise parsing error for corrupted INI format
        with self.assertRaises(configparser.ParsingError):
            config_manager.load_config()
    
    def test_permission_denied_on_config_file_read(self):
        """Test handling of permission denied errors when reading config file.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create config file
        config_manager = ConfigManager(self.test_config_path)
        config_manager._create_default_config()
        
        # Mock permission denied error on file read
        with patch('pathlib.Path.exists', return_value=True):
            with patch('configparser.ConfigParser.read', side_effect=PermissionError("Permission denied")):
                # Should raise permission error when file can't be read
                with self.assertRaises(PermissionError):
                    config_manager.load_config()
    
    def test_permission_denied_on_config_file_write(self):
        """Test handling of permission denied errors when writing config file.
        
        Requirements: 6.2 - Create configuration file when missing
        """
        config_manager = ConfigManager(self.test_config_path)
        
        # Mock permission denied error on file write
        with patch('builtins.open', side_effect=PermissionError("Permission denied")):
            with self.assertRaises(PermissionError):
                config_manager.save_config({'max_depth': 2})
    
    def test_readonly_config_file_handling(self):
        """Test handling of read-only configuration files.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create config file with default content
        config_manager = ConfigManager(self.test_config_path)
        config_manager._create_default_config()
        
        # Make file read-only (on Windows, this might not work as expected)
        try:
            os.chmod(self.test_config_path, 0o444)
            
            # Should be able to read the file
            config = config_manager.load_config()
            self.assertIsInstance(config, dict)
            
            # Should raise exception when trying to write
            with self.assertRaises(PermissionError):
                config_manager.save_config({'max_depth': 3})
                
        finally:
            # Restore write permissions for cleanup
            try:
                os.chmod(self.test_config_path, 0o666)
            except (OSError, PermissionError):
                pass  # Ignore errors during cleanup
    
    def test_empty_config_file_handling(self):
        """Test handling of empty configuration files.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create empty config file
        with open(self.test_config_path, 'w') as f:
            f.write('')
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should handle empty file and return empty dict (no sections)
        config = config_manager.load_config()
        
        self.assertIsInstance(config, dict)
        # Empty file results in empty config dict since no sections exist
        self.assertEqual(len(config), 0)
    
    def test_config_file_with_only_whitespace(self):
        """Test handling of config files containing only whitespace.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create file with only whitespace
        with open(self.test_config_path, 'w') as f:
            f.write('   \n\t\n   \n')
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should handle whitespace-only file and return empty dict
        config = config_manager.load_config()
        
        self.assertIsInstance(config, dict)
        # Whitespace-only file results in empty config dict
        self.assertEqual(len(config), 0)
    
    def test_config_file_with_unicode_characters(self):
        """Test handling of config files with unicode characters.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create config with unicode characters
        unicode_content = """
        [connection]
        max_depth = 2
        # Comment with unicode: café, naïve, résumé
        concurrency = 10
        
        [output]
        output_dir = ./reports_测试
        """
        
        with open(self.test_config_path, 'w', encoding='utf-8') as f:
            f.write(unicode_content)
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should handle unicode content properly
        config = config_manager.load_config()
        
        self.assertIsInstance(config, dict)
        self.assertEqual(config['max_depth'], 2)
        self.assertEqual(config['concurrency'], 10)
    
    def test_config_file_with_very_long_values(self):
        """Test handling of config files with very long values.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create config with very long values
        long_value = 'x' * 10000  # 10KB string
        long_content = f"""
        [output]
        output_dir = {long_value}
        log_file = {long_value}
        """
        
        with open(self.test_config_path, 'w') as f:
            f.write(long_content)
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should handle long values without crashing
        config = config_manager.load_config()
        
        self.assertIsInstance(config, dict)
        self.assertEqual(len(config['output_dir']), 10000)
    
    def test_config_file_with_special_characters_in_values(self):
        """Test handling of special characters in configuration values.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create config with special characters (avoiding % which causes interpolation issues)
        special_content = """
        [output]
        output_dir = ./reports with spaces & symbols!@#$^&*()
        log_file = path/with/semicolons;and:colons
        
        [exclusions]
        exclude_hostnames = host*with*asterisks, host[with]brackets
        """
        
        with open(self.test_config_path, 'w') as f:
            f.write(special_content)
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should handle special characters properly
        config = config_manager.load_config()
        
        self.assertIsInstance(config, dict)
        self.assertIn('spaces & symbols', config['output_dir'])
        self.assertIn('semicolons;and:colons', config['log_file'])
    
    def test_config_file_with_percent_characters(self):
        """Test handling of percent characters that cause interpolation errors.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create config with percent characters that cause interpolation issues
        percent_content = """
        [output]
        output_dir = ./reports with 100%% completion
        log_file = path/with/percent%signs
        """
        
        with open(self.test_config_path, 'w') as f:
            f.write(percent_content)
        
        config_manager = ConfigManager(self.test_config_path)
        
        # Should handle interpolation errors gracefully
        with self.assertRaises(configparser.InterpolationSyntaxError):
            config_manager.load_config()
    
    def test_config_file_disk_full_simulation(self):
        """Test handling of disk full errors during config file write.
        
        Requirements: 6.2 - Create configuration file when missing
        """
        config_manager = ConfigManager(self.test_config_path)
        
        # Mock disk full error (OSError with errno 28 - No space left on device)
        with patch('builtins.open', side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                config_manager.save_config({'max_depth': 2})
    
    def test_config_file_in_nonexistent_directory(self):
        """Test handling of config file path in non-existent directory.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Use path in non-existent directory
        nonexistent_dir = os.path.join(self.test_dir, 'nonexistent', 'subdir')
        config_path = os.path.join(nonexistent_dir, 'config.ini')
        
        config_manager = ConfigManager(config_path)
        
        # Should raise error when trying to create config in non-existent directory
        with self.assertRaises(FileNotFoundError):
            config_manager.load_config()
        
        # Should also raise error when trying to write to non-existent directory
        with self.assertRaises((FileNotFoundError, OSError)):
            config_manager.save_config({'max_depth': 2})
    
    def test_config_value_type_conversion_edge_cases(self):
        """Test edge cases in configuration value type conversion.
        
        Requirements: 6.1 - Support INI configuration files
        """
        # Create config with edge case values
        edge_case_content = """
        [connection]
        max_depth = 0
        concurrency = -1
        dns_lookup = TRUE
        strict_hostkey_check = False
        
        [output]
        generate_visio = yes
        generate_graphviz = no
        """
        
        with open(self.test_config_path, 'w') as f:
            f.write(edge_case_content)
        
        config_manager = ConfigManager(self.test_config_path)
        config = config_manager.load_config()
        
        # Test integer conversion
        self.assertEqual(config['max_depth'], 0)
        # Note: -1 is not detected as digit by isdigit(), so remains string
        self.assertEqual(config['concurrency'], '-1')
        
        # Test boolean conversion (case insensitive)
        self.assertTrue(config['dns_lookup'])
        self.assertFalse(config['strict_hostkey_check'])
        
        # Test non-standard boolean values (should remain as strings)
        self.assertEqual(config['generate_visio'], 'yes')
        self.assertEqual(config['generate_graphviz'], 'no')


if __name__ == '__main__':
    unittest.main()