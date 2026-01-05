# CDP Network Discovery Tool

A Windows-native Python application that performs automated network topology discovery using Cisco Discovery Protocol (CDP). The tool connects to a seed Cisco device via SSH, discovers network topology using breadth-first traversal, and exports comprehensive network information to Excel format.

**Author:** Mark Oldham  
**Version:** 1.2.17  
**Compile Date:** 2026-01-02  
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
- [PowerPoint Diagram Generation](#powerpoint-diagram-generation)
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
- ✅ **PowerPoint Diagram Generation** - Professional network topology diagrams in .pptx format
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
generate_diagrams = False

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
| output | output_dir | ./reports | Directory for Excel and PowerPoint output files |
| output | generate_diagrams | False | Enable automatic PowerPoint diagram generation |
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
# Generate PowerPoint diagram in addition to Excel
python cdp_walk.py --seed-host 192.168.1.1 --generate-diagrams

# Specify platform explicitly
python cdp_walk.py --seed-host 192.168.1.1 --seed-platform ios

# Increase discovery depth with PowerPoint output
python cdp_walk.py --seed-host 192.168.1.1 --max-depth 3 --generate-diagrams
```

### Advanced Usage

```cmd
# Use SSH key authentication with PowerPoint output
python cdp_walk.py --seed-host 192.168.1.1 --key ~/.ssh/id_rsa --generate-diagrams

# Enable DNS lookup and increase concurrency
python cdp_walk.py --seed-host switch01.company.com --dns-lookup --concurrency 20

# Specify custom output location for both Excel and PowerPoint
python cdp_walk.py --seed-host 192.168.1.1 --output-dir C:\Reports\ --generate-diagrams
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
| `--output-dir` | ./reports | Output directory for Excel and PowerPoint files |
| `--generate-diagrams` | disabled | Generate PowerPoint network diagrams (.pptx) |
| `--log-file` | console only | Enable file logging to specified path |
| `--key` | password auth | SSH private key file path |
| `--dns-lookup` | disabled | Enable DNS hostname resolution |
| `--strict-hostkey-check` | disabled | Enable SSH host key verification |
| `--help` | - | Show help message and exit |

### Filename Format

Output files follow these formats:
- **Excel**: `cdp_walk_<SEED>_<YYYYMMDD-HH-MM>.xlsx`
- **PowerPoint**: `cdp_topology_<SEED>_<YYYYMMDD-HH-MM>.pptx`

Examples: 
- `cdp_walk_192-168-1-1_20260101-14-30.xlsx`
- `cdp_topology_192-168-1-1_20260101-14-30.vsdx`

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

## PowerPoint Diagram Generation

The tool can generate professional network topology diagrams in Microsoft PowerPoint format (.pptx) alongside Excel reports. This feature provides visual network documentation suitable for presentations and technical documentation.

### Current Implementation Status

✅ **Available Features:**
- Multi-slide PowerPoint presentations with title, diagram, and device details
- Automatic device type inference (router, switch, firewall, access point)
- Color-coded device shapes with professional styling
- Connection lines with interface labeling
- Domain suffix removal for clean device labeling
- Network graph building with connection consolidation
- Hierarchical layout calculation (core → distribution → access)
- Comprehensive fallback to text and CSV files when PowerPoint creation fails

🚧 **Future Enhancements:**
- Custom device icons and stencils
- Interactive diagram elements
- Advanced layout algorithms for complex topologies

### Enabling PowerPoint Export

#### Method 1: Command Line Flag
```cmd
# Generate both Excel and PowerPoint outputs
python cdp_walk.py --seed-host 192.168.1.1 --generate-diagrams
```

#### Method 2: Configuration File
Add to `cdp_walker.ini`:
```ini
[output]
generate_diagrams = True
```

### Visio Configuration Options

#### Configuration File Settings

Add these options to `cdp_walker.ini`:

```ini
[output]
# Enable/disable Visio generation
generate_visio = True

# Output directory for both Excel and Visio files
output_dir = ./reports
```

### Current Visio Diagram Features

#### Device Type Inference
The tool automatically categorizes devices using intelligent pattern matching:

| Device Type | Detection Criteria | Visual Representation |
|-------------|-------------------|----------------------|
| **Router** | **Hostname patterns**: RTR, ROUTER, CORE, BORDER, WAN, EDGE, GW, GATEWAY<br/>**Capabilities**: "Router" in CDP capabilities | Router icon with blue styling |
| **Switch** | **Hostname patterns**: SW, SWITCH, ACCESS, DIST, DISTRIBUTION<br/>**Capabilities**: "Switch" in CDP capabilities | Switch icon with green styling |
| **Firewall** | **Hostname patterns**: FW, FIREWALL, ASA, FTD, SECURITY, SEC<br/>**Platform**: ASA, Firepower keywords | Firewall icon with red styling |
| **Access Point** | **Hostname patterns**: AP, ACCESSPOINT, WIRELESS, WIFI, AIR<br/>**Capabilities**: "Trans-Bridge" | Access point icon with orange styling |

**Priority Order**: Hostname patterns → Platform information → Capabilities → Default to Switch

#### Clean Device Names
Domain suffixes are automatically removed for diagram clarity:
- `switch01.company.com` → `switch01`
- `router.default` → `router`
- `device.local` → `device`
- `firewall.internal` → `firewall`

#### Network Graph Processing
- **Connection Consolidation**: Multiple CDP entries between same devices are merged
- **Hierarchical Layout**: Devices positioned by network depth (0=core, 1=distribution, 2=access)
- **Interface Simplification**: Long interface names shortened (GigabitEthernet → Gi)

### Visio Output Structure

The generated .vsdx files include:

#### Page Structure
- **Background Page**: Preserves template branding and headers
- **Network Page**: Renamed to "{seed-device} Network" (e.g., "CORE-SW01 Network")
- **Title**: Updated to "CDP Network Topology - {seed-device}"

#### Current Content
- **Device Summary**: Text-based listing of discovered devices by type
- **Connection Summary**: List of network connections with interface details
- **Network Statistics**: Total device and connection counts

#### Template Integration
- Uses professional `network-template.vsdx` from templates directory
- Maintains corporate branding and formatting
- Preserves background elements and styling

### Example Visio Generation

```cmd
# Basic Visio generation
python cdp_walk.py --seed-host 10.1.1.1 --generate-visio

# Multi-layer network with Visio
python cdp_walk.py --seed-host core-switch --max-depth 3 --generate-visio --dns-lookup

# Custom output directory
python cdp_walk.py --seed-host 192.168.1.1 --output-dir C:\NetworkDocs\ --generate-visio
```

### Visio File Compatibility

Generated .vsdx files are compatible with:
- **Microsoft Visio 2013** and later
- **Visio Online** (Office 365)
- **Third-party Visio viewers** (limited functionality)

### Fallback Behavior

When VSDX creation fails, the tool automatically generates:
- **Comprehensive Text Diagram**: `cdp_topology_<SEED>_<TIMESTAMP>_comprehensive_diagram.txt`
- **CSV Data Export**: `cdp_topology_<SEED>_<TIMESTAMP>_network_data.csv`

These files contain complete network topology information suitable for:
- Import into other diagramming tools
- Custom visualization scripts
- Network documentation systems

### Troubleshooting Visio Generation

#### Common Issues

**Problem**: "Visio export failed" errors
**Solutions**:
- Ensure `vsdx` library is installed: `pip install vsdx>=0.5.19`
- Check that `templates/network-template.vsdx` exists
- Verify output directory permissions
- Check available disk space
- Close any open Visio files with the same name

**Problem**: Missing network template
**Solutions**:
- Verify `templates/network-template.vsdx` exists in project directory
- Check file permissions on template file
- Tool will fall back to comprehensive text files if template unavailable

**Problem**: Empty or minimal Visio content
**Solutions**:
- Verify CDP discovery found network devices
- Check that network links were successfully collected
- Review log files for device connection issues
- Ensure seed device has CDP neighbors

#### Debug Information

Enable detailed logging to troubleshoot Visio generation:

```cmd
python cdp_walk.py --seed-host 10.1.1.1 --generate-visio --log-file visio_debug.log
```

The log will show:
- Template detection and loading
- Device type inference decisions
- Network graph building progress
- VSDX creation steps and any errors

## Examples

### Example 1: Basic Network Discovery with PowerPoint

```cmd
python cdp_walk.py --seed-host 10.1.1.1 --generate-diagrams
```

**Output**: Discovers immediate neighbors (depth 1) and creates both Excel and Visio files with results.

### Example 2: Multi-Hop Discovery with Professional Diagrams

```cmd
python cdp_walk.py --seed-host 10.1.1.1 --max-depth 3 --concurrency 15 --generate-visio
```

**Output**: Discovers network topology up to 3 hops with 15 concurrent connections, generating comprehensive Excel reports and hierarchical Visio diagrams.

### Example 3: SSH Key Authentication with Visual Documentation

```cmd
python cdp_walk.py --seed-host core-switch.company.com --key C:\Users\admin\.ssh\id_rsa --dns-lookup --generate-visio
```

**Output**: Uses SSH key authentication, resolves hostnames to IP addresses, and creates professional network diagrams suitable for documentation.

### Example 4: Enterprise Network Documentation

```cmd
python cdp_walk.py --seed-host 10.1.1.1 --max-depth 2 --output-dir C:\NetworkDocs\ --generate-visio --log-file discovery.log
```

**Output**: Comprehensive network discovery with detailed logging, Excel reports, and Visio diagrams in a custom directory.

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

#### Visio Export Errors

**Problem**: "Visio export failed" errors
**Solutions**:
- Ensure vsdx library is installed: `pip install vsdx>=0.5.19`
- Check that `templates/network-template.vsdx` exists in project directory
- Verify output directory permissions and available disk space
- Close any open Visio files with the same name
- Check log files for specific VSDX creation errors

**Problem**: "Network template not found" errors
**Solutions**:
- Verify `templates/network-template.vsdx` exists in project root directory
- Check file permissions on template file (must be readable)
- Ensure template file is not corrupted (try opening in Visio)
- Tool will automatically fall back to comprehensive text files if template unavailable

**Problem**: Missing device shapes or poor layout
**Solutions**:
- Verify network topology has sufficient data for diagram generation
- Check that CDP discovery found network devices and connections
- Review device naming conventions for proper type inference
- Ensure network has hierarchical structure (core → distribution → access)

**Problem**: Overlapping devices or connections
**Solutions**:
- Current implementation uses text-based summaries (visual layout in development)
- Reduce network complexity by limiting `--max-depth`
- Use device exclusions to filter out unnecessary devices
- Consider processing network segments separately

**Problem**: Empty Visio diagrams
**Solutions**:
- Verify CDP discovery was successful (check Excel output first)
- Ensure seed device has CDP neighbors
- Check that network links were collected (review log files)
- Verify template contains required "Demo" page for modification

#### Memory Issues

**Problem**: Out of memory errors with large networks
**Solutions**:
- Reduce `--max-depth` to limit discovery scope
- Decrease `--concurrency` to reduce memory usage
- Process network in smaller segments
- Use 64-bit Python installation
- Disable Visio generation for very large networks (>500 devices)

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
├── templates/                # Visio templates
│   ├── network-template.vsdx # Professional network diagram template
│   └── TGN-v2.0-Template.vsdx # Alternative template
├── cdp_walker/               # Main package
│   ├── __init__.py
│   ├── version.py            # Version management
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
│   ├── export/               # Export functionality
│   │   ├── __init__.py
│   │   ├── excel_exporter.py # Excel report generation
│   │   ├── visio_exporter.py # Visio diagram generation
│   │   └── visio_models.py   # Visio data models
│   └── utils/                # Utility functions
│       ├── __init__.py
│       └── exclusion_checker.py
├── tests/                    # Test suite
│   ├── __init__.py
│   ├── unit/                 # Unit tests
│   ├── property/             # Property-based tests
│   ├── integration/          # Integration tests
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

- **v1.2.17** (2026-01-02): Enhanced Visio network diagram generation with template-based VSDX creation, device type inference, hierarchical layout, and comprehensive fallback files
- **v1.2.0** (2026-01-02): Added basic Visio network diagram generation with device type inference and hierarchical layout
- **v1.0.0** (2026-01-01): Initial release with full CDP discovery functionality

## License

This project is developed for internal use. All rights reserved.

**Author:** Mark Oldham  
**Repository:** [https://github.com/MarkTegna](https://github.com/MarkTegna)  
**Version:** 1.2.17  
**Compile Date:** 2026-01-02

---

*CDP Network Discovery Tool - Automated network topology discovery for Cisco environments*