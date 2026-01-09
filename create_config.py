#!/usr/bin/env python3
"""
Create comprehensive configuration file for CDP Network Discovery Tool.

This script creates a single configuration file with all options and their defaults.

Author: Mark Oldham
"""

import sys
import os
from pathlib import Path

# Add the current directory to Python path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cdp_walker.version import get_version_info


def create_comprehensive_config():
    """Create comprehensive configuration file with all options and defaults."""
    
    version_info = get_version_info()
    
    config_content = f"""# CDP Network Discovery Tool - Configuration File
# Author: Mark Oldham
# Version: {version_info['version']}
# 
# This file contains all available configuration options with their default values.
# Modify values as needed for your environment.

[connection]
# Maximum discovery depth (0 = seed only, 1 = seed + neighbors, etc.)
max_depth = 9

# Number of concurrent SSH connections (1-50)
concurrency = 10

# Enable DNS lookup for device names (true/false)
dns_lookup = true

# Strict SSH host key checking (true/false)
strict_hostkey_check = false

# SSH connection timeout in seconds (5-300)
connection_timeout = 30

# SSH command timeout in seconds (5-300)
command_timeout = 60

[dns_verification]
# Enable DNS verification for discovered devices (true/false)
enabled = true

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
    
    # Write the configuration file
    config_path = Path("dist/cdp_walker.ini")
    with open(config_path, 'w', encoding='utf-8') as f:
        f.write(config_content)
    
    print(f'Comprehensive configuration file created: {config_path}')


if __name__ == "__main__":
    create_comprehensive_config()