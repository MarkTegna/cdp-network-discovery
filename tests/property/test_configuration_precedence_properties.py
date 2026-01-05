"""
Property-based tests for configuration precedence functionality.

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, assume, settings
import tempfile
import os
import configparser
from pathlib import Path
import argparse

from cdp_walker.config.config_manager import ConfigManager
from cdp_walker.cli.cli_parser import CLIParser


class TestConfigurationOverridePrecedenceProperties:
    """Property-based tests for configuration override precedence."""
    
    @given(
        # Configuration file values
        config_max_depth=st.integers(min_value=1, max_value=10),
        config_concurrency=st.integers(min_value=1, max_value=20),
        config_dns_lookup=st.booleans(),
        config_strict_hostkey_check=st.booleans(),
        config_output_dir=st.text(min_size=3, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-./').filter(lambda x: not x.startswith('-') and not x.isdigit()),
        config_seed_platform=st.sampled_from(['', 'ios', 'iosxe', 'nxos']),
        config_generate_visio=st.booleans(),
        # CLI argument values (different from config values)
        cli_max_depth=st.integers(min_value=11, max_value=20),
        cli_concurrency=st.integers(min_value=21, max_value=50),
        cli_dns_lookup=st.booleans(),
        cli_strict_hostkey_check=st.booleans(),
        cli_output_dir=st.text(min_size=3, max_size=50, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-./').filter(lambda x: not x.startswith('-') and not x.isdigit()),
        cli_seed_platform=st.sampled_from(['ios', 'iosxe', 'nxos']),
        cli_generate_visio=st.booleans(),
    )
    @settings(max_examples=3)
    def test_configuration_override_precedence(self, config_max_depth, config_concurrency, config_dns_lookup, 
                                             config_strict_hostkey_check, config_output_dir, config_seed_platform,
                                             config_generate_visio,
                                             cli_max_depth, cli_concurrency, cli_dns_lookup, 
                                             cli_strict_hostkey_check, cli_output_dir, cli_seed_platform,
                                             cli_generate_visio):
        """
        **Feature: cdp-network-discovery, Property 17: Configuration Override Precedence**
        
        For any configuration option, CLI flag values should take precedence over INI file values.
        **Validates: Requirements 6.3**
        """
        # Ensure CLI values are different from config values to test precedence
        assume(cli_max_depth != config_max_depth)
        assume(cli_concurrency != config_concurrency)
        assume(cli_output_dir != config_output_dir)
        assume(cli_seed_platform != config_seed_platform or config_seed_platform == '')
        
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager and set up configuration file with specific values
            config_manager = ConfigManager(config_path)
            
            # Create configuration with known values
            config_options = {
                'max_depth': config_max_depth,
                'concurrency': config_concurrency,
                'dns_lookup': config_dns_lookup,
                'strict_hostkey_check': config_strict_hostkey_check,
                'output_dir': config_output_dir,
                'seed_platform': config_seed_platform,
                'generate_visio': config_generate_visio,
            }
            
            # Save configuration to file
            config_manager.save_config(config_options)
            
            # Verify configuration was saved correctly
            saved_config = config_manager.load_config()
            assert saved_config['max_depth'] == config_max_depth, "Configuration should be saved correctly"
            assert saved_config['concurrency'] == config_concurrency, "Configuration should be saved correctly"
            assert saved_config['output_dir'] == config_output_dir, "Configuration should be saved correctly"
            
            # Create CLI parser with the configuration manager
            cli_parser = CLIParser(config_manager)
            
            # Create CLI arguments that override configuration values
            cli_args = [
                '--seed-host', 'test-device.example.com',
                '--max-depth', str(cli_max_depth),
                '--concurrency', str(cli_concurrency),
                '--output-dir', cli_output_dir,
                '--seed-platform', cli_seed_platform,
            ]
            
            # Add boolean flags based on their values
            # Note: argparse store_true actions can only set values to True when flag is present
            # They cannot override a True config value to False - this is expected behavior
            if cli_dns_lookup:
                cli_args.append('--dns-lookup')
            if cli_strict_hostkey_check:
                cli_args.append('--strict-hostkey-check')
            if cli_generate_visio:
                cli_args.append('--generate-visio')
            
            # Parse arguments
            parsed_args = cli_parser.parse_arguments(cli_args)
            
            # Verify that CLI values take precedence over configuration file values
            assert parsed_args.max_depth == cli_max_depth, \
                f"CLI max_depth ({cli_max_depth}) should override config value ({config_max_depth}), got {parsed_args.max_depth}"
            
            assert parsed_args.concurrency == cli_concurrency, \
                f"CLI concurrency ({cli_concurrency}) should override config value ({config_concurrency}), got {parsed_args.concurrency}"
            
            assert parsed_args.output_dir == cli_output_dir, \
                f"CLI output_dir ({cli_output_dir}) should override config value ({config_output_dir}), got {parsed_args.output_dir}"
            
            assert parsed_args.seed_platform == cli_seed_platform, \
                f"CLI seed_platform ({cli_seed_platform}) should override config value ({config_seed_platform}), got {parsed_args.seed_platform}"
            
            # For boolean flags, CLI presence should override config values
            # But argparse store_true can only set to True, not False
            # So we test the expected behavior: CLI flag present = True, CLI flag absent = config value
            expected_dns_lookup = cli_dns_lookup if cli_dns_lookup else config_dns_lookup
            assert parsed_args.dns_lookup == expected_dns_lookup, \
                f"DNS lookup should be {expected_dns_lookup} (CLI: {cli_dns_lookup}, Config: {config_dns_lookup}), got {parsed_args.dns_lookup}"
            
            expected_strict_hostkey_check = cli_strict_hostkey_check if cli_strict_hostkey_check else config_strict_hostkey_check
            assert parsed_args.strict_hostkey_check == expected_strict_hostkey_check, \
                f"Strict hostkey check should be {expected_strict_hostkey_check} (CLI: {cli_strict_hostkey_check}, Config: {config_strict_hostkey_check}), got {parsed_args.strict_hostkey_check}"
            
            expected_generate_visio = cli_generate_visio if cli_generate_visio else config_generate_visio
            assert parsed_args.generate_visio == expected_generate_visio, \
                f"Generate visio should be {expected_generate_visio} (CLI: {cli_generate_visio}, Config: {config_generate_visio}), got {parsed_args.generate_visio}"
    
    @given(
        # Configuration file values - use proper types for each key
        config_max_depth=st.integers(min_value=1, max_value=5),
        config_concurrency=st.integers(min_value=5, max_value=15),
        config_dns_lookup=st.booleans(),
        config_strict_hostkey_check=st.booleans(),
        config_output_dir=st.text(min_size=3, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-./').filter(lambda x: not x.startswith('-') and not x.isdigit()),
        config_seed_platform=st.sampled_from(['', 'ios', 'iosxe', 'nxos']),
        # CLI override flags - which options to override
        override_max_depth=st.booleans(),
        override_concurrency=st.booleans(),
        override_dns_lookup=st.booleans(),
        override_strict_hostkey_check=st.booleans(),
        override_output_dir=st.booleans(),
        override_seed_platform=st.booleans(),
        # CLI override values (different from config values)
        cli_max_depth=st.integers(min_value=6, max_value=15),
        cli_concurrency=st.integers(min_value=16, max_value=30),
        cli_dns_lookup=st.booleans(),
        cli_strict_hostkey_check=st.booleans(),
        cli_output_dir=st.text(min_size=3, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-./').filter(lambda x: not x.startswith('-') and not x.isdigit()),
        cli_seed_platform=st.sampled_from(['ios', 'iosxe', 'nxos']),
    )
    @settings(max_examples=3)
    def test_configuration_override_precedence_partial_override(self, config_max_depth, config_concurrency, 
                                                              config_dns_lookup, config_strict_hostkey_check, 
                                                              config_output_dir, config_seed_platform,
                                                              override_max_depth, override_concurrency, 
                                                              override_dns_lookup, override_strict_hostkey_check,
                                                              override_output_dir, override_seed_platform,
                                                              cli_max_depth, cli_concurrency, cli_dns_lookup, 
                                                              cli_strict_hostkey_check, cli_output_dir, cli_seed_platform):
        """
        **Feature: cdp-network-discovery, Property 17: Configuration Override Precedence**
        
        For any subset of configuration options overridden by CLI flags, those specific 
        options should use CLI values while non-overridden options should use config values.
        **Validates: Requirements 6.3**
        """
        # Ensure at least one override is enabled
        assume(any([override_max_depth, override_concurrency, override_dns_lookup, 
                   override_strict_hostkey_check, override_output_dir, override_seed_platform]))
        
        # Ensure CLI values are different from config values for overridden options
        if override_max_depth:
            assume(cli_max_depth != config_max_depth)
        if override_concurrency:
            assume(cli_concurrency != config_concurrency)
        if override_output_dir:
            assume(cli_output_dir != config_output_dir)
        if override_seed_platform:
            assume(cli_seed_platform != config_seed_platform or config_seed_platform == '')
        
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager and set up configuration file
            config_manager = ConfigManager(config_path)
            config_options = {
                'max_depth': config_max_depth,
                'concurrency': config_concurrency,
                'dns_lookup': config_dns_lookup,
                'strict_hostkey_check': config_strict_hostkey_check,
                'output_dir': config_output_dir,
                'seed_platform': config_seed_platform,
            }
            config_manager.save_config(config_options)
            
            # Verify configuration was saved
            saved_config = config_manager.load_config()
            assert saved_config['max_depth'] == config_max_depth, f"Configuration value for max_depth should be saved correctly"
            assert saved_config['concurrency'] == config_concurrency, f"Configuration value for concurrency should be saved correctly"
            assert saved_config['output_dir'] == config_output_dir, f"Configuration value for output_dir should be saved correctly"
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments for overrides
            cli_args = ['--seed-host', 'test-device.example.com']
            
            if override_max_depth:
                cli_args.extend(['--max-depth', str(cli_max_depth)])
            if override_concurrency:
                cli_args.extend(['--concurrency', str(cli_concurrency)])
            if override_output_dir:
                cli_args.extend(['--output-dir', cli_output_dir])
            if override_seed_platform:
                cli_args.extend(['--seed-platform', cli_seed_platform])
            if override_dns_lookup and cli_dns_lookup:
                cli_args.append('--dns-lookup')
            if override_strict_hostkey_check and cli_strict_hostkey_check:
                cli_args.append('--strict-hostkey-check')
            
            # Parse arguments
            parsed_args = cli_parser.parse_arguments(cli_args)
            
            # Verify precedence: CLI overrides should take precedence
            if override_max_depth:
                assert parsed_args.max_depth == cli_max_depth, \
                    f"CLI override for max_depth should take precedence: expected {cli_max_depth}, got {parsed_args.max_depth}"
            else:
                assert parsed_args.max_depth == config_max_depth, \
                    f"Non-overridden max_depth should use config value: expected {config_max_depth}, got {parsed_args.max_depth}"
            
            if override_concurrency:
                assert parsed_args.concurrency == cli_concurrency, \
                    f"CLI override for concurrency should take precedence: expected {cli_concurrency}, got {parsed_args.concurrency}"
            else:
                assert parsed_args.concurrency == config_concurrency, \
                    f"Non-overridden concurrency should use config value: expected {config_concurrency}, got {parsed_args.concurrency}"
            
            if override_output_dir:
                assert parsed_args.output_dir == cli_output_dir, \
                    f"CLI override for output_dir should take precedence: expected {cli_output_dir}, got {parsed_args.output_dir}"
            else:
                assert parsed_args.output_dir == config_output_dir, \
                    f"Non-overridden output_dir should use config value: expected {config_output_dir}, got {parsed_args.output_dir}"
            
            if override_seed_platform:
                assert parsed_args.seed_platform == cli_seed_platform, \
                    f"CLI override for seed_platform should take precedence: expected {cli_seed_platform}, got {parsed_args.seed_platform}"
            else:
                assert parsed_args.seed_platform == config_seed_platform, \
                    f"Non-overridden seed_platform should use config value: expected {config_seed_platform}, got {parsed_args.seed_platform}"
            
            # For boolean flags, CLI can only set to True when flag is present
            if override_dns_lookup:
                expected_dns_lookup = cli_dns_lookup if cli_dns_lookup else config_dns_lookup
                assert parsed_args.dns_lookup == expected_dns_lookup, \
                    f"DNS lookup should be {expected_dns_lookup} (CLI: {cli_dns_lookup}, Config: {config_dns_lookup}), got {parsed_args.dns_lookup}"
            else:
                assert parsed_args.dns_lookup == config_dns_lookup, \
                    f"Non-overridden dns_lookup should use config value: expected {config_dns_lookup}, got {parsed_args.dns_lookup}"
            
            if override_strict_hostkey_check:
                expected_strict_hostkey_check = cli_strict_hostkey_check if cli_strict_hostkey_check else config_strict_hostkey_check
                assert parsed_args.strict_hostkey_check == expected_strict_hostkey_check, \
                    f"Strict hostkey check should be {expected_strict_hostkey_check} (CLI: {cli_strict_hostkey_check}, Config: {config_strict_hostkey_check}), got {parsed_args.strict_hostkey_check}"
            else:
                assert parsed_args.strict_hostkey_check == config_strict_hostkey_check, \
                    f"Non-overridden strict_hostkey_check should use config value: expected {config_strict_hostkey_check}, got {parsed_args.strict_hostkey_check}"
    
    @given(
        # Test with no configuration file (should use built-in defaults)
        cli_max_depth=st.integers(min_value=2, max_value=10),
        cli_concurrency=st.integers(min_value=5, max_value=20),
        cli_output_dir=st.text(min_size=3, max_size=30, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-./').filter(lambda x: not x.startswith('-') and not x.isdigit()),
        cli_seed_platform=st.sampled_from(['ios', 'iosxe', 'nxos']),
    )
    @settings(max_examples=3)
    def test_configuration_override_precedence_no_config_file(self, cli_max_depth, cli_concurrency, 
                                                            cli_output_dir, cli_seed_platform):
        """
        **Feature: cdp-network-discovery, Property 17: Configuration Override Precedence**
        
        For any CLI flag values when no configuration file exists, CLI values should 
        take precedence over built-in default values.
        **Validates: Requirements 6.3**
        """
        # Ensure CLI values are different from built-in defaults
        assume(cli_max_depth != 1)  # Built-in default is 1
        assume(cli_concurrency != 10)  # Built-in default is 10
        assume(cli_output_dir != './reports')  # Built-in default is './reports'
        assume(cli_seed_platform != '')  # Built-in default is empty string
        
        # Create temporary directory but don't create config file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'nonexistent_config.ini')
            
            # Ensure config file doesn't exist
            assert not os.path.exists(config_path), "Config file should not exist for this test"
            
            # Create ConfigManager pointing to non-existent file
            config_manager = ConfigManager(config_path)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments
            cli_args = [
                '--seed-host', 'test-device.example.com',
                '--max-depth', str(cli_max_depth),
                '--concurrency', str(cli_concurrency),
                '--output-dir', cli_output_dir,
                '--seed-platform', cli_seed_platform,
            ]
            
            # Parse arguments
            parsed_args = cli_parser.parse_arguments(cli_args)
            
            # Verify that CLI values override built-in defaults
            assert parsed_args.max_depth == cli_max_depth, \
                f"CLI max_depth ({cli_max_depth}) should override built-in default (1), got {parsed_args.max_depth}"
            
            assert parsed_args.concurrency == cli_concurrency, \
                f"CLI concurrency ({cli_concurrency}) should override built-in default (10), got {parsed_args.concurrency}"
            
            assert parsed_args.output_dir == cli_output_dir, \
                f"CLI output_dir ({cli_output_dir}) should override built-in default ('./reports'), got {parsed_args.output_dir}"
            
            assert parsed_args.seed_platform == cli_seed_platform, \
                f"CLI seed_platform ({cli_seed_platform}) should override built-in default (''), got {parsed_args.seed_platform}"
    
    @given(
        # Test precedence chain: CLI > Config > Built-in defaults
        config_max_depth=st.integers(min_value=2, max_value=5),
        cli_max_depth=st.integers(min_value=6, max_value=10),
        config_concurrency=st.integers(min_value=15, max_value=25),
        # No CLI concurrency override - should use config value
        config_output_dir=st.text(min_size=3, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_-./').filter(lambda x: not x.startswith('-') and not x.isdigit()),
        # No CLI output_dir override - should use config value
    )
    @settings(max_examples=3)
    def test_configuration_override_precedence_chain(self, config_max_depth, cli_max_depth, 
                                                   config_concurrency, config_output_dir):
        """
        **Feature: cdp-network-discovery, Property 17: Configuration Override Precedence**
        
        For any combination of CLI flags, configuration file values, and built-in defaults,
        the precedence should be: CLI flags > Configuration file > Built-in defaults.
        **Validates: Requirements 6.3**
        """
        # Ensure values are different to test precedence clearly
        assume(cli_max_depth != config_max_depth)
        assume(config_max_depth != 1)  # Built-in default
        assume(config_concurrency != 10)  # Built-in default
        assume(config_output_dir != './reports')  # Built-in default
        
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager and set up configuration file
            config_manager = ConfigManager(config_path)
            config_options = {
                'max_depth': config_max_depth,
                'concurrency': config_concurrency,
                'output_dir': config_output_dir,
                # Leave seed_platform empty to test built-in default
            }
            config_manager.save_config(config_options)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments - only override max_depth, leave others to test config/default precedence
            cli_args = [
                '--seed-host', 'test-device.example.com',
                '--max-depth', str(cli_max_depth),
                # No --concurrency flag - should use config value
                # No --output-dir flag - should use config value
                # No --seed-platform flag - should use built-in default (empty string)
            ]
            
            # Parse arguments
            parsed_args = cli_parser.parse_arguments(cli_args)
            
            # Verify precedence chain:
            # 1. CLI flag should override config value for max_depth
            assert parsed_args.max_depth == cli_max_depth, \
                f"CLI max_depth ({cli_max_depth}) should override config value ({config_max_depth}), got {parsed_args.max_depth}"
            
            # 2. Config value should override built-in default for concurrency
            assert parsed_args.concurrency == config_concurrency, \
                f"Config concurrency ({config_concurrency}) should override built-in default (10), got {parsed_args.concurrency}"
            
            # 3. Config value should override built-in default for output_dir
            assert parsed_args.output_dir == config_output_dir, \
                f"Config output_dir ({config_output_dir}) should override built-in default ('./reports'), got {parsed_args.output_dir}"
            
            # 4. Built-in default should be used when no config or CLI value is provided
            assert parsed_args.seed_platform == '', \
                f"Built-in default seed_platform ('') should be used when no config/CLI value provided, got '{parsed_args.seed_platform}'"
    
    def test_configuration_override_precedence_boolean_flags(self):
        """
        **Feature: cdp-network-discovery, Property 17: Configuration Override Precedence**
        
        For boolean configuration options, CLI flags should override configuration file values.
        **Validates: Requirements 6.3**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Test case 1: Config has dns_lookup=False, CLI provides --dns-lookup (True)
            config_manager = ConfigManager(config_path)
            config_options = {
                'dns_lookup': False,
                'strict_hostkey_check': False,
                'generate_visio': False,
            }
            config_manager.save_config(config_options)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # CLI args with boolean flags
            cli_args = [
                '--seed-host', 'test-device.example.com',
                '--dns-lookup',  # Should override config False with True
                '--generate-visio',  # Should override config False with True
                # No --strict-hostkey-check flag - should use config False
                # No --generate-graphviz flag - should use config False
            ]
            
            # Parse arguments
            parsed_args = cli_parser.parse_arguments(cli_args)
            
            # Verify CLI boolean flags override config values
            assert parsed_args.dns_lookup == True, \
                f"CLI --dns-lookup flag should override config False value, got {parsed_args.dns_lookup}"
            
            assert parsed_args.generate_visio == True, \
                f"CLI --generate-visio flag should override config False value, got {parsed_args.generate_visio}"
            
            # Verify non-overridden boolean options use config values
            assert parsed_args.strict_hostkey_check == False, \
                f"Non-overridden strict_hostkey_check should use config False value, got {parsed_args.strict_hostkey_check}"
            
            assert parsed_args.generate_graphviz == False, \
                f"Non-overridden generate_graphviz should use config False value, got {parsed_args.generate_graphviz}"
            
            # Test case 2: Config has values=True, CLI doesn't provide flags (should use config True)
            config_options_true = {
                'dns_lookup': True,
                'strict_hostkey_check': True,
                'generate_visio': True,
            }
            config_manager.save_config(config_options_true)
            
            # Create new CLI parser with updated config
            cli_parser_2 = CLIParser(config_manager)
            
            # CLI args without boolean flags
            cli_args_2 = [
                '--seed-host', 'test-device.example.com',
                # No boolean flags - should use config True values
            ]
            
            # Parse arguments
            parsed_args_2 = cli_parser_2.parse_arguments(cli_args_2)
            
            # Verify config True values are used when no CLI flags provided
            assert parsed_args_2.dns_lookup == True, \
                f"Config dns_lookup True should be used when no CLI flag provided, got {parsed_args_2.dns_lookup}"
            
            assert parsed_args_2.strict_hostkey_check == True, \
                f"Config strict_hostkey_check True should be used when no CLI flag provided, got {parsed_args_2.strict_hostkey_check}"
            
            assert parsed_args_2.generate_visio == True, \
                f"Config generate_visio True should be used when no CLI flag provided, got {parsed_args_2.generate_visio}"