"""Configuration management for CDP Network Discovery Tool.

This module provides the ConfigManager class for handling INI-based configuration
files with support for default values and secure credential handling.

Author: Mark Oldham
"""

import configparser
import os
from pathlib import Path
from typing import Any, Dict, Optional

from ..version import get_version_info


class ConfigManager:
    """Manages INI configuration files for CDP Walker application.
    
    Handles loading, saving, and updating configuration options while ensuring
    credentials are never stored in configuration files for security.
    """
    
    def __init__(self, config_path: str = "cdp_walker.ini"):
        """Initialize ConfigManager with specified configuration file path.
        
        Args:
            config_path: Path to the INI configuration file
        """
        self.config_path = Path(config_path)
        self.config = configparser.ConfigParser()
        self._default_config = self._get_default_config()
        
    def _get_default_config(self) -> Dict[str, Dict[str, Any]]:
        """Get default configuration values.
        
        Returns:
            Dictionary containing default configuration sections and values
        """
        return {
            'connection': {
                'max_depth': '1',
                'concurrency': '10',
                'dns_lookup': 'false',
                'strict_hostkey_check': 'false'
            },
            'output': {
                'out_path': '',
                'output_dir': './reports',
                'log_file': '',
                'generate_diagrams': 'false',
                'generate_visio': 'false'
            },
            'discovery': {
                'seed_platform': ''
            },
            'exclusions': {
                'exclude_hostnames': 'LUMT*, LUMV*',
                'exclude_ip_ranges': '10.70.0.0/16',
                'exclude_platforms': 'linux, windows, unix, freebsd, openbsd, netbsd, solaris, aix, hp-ux, vmware, docker, kubernetes, phone, host phone, camera, printer, access point, wireless, server',
                'exclude_capabilities': 'host phone, phone, camera, printer, server'
            }
        }
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from INI file.
        
        If the configuration file doesn't exist, creates it with default values.
        
        Returns:
            Dictionary containing all configuration options
        """
        if not self.config_path.exists():
            self._create_default_config()
        
        self.config.read(self.config_path)
        
        # Convert to flat dictionary for easier access
        config_dict = {}
        for section_name in self.config.sections():
            section = self.config[section_name]
            for key, value in section.items():
                config_dict[key] = self._convert_value(value)
                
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
        key_to_section = {
            'max_depth': 'connection',
            'concurrency': 'connection', 
            'dns_lookup': 'connection',
            'strict_hostkey_check': 'connection',
            'out_path': 'output',
            'output_dir': 'output',
            'log_file': 'output',
            'generate_diagrams': 'output',
            'generate_visio': 'output',
            'seed_platform': 'discovery',
            'exclude_hostnames': 'exclusions',
            'exclude_ip_ranges': 'exclusions',
            'exclude_platforms': 'exclusions',
            'exclude_capabilities': 'exclusions'
        }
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