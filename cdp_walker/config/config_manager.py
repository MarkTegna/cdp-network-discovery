"""Configuration management for CDP Network Discovery Tool.

This module provides the ConfigManager class for handling INI-based configuration
files with support for default values, validation, migration, and secure credential handling.

Author: Mark Oldham
"""

import configparser
import os
from pathlib import Path
from typing import Any, Dict, Optional, List, Union
import logging
import shutil
from datetime import datetime

from ..version import get_version_info


class ConfigValidationError(Exception):
    """Exception raised when configuration validation fails."""
    pass


class ConfigMigrationError(Exception):
    """Exception raised when configuration migration fails."""
    pass


class ConfigManager:
    """Manages INI configuration files for CDP Walker application.
    
    Handles loading, saving, validation, migration, and updating configuration options 
    while ensuring credentials are never stored in configuration files for security.
    """
    
    # Configuration schema for validation
    CONFIG_SCHEMA = {
        'connection': {
            'max_depth': {'type': int, 'min': 0, 'max': 10, 'default': 1},
            'concurrency': {'type': int, 'min': 1, 'max': 50, 'default': 10},
            'dns_lookup': {'type': bool, 'default': False},
            'strict_hostkey_check': {'type': bool, 'default': False},
            'connection_timeout': {'type': int, 'min': 5, 'max': 300, 'default': 30},
            'command_timeout': {'type': int, 'min': 5, 'max': 300, 'default': 60}
        },
        'dns_verification': {
            'enabled': {'type': bool, 'default': False},
            'timeout_seconds': {'type': float, 'min': 1.0, 'max': 30.0, 'default': 5.0},
            'retry_count': {'type': int, 'min': 0, 'max': 5, 'default': 2},
            'cache_enabled': {'type': bool, 'default': True},
            'cache_ttl_seconds': {'type': int, 'min': 60, 'max': 3600, 'default': 300},
            'concurrent_lookups': {'type': int, 'min': 1, 'max': 20, 'default': 5},
            'performance_logging': {'type': bool, 'default': False}
        },
        'output': {
            'out_path': {'type': str, 'default': ''},
            'output_dir': {'type': str, 'default': './reports'},
            'log_file': {'type': str, 'default': ''},
            'generate_diagrams': {'type': bool, 'default': False},
            'generate_visio': {'type': bool, 'default': False},
            'structured_logging': {'type': bool, 'default': False}
        },
        'discovery': {
            'seed_platform': {'type': str, 'default': ''},
            'collect_inventory': {'type': bool, 'default': True},
            'collect_vtp_version': {'type': bool, 'default': True}
        },
        'exclusions': {
            'exclude_hostnames': {'type': str, 'default': 'LUMT*, LUMV*'},
            'exclude_ip_ranges': {'type': str, 'default': '10.70.0.0/16'},
            'exclude_platforms': {'type': str, 'default': 'linux, windows, unix, freebsd, openbsd, netbsd, solaris, aix, hp-ux, vmware, docker, kubernetes, phone, host phone, camera, printer, access point, wireless, server'},
            'exclude_capabilities': {'type': str, 'default': 'host phone, phone, camera, printer, server'}
        },
        'logging': {
            'console_level': {'type': str, 'choices': ['DEBUG', 'INFO', 'WARNING', 'ERROR'], 'default': 'INFO'},
            'file_level': {'type': str, 'choices': ['DEBUG', 'INFO', 'WARNING', 'ERROR'], 'default': 'DEBUG'},
            'max_log_size_mb': {'type': int, 'min': 1, 'max': 1000, 'default': 100}
        }
    }
    
    def __init__(self, config_path: str = "cdp_walker.ini"):
        """Initialize ConfigManager with specified configuration file path.
        
        Args:
            config_path: Path to the INI configuration file
        """
        self.config_path = Path(config_path)
        self.config = configparser.ConfigParser()
        self.logger = logging.getLogger(__name__)
        self._default_config = self._get_default_config()
        
    def _get_default_config(self) -> Dict[str, Dict[str, Any]]:
        """Get default configuration values from schema.
        
        Returns:
            Dictionary containing default configuration sections and values
        """
        defaults = {}
        for section_name, section_schema in self.CONFIG_SCHEMA.items():
            defaults[section_name] = {}
            for key, key_schema in section_schema.items():
                defaults[section_name][key] = str(key_schema['default'])
        return defaults
    
    def validate_config(self, config_dict: Dict[str, Any]) -> List[str]:
        """Validate configuration against schema.
        
        Args:
            config_dict: Configuration dictionary to validate
            
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        for section_name, section_schema in self.CONFIG_SCHEMA.items():
            for key, key_schema in section_schema.items():
                if key in config_dict:
                    value = config_dict[key]
                    
                    # Type validation
                    expected_type = key_schema['type']
                    if expected_type == bool:
                        if not isinstance(value, bool):
                            try:
                                # Try to convert string to bool
                                if isinstance(value, str):
                                    value = value.lower() in ('true', '1', 'yes', 'on')
                                else:
                                    raise ValueError()
                            except ValueError:
                                errors.append(f"{key}: Expected boolean, got {type(value).__name__}")
                                continue
                    elif expected_type == int:
                        if not isinstance(value, int):
                            try:
                                value = int(value)
                            except (ValueError, TypeError):
                                errors.append(f"{key}: Expected integer, got {type(value).__name__}")
                                continue
                    elif expected_type == str:
                        if not isinstance(value, str):
                            value = str(value)
                    
                    # Range validation for integers
                    if expected_type == int:
                        if 'min' in key_schema and value < key_schema['min']:
                            errors.append(f"{key}: Value {value} is below minimum {key_schema['min']}")
                        if 'max' in key_schema and value > key_schema['max']:
                            errors.append(f"{key}: Value {value} is above maximum {key_schema['max']}")
                    
                    # Choice validation for strings
                    if 'choices' in key_schema:
                        if value not in key_schema['choices']:
                            errors.append(f"{key}: Value '{value}' not in allowed choices {key_schema['choices']}")
        
        return errors
    
    def migrate_config(self, backup: bool = True) -> bool:
        """Migrate configuration file to current version.
        
        Args:
            backup: Whether to create a backup of the original file
            
        Returns:
            True if migration was performed, False if not needed
            
        Raises:
            ConfigMigrationError: If migration fails
        """
        if not self.config_path.exists():
            return False
        
        try:
            # Create backup if requested
            if backup:
                backup_path = self.config_path.with_suffix(f'.ini.backup.{datetime.now().strftime("%Y%m%d_%H%M%S")}')
                shutil.copy2(self.config_path, backup_path)
                self.logger.info(f"Configuration backup created: {backup_path}")
            
            # Load current config
            current_config = self.load_config()
            
            # Check if migration is needed by comparing with defaults
            migration_needed = False
            for section_name, section_defaults in self._default_config.items():
                for key, default_value in section_defaults.items():
                    if key not in current_config:
                        migration_needed = True
                        current_config[key] = self._convert_value(default_value)
                        self.logger.info(f"Added missing configuration option: {key} = {default_value}")
            
            # Save migrated config if changes were made
            if migration_needed:
                self.save_config(current_config)
                self.logger.info("Configuration migration completed")
                return True
            
            return False
            
        except Exception as e:
            raise ConfigMigrationError(f"Failed to migrate configuration: {e}")
    
    def create_sample_config(self, sample_path: str = "cdp_walker_sample.ini") -> None:
        """Create a sample configuration file with all options and comments.
        
        Args:
            sample_path: Path for the sample configuration file
        """
        sample_path = Path(sample_path)
        
        # Create comprehensive sample configuration with comments
        sample_content = f"""# CDP Network Discovery Tool - Sample Configuration
# Author: Mark Oldham
# Version: {get_version_info()['version']}
# 
# Copy this file to cdp_walker.ini and customize as needed.
# All options are shown with their default values.

[connection]
# Maximum discovery depth (0 = seed only, 1 = seed + neighbors, etc.)
max_depth = 1

# Number of concurrent SSH connections (1-50)
concurrency = 10

# Enable DNS lookup for device names (true/false)
dns_lookup = false

# Strict SSH host key checking (true/false)
strict_hostkey_check = false

# SSH connection timeout in seconds (5-300)
connection_timeout = 30

# SSH command timeout in seconds (5-300)
command_timeout = 60

[dns_verification]
# Enable DNS verification for discovered devices (true/false)
enabled = false

# DNS query timeout in seconds (1.0-30.0)
timeout_seconds = 5.0

# Number of retry attempts for failed DNS queries (0-5)
retry_count = 2

# Enable DNS result caching (true/false)
cache_enabled = true

# DNS cache time-to-live in seconds (60-3600)
cache_ttl_seconds = 300

# Maximum concurrent DNS lookups (1-20)
concurrent_lookups = 5

# Enable DNS performance logging (true/false)
performance_logging = false

[output]
# Specific output file path (leave empty for auto-generated)
out_path = 

# Output directory for reports and logs
output_dir = ./reports

# Specific log file path (leave empty for auto-generated)
log_file = 

# Generate network diagrams (true/false)
generate_diagrams = false

# Generate Visio diagrams (true/false)
generate_visio = false

# Enable structured JSON logging for files (true/false)
structured_logging = false

[discovery]
# Seed device platform filter (leave empty for auto-detect)
seed_platform = 

# Collect detailed device inventory (true/false)
collect_inventory = true

# Collect VTP version information (true/false)
collect_vtp_version = true

[exclusions]
# Hostname patterns to exclude (comma-separated, supports wildcards)
exclude_hostnames = LUMT*, LUMV*

# IP ranges to exclude (comma-separated CIDR notation)
exclude_ip_ranges = 10.70.0.0/16

# Platform patterns to exclude from SSH discovery
exclude_platforms = linux, windows, unix, freebsd, openbsd, netbsd, solaris, aix, hp-ux, vmware, docker, kubernetes, phone, host phone, camera, printer, access point, wireless, server

# Capability patterns to exclude from SSH discovery
exclude_capabilities = host phone, phone, camera, printer, server

[logging]
# Console logging level (DEBUG, INFO, WARNING, ERROR)
console_level = INFO

# File logging level (DEBUG, INFO, WARNING, ERROR)
file_level = DEBUG

# Maximum log file size in MB (1-1000)
max_log_size_mb = 100

# Note: Credentials are never stored in configuration files for security.
# Use command-line arguments or interactive prompts for authentication.
"""
        
        try:
            with open(sample_path, 'w', encoding='utf-8') as f:
                f.write(sample_content)
            self.logger.info(f"Sample configuration created: {sample_path}")
        except Exception as e:
            self.logger.error(f"Failed to create sample configuration: {e}")
            raise
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from INI file with validation.
        
        If the configuration file doesn't exist, creates it with default values.
        Validates configuration and logs any issues found.
        
        Returns:
            Dictionary containing all configuration options
            
        Raises:
            ConfigValidationError: If configuration validation fails critically
        """
        if not self.config_path.exists():
            self.logger.info(f"Configuration file not found, creating default: {self.config_path}")
            self._create_default_config()
        
        try:
            self.config.read(self.config_path, encoding='utf-8')
        except Exception as e:
            self.logger.error(f"Failed to read configuration file: {e}")
            raise ConfigValidationError(f"Cannot read configuration file: {e}")
        
        # Convert to flat dictionary for easier access
        config_dict = {}
        for section_name in self.config.sections():
            section = self.config[section_name]
            for key, value in section.items():
                config_dict[key] = self._convert_value(value)
        
        # Validate configuration
        validation_errors = self.validate_config(config_dict)
        if validation_errors:
            error_msg = "Configuration validation errors:\n" + "\n".join(f"  - {error}" for error in validation_errors)
            self.logger.warning(error_msg)
            
            # For now, log warnings but don't fail - could be made stricter in future
            # raise ConfigValidationError(error_msg)
        
        return config_dict
    
    def save_config(self, options: Dict[str, Any]) -> None:
        """Save configuration options to INI file.
        
        Excludes credentials and other sensitive information from being saved.
        
        Args:
            options: Dictionary of configuration options to save
        """
        # Clear existing configuration
        self.config.clear()
        
        # Add sections from default config
        for section_name, section_values in self._default_config.items():
            self.config.add_section(section_name)
            
        # Update with provided options, excluding sensitive data unless test mode
        excluded_keys = {'username', 'password', 'key', 'seed_host'}
        
        # If save_test_credentials is enabled, allow saving username/password
        if options.get('save_test_credentials', False):
            excluded_keys.discard('username')
            excluded_keys.discard('password')
            # Map to test credential keys
            if 'username' in options:
                options['test_username'] = options['username']
            if 'password' in options:
                options['test_password'] = options['password']
        
        for key, value in options.items():
            if key not in excluded_keys and value is not None:
                section = self._get_section_for_key(key)
                if section:
                    self.config.set(section, key, str(value))
        
        # Write to file
        with open(self.config_path, 'w') as config_file:
            self.config.write(config_file)
    
    def get_option(self, key: str, default: Any = None) -> Any:
        """Get configuration option value.
        
        Args:
            key: Configuration option key
            default: Default value if key not found
            
        Returns:
            Configuration value or default if not found
        """
        config_dict = self.load_config()
        return config_dict.get(key, default)
    
    def update_option(self, key: str, value: Any) -> None:
        """Update a single configuration option.
        
        Args:
            key: Configuration option key
            value: New value for the option
        """
        # Load current config
        current_config = self.load_config()
        
        # Update the specific option
        current_config[key] = value
        
        # Save updated config
        self.save_config(current_config)
    
    def _create_default_config(self) -> None:
        """Create configuration file with default values."""
        # Clear and recreate config with defaults
        self.config.clear()
        
        for section_name, section_values in self._default_config.items():
            self.config.add_section(section_name)
            for key, value in section_values.items():
                self.config.set(section_name, key, str(value))
        
        # Write default configuration to file
        with open(self.config_path, 'w') as config_file:
            self.config.write(config_file)
    
    def _get_section_for_key(self, key: str) -> Optional[str]:
        """Get the appropriate section name for a configuration key.
        
        Args:
            key: Configuration key
            
        Returns:
            Section name or None if key doesn't belong to any section
        """
        # Build reverse mapping from schema
        key_to_section = {}
        for section_name, section_schema in self.CONFIG_SCHEMA.items():
            for schema_key in section_schema.keys():
                key_to_section[schema_key] = section_name
        
        return key_to_section.get(key)
    
    def _convert_value(self, value: str) -> Any:
        """Convert string configuration value to appropriate type.
        
        Args:
            value: String value from configuration file
            
        Returns:
            Converted value (bool, int, or str)
        """
        # Convert boolean strings
        if value.lower() in ('true', 'false'):
            return value.lower() == 'true'
        
        # Convert integer strings
        if value.isdigit():
            return int(value)
        
        # Return as string for everything else
        return value