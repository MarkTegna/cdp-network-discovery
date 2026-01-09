"""Command-line interface parser for CDP Network Discovery Tool.

This module provides the CLIParser class for handling command-line argument
parsing and validation with integration to the configuration management system.

Author: Mark Oldham
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

from ..config.config_manager import ConfigManager


class CLIParser:
    """Handles command-line argument parsing and validation for CDP Walker.
    
    Integrates with ConfigManager to provide default values from configuration
    files while allowing CLI arguments to override configuration settings.
    """
    
    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """Initialize CLIParser with optional ConfigManager integration.
        
        Args:
            config_manager: ConfigManager instance for default values
        """
        self.config_manager = config_manager or ConfigManager()
        self.parser = self._create_parser()
    
    def _create_parser(self) -> argparse.ArgumentParser:
        """Create and configure the argument parser.
        
        Returns:
            Configured ArgumentParser instance
        """
        # Import version info here to get the latest version
        from ..version import get_version_info
        version_info = get_version_info()
        
        parser = argparse.ArgumentParser(
            prog='cdp_walk',
            description='CDP Network Discovery Tool - Discover network topology using Cisco Discovery Protocol',
            epilog=f'Author: {version_info["author"]}\nVersion: {version_info["version"]}\nFor more information, see the README.md file.',
            formatter_class=argparse.RawDescriptionHelpFormatter
        )
        
        # Add version argument
        parser.add_argument(
            '--version',
            action='version',
            version=f'CDP Network Discovery Tool v{version_info["version"]}\nAuthor: {version_info["author"]}\nCompile Date: {version_info["compile_date"]}'
        )
        
        # Load current configuration for defaults
        config = self.config_manager.load_config()
        
        # Seed host argument (will prompt if not provided)
        parser.add_argument(
            '--seed-host',
            help='IP address or hostname of the seed device to start discovery from'
        )
        
        # Optional arguments with configuration defaults
        parser.add_argument(
            '--seed-platform',
            choices=['ios', 'iosxe', 'nxos'],
            default=config.get('seed_platform', ''),
            help='Platform type of seed device (ios, iosxe, nxos). Auto-detected if not specified'
        )
        
        parser.add_argument(
            '--max-depth',
            type=int,
            default=config.get('max_depth', 1),
            help='Maximum depth for network traversal (default: %(default)s)'
        )
        
        parser.add_argument(
            '--concurrency',
            type=int,
            default=config.get('concurrency', 10),
            help='Number of concurrent SSH connections (default: %(default)s)'
        )
        
        parser.add_argument(
            '--out',
            dest='out_path',
            default=config.get('out_path', ''),
            help='Output file path for Excel export. Auto-generated if not specified'
        )
        
        parser.add_argument(
            '--output-dir',
            dest='output_dir',
            default=config.get('output_dir', './reports'),
            help='Output directory for Excel files (default: %(default)s)'
        )
        
        parser.add_argument(
            '--log-file',
            dest='log_file',
            default=config.get('log_file', ''),
            help='Path for log file output. Console only if not specified'
        )
        
        parser.add_argument(
            '--dns-lookup',
            action='store_true',
            default=config.get('dns_lookup', False),
            help='Enable DNS lookup for device names to IP addresses'
        )
        
        # DNS verification arguments
        parser.add_argument(
            '--enable-dns-verification',
            action='store_true',
            default=config.get('enabled', False),
            help='Enable DNS verification for discovered devices (forward and reverse lookups)'
        )
        
        parser.add_argument(
            '--dns-timeout',
            type=float,
            default=config.get('timeout_seconds', 5.0),
            help='DNS query timeout in seconds (default: %(default)s)'
        )
        
        parser.add_argument(
            '--strict-hostkey-check',
            action='store_true',
            default=config.get('strict_hostkey_check', False),
            help='Enable strict SSH host key checking'
        )
        
        # Diagram generation flags
        parser.add_argument(
            '--generate-visio',
            action='store_true',
            default=config.get('generate_visio', False),
            help='Generate Microsoft Visio network topology diagrams (.vsdx)'
        )
        
        # Authentication arguments (not stored in config for security)
        parser.add_argument(
            '--key',
            help='Path to SSH private key file for authentication'
        )
        
        # Performance monitoring arguments
        parser.add_argument(
            '--enable-profiling',
            action='store_true',
            help='Enable detailed performance profiling and metrics collection'
        )
        
        parser.add_argument(
            '--performance-report',
            action='store_true',
            help='Generate performance report after discovery completion'
        )
        
        parser.add_argument(
            '--profile-export',
            help='Export performance metrics to specified file path'
        )
        
        return parser
    
    def parse_arguments(self, args: Optional[list] = None) -> argparse.Namespace:
        """Parse command-line arguments with validation.
        
        Args:
            args: List of arguments to parse. Uses sys.argv if None
            
        Returns:
            Parsed arguments namespace
            
        Raises:
            SystemExit: If argument parsing fails or validation errors occur
        """
        parsed_args = self.parser.parse_args(args)
        
        # Validate parsed arguments
        self._validate_arguments(parsed_args)
        
        return parsed_args
    
    def _validate_arguments(self, args: argparse.Namespace) -> None:
        """Validate parsed command-line arguments.
        
        Args:
            args: Parsed arguments namespace
            
        Raises:
            SystemExit: If validation fails
        """
        errors = []
        
        # Validate max_depth
        if args.max_depth < 0:
            errors.append("--max-depth must be a non-negative integer")
        
        # Validate concurrency
        if args.concurrency < 1:
            errors.append("--concurrency must be a positive integer")
        elif args.concurrency > 100:
            errors.append("--concurrency should not exceed 100 to avoid overwhelming devices")
        
        # Validate SSH key file if provided
        if args.key:
            key_path = Path(args.key)
            if not key_path.exists():
                errors.append(f"SSH key file not found: {args.key}")
            elif not key_path.is_file():
                errors.append(f"SSH key path is not a file: {args.key}")
        
        # Validate output path if provided
        if args.out_path:
            out_path = Path(args.out_path)
            # Check if parent directory exists
            if not out_path.parent.exists():
                errors.append(f"Output directory does not exist: {out_path.parent}")
            # Check if file has .xlsx extension
            if out_path.suffix.lower() != '.xlsx':
                errors.append("Output file must have .xlsx extension")
        
        # Validate output directory
        if args.output_dir:
            output_dir = Path(args.output_dir)
            # Check if we can create the directory (parent must exist or be creatable)
            try:
                output_dir.mkdir(parents=True, exist_ok=True)
            except (OSError, PermissionError) as e:
                errors.append(f"Cannot create output directory {args.output_dir}: {e}")
        
        # Validate log file path if provided
        if args.log_file:
            log_path = Path(args.log_file)
            # Check if parent directory exists
            if not log_path.parent.exists():
                errors.append(f"Log file directory does not exist: {log_path.parent}")
        
        # Validate seed_platform if provided (should be caught by choices, but double-check)
        if args.seed_platform and args.seed_platform not in ['ios', 'iosxe', 'nxos']:
            errors.append("--seed-platform must be one of: ios, iosxe, nxos")
        
        # Validate DNS timeout if provided
        if hasattr(args, 'dns_timeout') and args.dns_timeout:
            if args.dns_timeout < 1.0 or args.dns_timeout > 30.0:
                errors.append("--dns-timeout must be between 1.0 and 30.0 seconds")
        
        # Report validation errors
        if errors:
            print("Validation errors:", file=sys.stderr)
            for error in errors:
                print(f"  - {error}", file=sys.stderr)
            sys.exit(1)
    
    def validate_required_options(self, args: argparse.Namespace, config: ConfigManager) -> None:
        """Validate that all required options are present and prompt for missing ones.
        
        This method checks for required parameters that might be missing and
        prompts the user to provide them, then updates the configuration file.
        
        Args:
            args: Parsed command-line arguments
            config: ConfigManager instance for updating configuration
        """
        # Check if seed_host is missing and prompt for it
        if not args.seed_host:
            try:
                print("CDP Network Discovery Tool requires a seed device to start discovery.")
                seed_host = input("Enter seed device IP address or hostname: ").strip()
                if not seed_host:
                    print("Error: Seed device cannot be empty")
                    sys.exit(1)
                args.seed_host = seed_host
                print(f"Using seed device: {seed_host}")
            except KeyboardInterrupt:
                print("\nOperation cancelled by user")
                sys.exit(1)
            except Exception as e:
                print(f"Error collecting seed device: {e}")
                sys.exit(1)
        
        # Check if any configuration updates are needed
        config_updates = {}
        
        # Handle diagram generation flags - Visio is disabled by default
        # Only enable Visio if explicitly requested via CLI flag or configuration
        # (No default enabling logic needed - respects CLI and config settings)
        
        # Update configuration with current argument values (excluding sensitive data)
        if args.seed_platform:
            config_updates['seed_platform'] = args.seed_platform
        
        config_updates['max_depth'] = args.max_depth
        config_updates['concurrency'] = args.concurrency
        config_updates['dns_lookup'] = args.dns_lookup
        config_updates['strict_hostkey_check'] = args.strict_hostkey_check
        config_updates['generate_visio'] = args.generate_visio
        
        # Handle DNS verification settings
        if hasattr(args, 'enable_dns_verification'):
            config_updates['enabled'] = args.enable_dns_verification
        if hasattr(args, 'dns_timeout'):
            config_updates['timeout_seconds'] = args.dns_timeout
        
        if args.out_path:
            config_updates['out_path'] = args.out_path
        
        if args.output_dir:
            config_updates['output_dir'] = args.output_dir
        
        if args.log_file:
            config_updates['log_file'] = args.log_file
        
        # Save updated configuration
        if config_updates:
            # Load current config to preserve existing settings
            current_config = config.load_config()
            # Merge updates with current config
            current_config.update(config_updates)
            # Save the merged config
            config.save_config(current_config)
    
    def get_help_text(self) -> str:
        """Get formatted help text for the CLI.
        
        Returns:
            Formatted help text string
        """
        return self.parser.format_help()