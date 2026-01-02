# CDP Network Discovery Tool

A Windows-native Python application that performs automated network topology discovery using Cisco Discovery Protocol (CDP). The tool connects to a seed Cisco device via SSH, discovers network topology using breadth-first traversal, and exports comprehensive network information to Excel format.

**Author:** Mark Oldham  
**Version:** 1.0.0  
**Compile Date:** 2026-01-01  
**Repository:** [https://github.com/MarkTegna](https://github.com/MarkTegna)

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [System Requirements](#system-requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Command Line Options](#command-line-options)
- [Output Format](#output-format)
- [Examples](#examples)
- [Troubleshooting](#troubleshooting)
- [Building Executable](#building-executable)
- [Project Structure](#project-structure)
- [Development](#development)
- [License](#license)

## Overview

The CDP Network Discovery Tool is designed for network administrators who need to map and document network topologies in enterprise Cisco environments. The tool performs secure SSH connections to network devices, collects CDP (Cisco Discovery Protocol) neighbor information, and generates comprehensive Excel reports with network topology data.

### Key Capabilities

- **Automated Discovery**: Breadth-first traversal starting from a seed device
- **Multi-Platform Support**: Works with Cisco IOS, IOS-XE, and NX-OS devices
- **Secure Authentication**: SSH key and password authentication with credential protection
- **Concurrent Processing**: Configurable thread pool for efficient large network discovery
- **Comprehensive Reporting**: Excel output with consolidated and per-device sheets
- **Error Resilience**: Continues discovery even when individual devices fail
- **Configuration Management**: INI file-based configuration with CLI override support

## Features

- ✅ **Secure SSH Authentication** - Password and SSH key support with masked input
- ✅ **Platform Auto-Detection** - Automatic detection of IOS/IOS-XE/NX-OS platforms
- ✅ **Breadth-First Traversal** - Systematic network discovery with loop prevention
- ✅ **Device Exclusions** - Exclude devices by hostname patterns and IP ranges
- ✅ **Concurrent Connections** - Configurable thread pool for performance
- ✅ **Excel Export** - Formatted .xlsx files with multiple sheets
- ✅ **Configuration Management** - INI file configuration with CLI overrides
- ✅ **Comprehensive Logging** - Console and file logging with credential protection
- ✅ **DNS Resolution** - Optional hostname to IP address resolution
- ✅ **Error Handling** - Graceful handling of device failures and timeouts

## System Requirements

- **Operating System**: Windows 10/11 (64-bit)
- **Python Version**: Python 3.11 or higher
- **Memory**: Minimum 512MB RAM (2GB+ recommended for large networks)
- **Network**: SSH connectivity to target Cisco devices
- **Permissions**: Read/write access for configuration and output files

### Supported Cisco Platforms

- Cisco IOS (routers and switches)
- Cisco IOS-XE (ISR, ASR, Catalyst 9000 series)
- Cisco NX-OS (Nexus switches)

## Installation

### Option 1: Python Installation (Recommended for Development)

1. **Install Python 3.11+** from [python.org](https://python.org)
2. **Clone or download** the project files
3. **Install dependencies**:
   ```cmd
   pip install -r requirements.txt
   ```
4. **Verify installation**:
   ```cmd
   python cdp_walk.py --help
   ```

### Option 2: Windows Executable (Recommended for Production)

1. **Download** the pre-built executable from the releases page
2. **Extract** all files to a directory (e.g., `C:\Tools\CDP_Walker\`)
3. **Run** from command prompt:
   ```cmd
   cdp_walk.exe --help
   ```

## Configuration

The tool uses an INI configuration file (`cdp_walker.ini`) to store default settings. The configuration file is automatically created on first run.

### Configuration File Format

```ini
[connection]
max_depth = 1
concurrency = 10
dns_lookup = False
strict_hostkey_check = False

[output]
output_dir = ./reports

[discovery]
seed_platform = 

[exclusions]
exclude_hostnames = LUMT*, LUMV*
exclude_ip_ranges = 10.70.0.0/16

[testing]
save_test_credentials = False
```

### Configuration Options

| Section | Option | Default | Description |
|---------|--------|---------|-------------|
| connection | max_depth | 1 | Maximum hops from seed device |
| connection | concurrency | 10 | Number of concurrent SSH connections |
| connection | dns_lookup | False | Enable DNS hostname resolution |
| connection | strict_hostkey_check | False | Enable SSH host key verification |
| output | output_dir | ./reports | Directory for Excel output files |
| exclusions | exclude_hostnames | LUMT*, LUMV* | Comma-separated hostname patterns to exclude (supports wildcards) |
| exclusions | exclude_ip_ranges | 10.70.0.0/16 | Comma-separated IP ranges to exclude (CIDR notation) |

**Note**: Command-line arguments always override configuration file values.

### Device Exclusions

The tool supports excluding devices from network discovery based on hostname patterns and IP address ranges:

- **Hostname Patterns**: Use wildcards (*) to match device names. Examples:
  - `LUMT*` - Excludes all devices starting with "LUMT"
  - `*-PHONE` - Excludes all devices ending with "-PHONE"
  - `TEST-*` - Excludes all devices starting with "TEST-"

- **IP Ranges**: Use CIDR notation to exclude entire subnets. Examples:
  - `10.70.0.0/16` - Excludes all IPs from 10.70.0.0 to 10.70.255.255
  - `192.168.100.0/24` - Excludes all IPs from 192.168.100.0 to 192.168.100.255
  - `172.16.1.100/32` - Excludes only the specific IP 172.16.1.100

Excluded devices will not be queued for SSH connections but may still appear in the Excel output if discovered as CDP neighbors.

## Usage

### Basic Usage

```cmd
# Discover network topology from a seed device
python cdp_walk.py --seed-host 192.168.1.1

# Specify platform explicitly
python cdp_walk.py --seed-host 192.168.1.1 --seed-platform ios

# Increase discovery depth
python cdp_walk.py --seed-host 192.168.1.1 --max-depth 3
```

### Advanced Usage

```cmd
# Use SSH key authentication
python cdp_walk.py --seed-host 192.168.1.1 --key ~/.ssh/id_rsa

# Enable DNS lookup and increase concurrency
python cdp_walk.py --seed-host switch01.company.com --dns-lookup --concurrency 20

# Specify custom output location
python cdp_walk.py --seed-host 192.168.1.1 --out C:\Reports\network_topology.xlsx
```

## Command Line Options

### Required Arguments

| Argument | Description |
|----------|-------------|
| `--seed-host` | IP address or hostname of the starting device |

### Optional Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--seed-platform` | auto-detect | Platform type: ios, iosxe, nxos |
| `--max-depth` | 1 | Maximum discovery depth (hops from seed) |
| `--concurrency` | 10 | Number of concurrent SSH connections |
| `--out` | auto-generated | Output Excel file path |
| `--log-file` | console only | Enable file logging to specified path |
| `--key` | password auth | SSH private key file path |
| `--dns-lookup` | disabled | Enable DNS hostname resolution |
| `--strict-hostkey-check` | disabled | Enable SSH host key verification |
| `--help` | - | Show help message and exit |

### Filename Format

Output files follow the format: `cdp_walk_<SEED>_<YYYYMMDD-HH-MM>.xlsx`

Example: `cdp_walk_192-168-1-1_20260101-14-30.xlsx`

## Output Format

The tool generates Excel files with multiple sheets:

### Consolidated Sheet

Contains all discovered network links with columns:
- Local Device
- Local Interface  
- Neighbor Device ID
- Neighbor IP Address
- Neighbor Platform
- Neighbor Interface
- Capabilities
- Holdtime
- Depth
- Collection Timestamp
- Status

### Individual Device Sheets

Separate sheets for each discovered device showing:
- Device-specific CDP neighbor information
- Connection status and error details
- Discovery timestamp and depth information

### Formatting Features

- **Bold headers** for easy reading
- **AutoFilter** enabled for data sorting
- **Auto-adjusted column widths** for optimal display
- **Error highlighting** for failed connections

## Examples

### Example 1: Basic Network Discovery

```cmd
python cdp_walk.py --seed-host 10.1.1.1
```

**Output**: Discovers immediate neighbors (depth 1) and creates Excel file with results.

### Example 2: Multi-Hop Discovery

```cmd
python cdp_walk.py --seed-host 10.1.1.1 --max-depth 3 --concurrency 15
```

**Output**: Discovers network topology up to 3 hops with 15 concurrent connections.

### Example 3: SSH Key Authentication

```cmd
python cdp_walk.py --seed-host core-switch.company.com --key C:\Users\admin\.ssh\id_rsa --dns-lookup
```

**Output**: Uses SSH key authentication and resolves hostnames to IP addresses.

### Example 4: Testing Configuration

```cmd
python cdp_walk.py --seed-host 10.1.1.1 --log-file discovery.log
```

**Output**: Tests discovery process with detailed logging to file.

## Troubleshooting

### Common Issues

#### Authentication Failures

**Problem**: "Authentication failed" errors
**Solutions**:
- Verify username and password are correct
- Check if SSH is enabled on target devices
- Ensure user has appropriate privileges
- Try SSH key authentication with `--key` option

#### Connection Timeouts

**Problem**: "Connection timeout" errors
**Solutions**:
- Verify network connectivity to devices
- Check firewall rules for SSH (port 22)
- Reduce concurrency with `--concurrency 5`
- Increase timeout in device configuration

#### Platform Detection Issues

**Problem**: "Platform detection failed" errors
**Solutions**:
- Specify platform explicitly with `--seed-platform ios`
- Verify device responds to "show version" command
- Check device compatibility (IOS/IOS-XE/NX-OS only)

#### CDP Not Available

**Problem**: "CDP not enabled" or empty results
**Solutions**:
- Enable CDP on devices: `cdp run` (global) and `cdp enable` (interface)
- Verify CDP neighbors exist: `show cdp neighbors`
- Check if LLDP is used instead of CDP

#### Excel Export Errors

**Problem**: "Excel export failed" errors
**Solutions**:
- Ensure output directory exists and is writable
- Close any open Excel files with same name
- Check available disk space
- Verify openpyxl library is installed

#### Memory Issues

**Problem**: Out of memory errors with large networks
**Solutions**:
- Reduce `--max-depth` to limit discovery scope
- Decrease `--concurrency` to reduce memory usage
- Process network in smaller segments
- Use 64-bit Python installation

### Debug Mode

Enable detailed logging for troubleshooting:

```cmd
python cdp_walk.py --seed-host 10.1.1.1 --log-file debug.log
```

### Getting Help

1. **Check the log files** for detailed error messages
2. **Verify network connectivity** to target devices
3. **Review device configurations** for CDP and SSH settings

## Building Executable

To create a Windows executable using PyInstaller:

### Prerequisites

```cmd
pip install pyinstaller
```

### Build Process

1. **Run the build script**:
   ```cmd
   build_exe.bat
   ```

2. **Executable location**: `dist\cdp_walk.exe`

3. **Distribution**: Copy entire `dist\` directory contents

### Manual Build

```cmd
pyinstaller --onefile --console --name "cdp_walk" cdp_walk.py
```

The executable includes all dependencies and can run on Windows systems without Python installed.

## Project Structure

```
cdp-network-discovery/
├── cdp_walk.py                 # Main entry point
├── build_exe.bat              # PyInstaller build script
├── requirements.txt           # Python dependencies
├── README.md                  # This documentation
├── cdp_walker.ini            # Configuration file
├── test_config.ini           # Test configuration
├── cdp_walker/               # Main package
│   ├── __init__.py
│   ├── logging_config.py     # Logging configuration
│   ├── cli/                  # Command-line interface
│   │   ├── __init__.py
│   │   └── cli_parser.py
│   ├── config/               # Configuration management
│   │   ├── __init__.py
│   │   └── config_manager.py
│   ├── auth/                 # Authentication management
│   │   ├── __init__.py
│   │   └── auth_manager.py
│   ├── network/              # Network discovery and SSH
│   │   ├── __init__.py
│   │   ├── network_walker.py
│   │   └── ssh_manager.py
│   ├── parser/               # CDP output parsing
│   │   ├── __init__.py
│   │   └── cdp_parser.py
│   └── export/               # Excel export functionality
│       ├── __init__.py
│       └── excel_exporter.py
├── tests/                    # Test suite
│   ├── __init__.py
│   ├── unit/                 # Unit tests
│   ├── property/             # Property-based tests
│   └── fixtures/             # Test fixtures
└── .kiro/                    # Kiro specification files
    └── specs/
        └── cdp-network-discovery/
            ├── requirements.md
            ├── design.md
            └── tasks.md
```

## Development

### Development Setup

1. **Clone repository**:
   ```cmd
   git clone https://github.com/MarkTegna/cdp-network-discovery.git
   cd cdp-network-discovery
   ```

2. **Install development dependencies**:
   ```cmd
   pip install -r requirements.txt
   pip install pytest hypothesis
   ```

3. **Run tests**:
   ```cmd
   python -m pytest tests/
   ```

### Testing

The project includes comprehensive test coverage:

- **Unit Tests**: Test individual components with specific examples
- **Property-Based Tests**: Test universal properties with randomized inputs
- **Integration Tests**: Test end-to-end workflows with mocked devices

### Contributing

This project follows specification-driven development:

1. **Requirements**: Defined in `.kiro/specs/cdp-network-discovery/requirements.md`
2. **Design**: Documented in `.kiro/specs/cdp-network-discovery/design.md`
3. **Tasks**: Implementation plan in `.kiro/specs/cdp-network-discovery/tasks.md`

### Version History

- **v1.0.0** (2026-01-01): Initial release with full CDP discovery functionality

## License

This project is developed for internal use. All rights reserved.

**Author:** Mark Oldham  
**Repository:** [https://github.com/MarkTegna](https://github.com/MarkTegna)  
**Version:** 1.0.0  
**Compile Date:** 2026-01-01

---

*CDP Network Discovery Tool - Automated network topology discovery for Cisco environments*