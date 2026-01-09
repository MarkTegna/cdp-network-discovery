#!/usr/bin/env python3
"""
CDP Network Discovery Tool - Main Entry Point

A Windows-native Python application that performs automated network topology 
discovery using Cisco Discovery Protocol (CDP) with comprehensive performance monitoring.

Author: Mark Oldham
"""

import sys
import os
import socket
from datetime import datetime
from pathlib import Path

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cdp_walker.version import get_version_info
from cdp_walker.logging_config import setup_logging, get_logger, generate_log_filename
from cdp_walker.cli.cli_parser import CLIParser
from cdp_walker.config.config_manager import ConfigManager
from cdp_walker.auth.auth_manager import AuthManager
from cdp_walker.network.network_walker import NetworkWalker
from cdp_walker.export.excel_exporter import ExcelExporter
from cdp_walker.utils.performance_profiler import get_profiler, create_performance_report, PerformanceContext


def main():
    """Main entry point for the CDP Network Discovery Tool."""
    
    logger = None
    
    try:
        # Initialize configuration manager
        config_manager = ConfigManager()
        
        # Initialize CLI parser with config integration
        cli_parser = CLIParser(config_manager)
        
        # Parse command-line arguments
        args = cli_parser.parse_arguments()
        
        # Determine output directory for log file (same as Excel files)
        output_dir = args.output_dir if hasattr(args, 'output_dir') and args.output_dir else "./reports"
        
        # Generate automatic log file name using same convention as Excel files
        # Use seed host if available, otherwise use a default name
        seed_for_log = args.seed_host if hasattr(args, 'seed_host') and args.seed_host else "discovery"
        auto_log_file = generate_log_filename(seed_for_log, output_dir)
        
        # Use provided log file or auto-generated one
        log_file = args.log_file if hasattr(args, 'log_file') and args.log_file else auto_log_file
        
        # Set up logging with automatic log file creation
        log_level = "INFO"
        setup_logging(console_level=log_level, log_file=log_file)
        logger = get_logger(__name__)
        
        # Display startup information
        version_info = get_version_info()
        logger.info("=" * 60)
        logger.info(f"CDP Network Discovery Tool v{version_info['version']}")
        logger.info(f"Author: {version_info['author']}")
        logger.info(f"Compile Date: {version_info['compile_date']}")
        logger.info(f"Build: {version_info['build_number']} ({version_info['build_date']})")
        logger.info("=" * 60)
        
        # Log the log file location for user reference
        if log_file == auto_log_file:
            logger.info(f"Log file automatically created: {log_file}")
        else:
            logger.info(f"Using specified log file: {log_file}")
        
        # Validate and update configuration with current arguments
        cli_parser.validate_required_options(args, config_manager)
        

        
        # Initialize authentication manager and collect credentials
        auth_manager = AuthManager(config_manager)
        logger.info("Collecting authentication credentials...")
        
        try:
            username, password = auth_manager.collect_credentials()
            logger.info(f"Credentials collected for user: {username}")
        except Exception as e:
            logger.error(f"Failed to collect credentials: {e}")
            return 1
        
        # Set up SSH parameters
        ssh_params = auth_manager.setup_ssh_params(args)
        logger.info("SSH parameters configured successfully")
        
        # Preserve original seed device for filename generation
        original_seed_device = args.seed_host
        
        # Resolve seed host if DNS lookup is enabled (requirement 7.8)
        seed_host = args.seed_host
        if args.dns_lookup:
            seed_host = resolve_hostname(seed_host, logger)
            logger.info(f"Original seed device (for filename): {original_seed_device}")
            logger.info(f"Resolved seed host (for discovery): {seed_host}")
        
        # Initialize network walker
        exclude_hostnames = config_manager.get_option('exclude_hostnames', '')
        exclude_ip_ranges = config_manager.get_option('exclude_ip_ranges', '')
        exclude_platforms = config_manager.get_option('exclude_platforms', '')
        exclude_capabilities = config_manager.get_option('exclude_capabilities', '')
        
        # Construct DNS configuration from CLI arguments and config
        dns_config = {
            'enabled': getattr(args, 'enable_dns_verification', False),
            'timeout_seconds': getattr(args, 'dns_timeout', 5.0),
            'retry_count': config_manager.get_option('dns_retry_count', 2),
            'cache_enabled': config_manager.get_option('dns_cache_enabled', True),
            'cache_ttl_seconds': config_manager.get_option('dns_cache_ttl_seconds', 300),
            'concurrent_lookups': config_manager.get_option('dns_concurrent_lookups', 5),
            'performance_logging': config_manager.get_option('dns_performance_logging', False)
        }
        
        network_walker = NetworkWalker(
            max_depth=args.max_depth,
            concurrency=args.concurrency,
            auth_params=ssh_params,
            dns_lookup=args.dns_lookup,
            dns_config=dns_config,
            exclude_hostnames=exclude_hostnames,
            exclude_ip_ranges=exclude_ip_ranges,
            exclude_platforms=exclude_platforms,
            exclude_capabilities=exclude_capabilities
        )
        
        logger.info(f"Starting network discovery from seed device: {seed_host}")
        logger.info(f"Maximum depth: {args.max_depth}")
        logger.info(f"Concurrency: {args.concurrency}")
        logger.info(f"Platform: {args.seed_platform if args.seed_platform else 'auto-detect'}")
        
        # Log exclusion settings if configured
        if exclude_hostnames:
            logger.info(f"Hostname exclusions: {exclude_hostnames}")
        if exclude_ip_ranges:
            logger.info(f"IP range exclusions: {exclude_ip_ranges}")
        if not exclude_hostnames and not exclude_ip_ranges:
            logger.info("No device exclusions configured")
        
        # Initialize performance profiler if requested
        profiler = get_profiler()
        enable_profiling = hasattr(args, 'enable_profiling') and args.enable_profiling
        
        if enable_profiling:
            logger.info("Performance profiling enabled")
        
        # Perform network discovery with performance monitoring
        try:
            logger.info("=" * 40)
            logger.info("PHASE 1: Network Discovery Starting")
            logger.info("=" * 40)
            
            with PerformanceContext("full_network_discovery", {"seed_host": seed_host}):
                discovered_links = network_walker.discover_topology(
                    seed_host=seed_host,
                    seed_platform=args.seed_platform if args.seed_platform else 'auto'
                )
            
            successful_links = [link for link in discovered_links if link.status == "success"]
            failed_links = [link for link in discovered_links if link.status != "success"]
            
            logger.info("=" * 40)
            logger.info("PHASE 1: Network Discovery Complete")
            logger.info(f"Discovery completed: {len(successful_links)} successful links, "
                       f"{len(failed_links)} failed connections")
            
            # Log performance summary if profiling enabled
            if enable_profiling:
                discovery_stats = profiler.get_operation_stats("full_network_discovery")
                if discovery_stats:
                    logger.info(f"Discovery Performance: {discovery_stats['avg_duration']:.2f}s average, "
                              f"Memory delta: {discovery_stats['avg_memory_delta']:.1f}MB")
            
            logger.info("=" * 40)
            
            # Check if we have any results at all (successful or failed)
            if not discovered_links:
                logger.warning("No network links discovered - no devices could be processed")
                return 1

        except Exception as e:
            logger.error(f"Network discovery failed: {e}")
            return 1
        
        # Export to Excel with performance monitoring
        excel_file = None
        try:
            logger.info("=" * 40)
            logger.info("PHASE 2: Excel Export Starting")
            logger.info("=" * 40)
            
            # Determine output path and directory
            output_path = args.out_path if hasattr(args, 'out_path') and args.out_path else None
            output_dir = args.output_dir if hasattr(args, 'output_dir') and args.output_dir else "./reports"
            
            # Initialize Excel exporter
            excel_exporter = ExcelExporter(output_path, output_dir)
            
            # Export topology to Excel (including failed connections)
            logger.info(f"Exporting {len(discovered_links)} network links to Excel...")
            if network_walker.device_inventory:
                logger.info(f"Including {len(network_walker.device_inventory)} device inventory records...")
            
            with PerformanceContext("excel_export_full", {"links_count": len(discovered_links)}):
                excel_file = excel_exporter.export_topology(discovered_links, original_seed_device, network_walker.device_inventory)
            
            logger.info("=" * 40)
            logger.info("PHASE 2: Excel Export Complete")
            logger.info(f"Excel export completed successfully: {excel_file}")
            logger.info("=" * 40)
            
        except Exception as e:
            logger.error(f"Excel export failed: {e}")
            # Don't return 1 here - we still want to show the summary
            logger.warning("Continuing without Excel export due to error")
        
        # Export to PowerPoint diagrams if enabled (via CLI flag or configuration)
        diagram_file = None
        config_diagrams = config_manager.get_option('generate_diagrams', False)
        # Handle both boolean and string values from configuration
        if isinstance(config_diagrams, str):
            config_diagrams_enabled = config_diagrams.lower() == 'true'
        else:
            config_diagrams_enabled = bool(config_diagrams)
        
        # Check individual diagram generation flags - Visio disabled by default
        generate_visio = getattr(args, 'generate_visio', False) or config_manager.get_option('generate_visio', False)  # Default to False
        
        # Use same output directory as Excel
        output_dir = args.output_dir if hasattr(args, 'output_dir') and args.output_dir else "./reports"
        
        # Generate Visio diagrams if enabled
        if generate_visio:
            try:
                logger.info("=" * 40)
                logger.info("PHASE 3: Microsoft Visio Diagram Export Starting")
                logger.info("=" * 40)
                
                # Initialize Visio exporter
                from cdp_walker.export.visio_exporter import VisioExporter
                
                # Convert exclusion strings to lists
                exclude_platforms_list = [p.strip().lower() for p in exclude_platforms.split(',') if p.strip()] if exclude_platforms else []
                exclude_capabilities_list = [c.strip().lower() for c in exclude_capabilities.split(',') if c.strip()] if exclude_capabilities else []
                
                visio_exporter = VisioExporter(output_dir, exclude_platforms_list, exclude_capabilities_list)
                
                # Export topology to Visio diagrams
                logger.info(f"Generating Visio diagrams for {len(discovered_links)} network links...")
                if network_walker.device_inventory:
                    logger.info(f"Including {len(network_walker.device_inventory)} device inventory records...")
                
                visio_file = visio_exporter.export_topology(discovered_links, original_seed_device, network_walker.device_inventory)
                
                logger.info("=" * 40)
                logger.info("PHASE 3: Microsoft Visio Diagram Export Complete")
                logger.info(f"Visio diagrams generated successfully: {visio_file}")
                logger.info("=" * 40)
                
            except Exception as e:
                logger.error(f"Visio diagram export failed: {e}")
                logger.warning("Continuing without Visio diagram export due to error")
        
        # Generate performance report if requested
        if enable_profiling or (hasattr(args, 'performance_report') and args.performance_report):
            try:
                logger.info("=" * 40)
                logger.info("PERFORMANCE REPORT GENERATION")
                logger.info("=" * 40)
                
                # Generate comprehensive performance report
                report_path = create_performance_report(output_dir)
                logger.info(f"Performance report generated: {report_path}")
                
                # Display key performance metrics
                all_stats = profiler.get_operation_stats()
                if all_stats:
                    logger.info("Key Performance Metrics:")
                    for operation, stats in all_stats.items():
                        if stats['count'] > 0:
                            logger.info(f"  {operation}: {stats['count']} calls, "
                                      f"avg {stats['avg_duration']:.2f}s, "
                                      f"memory Δ {stats['avg_memory_delta']:+.1f}MB")
                
                logger.info("=" * 40)
                
            except Exception as e:
                logger.error(f"Performance report generation failed: {e}")
        
        # Export performance metrics if requested
        if hasattr(args, 'profile_export') and args.profile_export:
            try:
                profiler.export_metrics(args.profile_export)
                logger.info(f"Performance metrics exported to: {args.profile_export}")
            except Exception as e:
                logger.error(f"Performance metrics export failed: {e}")
        
        # Final summary
        logger.info("=" * 60)
        logger.info("CDP Network Discovery completed successfully")
        logger.info(f"Total devices processed: {len(network_walker.visited_devices) + len(network_walker.failed_devices)}")
        logger.info(f"Successful connections: {len(network_walker.visited_devices)}")
        logger.info(f"Failed connections: {len(network_walker.failed_devices)}")
        logger.info(f"Network links discovered: {len(successful_links)}")
        
        # Report export results
        if excel_file:
            logger.info(f"Excel report exported to: {excel_file}")
        
        # Report diagram exports
        diagram_exports = []
        if generate_visio and 'visio_file' in locals():
            diagram_exports.append(f"Visio diagram: {visio_file}")
        
        if diagram_exports:
            logger.info("Diagram exports:")
            for export in diagram_exports:
                logger.info(f"  - {export}")
        
        logger.info("=" * 60)
        
        # Return appropriate exit code (requirement 8.4)
        if len(network_walker.failed_devices) == len(network_walker.visited_devices) + len(network_walker.failed_devices):
            # All devices failed
            logger.error("All devices failed to connect")
            return 1
        
        return 0
        
    except KeyboardInterrupt:
        if logger:
            logger.info("Operation cancelled by user")
        else:
            print("\nOperation cancelled by user")
        return 1
        
    except Exception as e:
        if logger:
            logger.error(f"Fatal error: {e}")
        else:
            print(f"Fatal error: {e}")
        return 1


def resolve_hostname(hostname: str, logger) -> str:
    """
    Resolve hostname to IP address if DNS lookup is enabled.
    
    Implements requirement 7.8: DNS lookup support for device names.
    
    Args:
        hostname: Hostname or IP address to resolve
        logger: Logger instance for output
        
    Returns:
        Resolved IP address or original hostname if resolution fails
    """
    # If it's already an IP address, return as-is
    if is_ip_address(hostname):
        logger.debug(f"Seed host {hostname} is already an IP address")
        return hostname
    
    try:
        logger.info(f"Resolving hostname: {hostname}")
        ip_address = socket.gethostbyname(hostname)
        logger.info(f"Resolved {hostname} to {ip_address}")
        return ip_address
        
    except socket.gaierror as e:
        logger.warning(f"DNS resolution failed for {hostname}: {e}")
        logger.warning(f"Using original hostname: {hostname}")
        return hostname
    except Exception as e:
        logger.warning(f"Unexpected error during DNS resolution for {hostname}: {e}")
        logger.warning(f"Using original hostname: {hostname}")
        return hostname


def is_ip_address(text: str) -> bool:
    """
    Check if text is a valid IPv4 address.
    
    Args:
        text: Text to check
        
    Returns:
        True if valid IPv4 address, False otherwise
    """
    try:
        if not text or not isinstance(text, str):
            return False
            
        text = text.strip()
        parts = text.split('.')
        
        if len(parts) != 4:
            return False
            
        for part in parts:
            if not part.isdigit():
                return False
            num = int(part)
            if num < 0 or num > 255:
                return False
                
        return True
        
    except (ValueError, AttributeError):
        return False


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"Fatal error: {e}")
        sys.exit(1)