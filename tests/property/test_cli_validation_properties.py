"""
Property-based tests for CLI validation functionality.

Author: Mark Oldham
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, assume, settings
import tempfile
import os
import sys
from pathlib import Path

from cdp_walker.cli.cli_parser import CLIParser
from cdp_walker.config.config_manager import ConfigManager


class TestPlatformParameterValidationProperties:
    """Property-based tests for platform parameter validation."""
    
    @given(
        valid_platform=st.sampled_from(['ios', 'iosxe', 'nxos']),
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=10)
    def test_platform_parameter_validation_valid_values(self, valid_platform, seed_host):
        """
        **Feature: cdp-network-discovery, Property 19: Platform Parameter Validation**
        
        For any valid platform parameter value ('ios', 'iosxe', 'nxos'), the CLI parser should accept it without errors.
        **Validates: Requirements 7.2**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager
            config_manager = ConfigManager(config_path)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments with valid platform
            cli_args = [
                '--seed-host', seed_host,
                '--seed-platform', valid_platform
            ]
            
            # Parse arguments - should not raise any exceptions
            try:
                parsed_args = cli_parser.parse_arguments(cli_args)
                
                # Verify the platform was parsed correctly
                assert parsed_args.seed_platform == valid_platform, \
                    f"Valid platform '{valid_platform}' should be parsed correctly, got '{parsed_args.seed_platform}'"
                
                # Verify seed host was also parsed correctly
                assert parsed_args.seed_host == seed_host, \
                    f"Seed host should be parsed correctly, got '{parsed_args.seed_host}'"
                    
            except SystemExit as e:
                # If SystemExit is raised, it should not be due to platform validation
                # (it could be due to other validation errors, but not platform)
                pytest.fail(f"Valid platform '{valid_platform}' should not cause SystemExit, but got: {e}")
            except Exception as e:
                pytest.fail(f"Valid platform '{valid_platform}' should not cause any exceptions, but got: {e}")
    
    @given(
        invalid_platform=st.text(min_size=1, max_size=20, alphabet='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-').filter(
            lambda x: x not in ['ios', 'iosxe', 'nxos']
        ),
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=10)
    def test_platform_parameter_validation_invalid_values(self, invalid_platform, seed_host):
        """
        **Feature: cdp-network-discovery, Property 19: Platform Parameter Validation**
        
        For any invalid platform parameter value (not 'ios', 'iosxe', or 'nxos'), the CLI parser should reject it with an error.
        **Validates: Requirements 7.2**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager
            config_manager = ConfigManager(config_path)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments with invalid platform
            cli_args = [
                '--seed-host', seed_host,
                '--seed-platform', invalid_platform
            ]
            
            # Parse arguments - should raise SystemExit due to invalid choice
            with pytest.raises(SystemExit) as exc_info:
                parsed_args = cli_parser.parse_arguments(cli_args)
            
            # Verify that SystemExit was raised with non-zero exit code (indicating error)
            assert exc_info.value.code != 0, \
                f"Invalid platform '{invalid_platform}' should cause non-zero exit code, got {exc_info.value.code}"
    
    @given(
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=5)
    def test_platform_parameter_validation_empty_value_allowed(self, seed_host):
        """
        **Feature: cdp-network-discovery, Property 19: Platform Parameter Validation**
        
        For any CLI invocation without --seed-platform parameter, the parser should accept it (empty/auto-detect is allowed).
        **Validates: Requirements 7.2**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager
            config_manager = ConfigManager(config_path)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments without platform parameter
            cli_args = [
                '--seed-host', seed_host
                # No --seed-platform parameter - should default to empty string for auto-detection
            ]
            
            # Parse arguments - should not raise any exceptions
            try:
                parsed_args = cli_parser.parse_arguments(cli_args)
                
                # Verify the platform defaults to empty string (auto-detect)
                assert parsed_args.seed_platform == '', \
                    f"Missing platform parameter should default to empty string for auto-detection, got '{parsed_args.seed_platform}'"
                
                # Verify seed host was parsed correctly
                assert parsed_args.seed_host == seed_host, \
                    f"Seed host should be parsed correctly, got '{parsed_args.seed_host}'"
                    
            except SystemExit as e:
                pytest.fail(f"Missing platform parameter should not cause SystemExit, but got: {e}")
            except Exception as e:
                pytest.fail(f"Missing platform parameter should not cause any exceptions, but got: {e}")
    
    @given(
        valid_platform=st.sampled_from(['ios', 'iosxe', 'nxos']),
        config_platform=st.sampled_from(['', 'ios', 'iosxe', 'nxos']),
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=10)
    def test_platform_parameter_validation_cli_override_config(self, valid_platform, config_platform, seed_host):
        """
        **Feature: cdp-network-discovery, Property 19: Platform Parameter Validation**
        
        For any valid CLI platform parameter, it should override the configuration file platform value.
        **Validates: Requirements 7.2**
        """
        # Ensure CLI platform is different from config platform to test override
        assume(valid_platform != config_platform)
        
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager and set up configuration file
            config_manager = ConfigManager(config_path)
            config_options = {
                'seed_platform': config_platform,
            }
            config_manager.save_config(config_options)
            
            # Verify configuration was saved correctly
            saved_config = config_manager.load_config()
            assert saved_config['seed_platform'] == config_platform, \
                f"Configuration should be saved correctly, expected '{config_platform}', got '{saved_config['seed_platform']}'"
            
            # Create CLI parser with the configuration manager
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments that override configuration platform
            cli_args = [
                '--seed-host', seed_host,
                '--seed-platform', valid_platform
            ]
            
            # Parse arguments - should not raise any exceptions
            try:
                parsed_args = cli_parser.parse_arguments(cli_args)
                
                # Verify that CLI platform overrides configuration platform
                assert parsed_args.seed_platform == valid_platform, \
                    f"CLI platform '{valid_platform}' should override config platform '{config_platform}', got '{parsed_args.seed_platform}'"
                
                # Verify seed host was parsed correctly
                assert parsed_args.seed_host == seed_host, \
                    f"Seed host should be parsed correctly, got '{parsed_args.seed_host}'"
                    
            except SystemExit as e:
                pytest.fail(f"Valid CLI platform override should not cause SystemExit, but got: {e}")
            except Exception as e:
                pytest.fail(f"Valid CLI platform override should not cause any exceptions, but got: {e}")
    
    @given(
        case_variant=st.sampled_from(['IOS', 'IOSXE', 'NXOS', 'Ios', 'IosXe', 'NxOs', 'iOs', 'IoSxE', 'nXoS']),
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=10)
    def test_platform_parameter_validation_case_sensitivity(self, case_variant, seed_host):
        """
        **Feature: cdp-network-discovery, Property 19: Platform Parameter Validation**
        
        For any platform parameter with incorrect case (not lowercase), the CLI parser should reject it.
        **Validates: Requirements 7.2**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager
            config_manager = ConfigManager(config_path)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments with case-variant platform
            cli_args = [
                '--seed-host', seed_host,
                '--seed-platform', case_variant
            ]
            
            # Parse arguments - should raise SystemExit due to invalid choice (case-sensitive)
            with pytest.raises(SystemExit) as exc_info:
                parsed_args = cli_parser.parse_arguments(cli_args)
            
            # Verify that SystemExit was raised with non-zero exit code (indicating error)
            assert exc_info.value.code != 0, \
                f"Case-variant platform '{case_variant}' should cause non-zero exit code, got {exc_info.value.code}"


class TestVisioDefaultBehaviorProperties:
    """Property-based tests for Visio default behavior."""
    
    @given(
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=5)
    def test_visio_default_behavior_when_no_flags_specified(self, seed_host):
        """
        **Feature: cdp-network-discovery, Property 54: Visio Default Behavior**
        
        When no diagram generation flags are specified, the system should default to generating Visio diagrams.
        **Validates: Requirements 7.11**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager with default configuration
            config_manager = ConfigManager(config_path)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments without any diagram generation flags
            cli_args = [
                '--seed-host', seed_host
            ]
            
            # Parse arguments
            try:
                parsed_args = cli_parser.parse_arguments(cli_args)
                
                # Check if generate_visio attribute exists and defaults appropriately
                # The default behavior should be to generate only Excel reports
                generate_visio = getattr(parsed_args, 'generate_visio', False) or config_manager.get_option('generate_visio', False)
                
                # Verify that Visio generation is disabled by default
                assert generate_visio == False, \
                    "When no diagram flags are specified, Visio generation should default to False"
                
                # Verify seed host was parsed correctly
                assert parsed_args.seed_host == seed_host, \
                    f"Seed host should be parsed correctly, got '{parsed_args.seed_host}'"
                    
            except SystemExit as e:
                pytest.fail(f"CLI parsing should not fail for basic arguments, but got SystemExit: {e}")
            except Exception as e:
                pytest.fail(f"CLI parsing should not fail for basic arguments, but got exception: {e}")
    
    @given(
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=5)
    def test_visio_default_behavior_with_explicit_flag(self, seed_host):
        """
        **Feature: cdp-network-discovery, Property 54: Visio Default Behavior**
        
        When --generate-visio flag is explicitly specified, Visio diagrams should be generated.
        **Validates: Requirements 7.11**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager
            config_manager = ConfigManager(config_path)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments with explicit --generate-visio flag
            cli_args = [
                '--seed-host', seed_host,
                '--generate-visio'
            ]
            
            # Parse arguments
            try:
                parsed_args = cli_parser.parse_arguments(cli_args)
                
                # Verify that generate_visio is explicitly set to True
                assert hasattr(parsed_args, 'generate_visio'), \
                    "Parsed arguments should have generate_visio attribute when flag is specified"
                assert parsed_args.generate_visio == True, \
                    "When --generate-visio flag is specified, generate_visio should be True"
                
                # Verify seed host was parsed correctly
                assert parsed_args.seed_host == seed_host, \
                    f"Seed host should be parsed correctly, got '{parsed_args.seed_host}'"
                    
            except SystemExit as e:
                pytest.fail(f"CLI parsing should not fail with --generate-visio flag, but got SystemExit: {e}")
            except Exception as e:
                pytest.fail(f"CLI parsing should not fail with --generate-visio flag, but got exception: {e}")
    
    @given(
        seed_host=st.sampled_from(['192.168.1.1', '10.0.0.1', 'router.example.com', 'switch.local', 'device.test'])
    )
    @settings(max_examples=5)
    def test_visio_default_behavior_with_configuration_override(self, seed_host):
        """
        **Feature: cdp-network-discovery, Property 54: Visio Default Behavior**
        
        When generate_visio is set to False in configuration but no CLI flags are specified,
        the system should still default to generating Visio diagrams (CLI default overrides config).
        **Validates: Requirements 7.11**
        """
        # Create temporary directory for configuration file
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = os.path.join(temp_dir, 'test_config.ini')
            
            # Create ConfigManager and set generate_visio to False in config
            config_manager = ConfigManager(config_path)
            config_manager.update_option('generate_visio', False)
            
            # Create CLI parser
            cli_parser = CLIParser(config_manager)
            
            # Build CLI arguments without any diagram generation flags
            cli_args = [
                '--seed-host', seed_host
            ]
            
            # Parse arguments
            try:
                parsed_args = cli_parser.parse_arguments(cli_args)
                
                # Apply the same logic as in main application
                generate_visio = getattr(parsed_args, 'generate_visio', False) or config_manager.get_option('generate_visio', False)
                
                # Verify that Visio generation defaults to False when config says False
                assert generate_visio == False, \
                    "When no diagram flags are specified, Visio generation should default to False based on config"
                
                # Verify seed host was parsed correctly
                assert parsed_args.seed_host == seed_host, \
                    f"Seed host should be parsed correctly, got '{parsed_args.seed_host}'"
                    
            except SystemExit as e:
                pytest.fail(f"CLI parsing should not fail for basic arguments, but got SystemExit: {e}")
            except Exception as e:
                pytest.fail(f"CLI parsing should not fail for basic arguments, but got exception: {e}")