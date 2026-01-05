# Design Document

## Overview

The CDP Network Discovery Tool is a comprehensive Python application designed for Windows environments that automates Cisco network topology discovery using the Cisco Discovery Protocol (CDP). The system employs a modular architecture with clear separation of concerns, implementing breadth-first network traversal, multi-platform device support, and dual-format output generation (Excel reports and Microsoft Visio diagrams).

The application follows enterprise-grade design principles with robust error handling, security-conscious credential management, and scalable concurrent processing capabilities suitable for large network infrastructures.

## Architecture

The system implements a layered architecture with the following key components:

```
┌─────────────────────────────────────────────────────────────┐
│                    Main Application (cdp_walk.py)           │
├─────────────────────────────────────────────────────────────┤
│  CLI Parser  │  Config Manager  │  Auth Manager  │ Logging  │
├─────────────────────────────────────────────────────────────┤
│           Network Walker (Discovery Engine)                 │
├─────────────────────────────────────────────────────────────┤
│  SSH Manager  │  CDP Parser  │  Platform Detection         │
├─────────────────────────────────────────────────────────────┤
│  Excel Exporter  │  Visio Exporter (COM Interface)         │
└─────────────────────────────────────────────────────────────┘
```

### Core Design Principles

1. **Modular Architecture**: Each component has a single responsibility and well-defined interfaces
2. **Error Resilience**: Individual device failures do not halt the entire discovery process
3. **Security First**: Credentials are never logged or stored in plain text
4. **Platform Agnostic**: Supports multiple Cisco platforms with automatic detection
5. **Concurrent Processing**: Thread-based parallelism for improved performance
6. **Professional Output**: Enterprise-ready Excel reports and Visio diagrams

## Components and Interfaces

### CLI Parser (`cdp_walker/cli/cli_parser.py`)

**Purpose**: Command-line argument processing and validation

**Key Methods**:
- `parse_args()`: Process command-line arguments with validation
- `validate_arguments()`: Ensure required parameters and valid combinations

**Interfaces**:
- Input: Command-line arguments
- Output: Validated configuration dictionary

### Configuration Manager (`cdp_walker/config/config_manager.py`)

**Purpose**: INI-based configuration management with CLI override support

**Key Methods**:
- `load_config()`: Load configuration from INI files
- `save_config()`: Save configuration with defaults
- `get_option()`: Retrieve configuration values with CLI override
- `update_option()`: Update configuration values

**Interfaces**:
- Input: INI files, CLI overrides
- Output: Configuration values for application components

### Authentication Manager (`cdp_walker/auth/auth_manager.py`)

**Purpose**: Secure credential collection and SSH parameter setup

**Key Methods**:
- `collect_credentials()`: Masked password input using getpass
- `setup_ssh_params()`: Configure SSH connection parameters
- `validate_ssh_key()`: Validate SSH key file existence and permissions

**Interfaces**:
- Input: User prompts, SSH key paths
- Output: Secure credential dictionary for SSH connections

### SSH Manager (`cdp_walker/connection/ssh_manager.py`)

**Purpose**: Device connection management with multi-protocol support

**Key Methods**:
- `connect_device()`: Establish SSH/Telnet connections with automatic fallback
- `detect_platform()`: Automatic platform detection using "show version"
- `execute_command()`: Command execution with timeout handling
- `disconnect()`: Clean connection termination

**Interfaces**:
- Input: Device IP, credentials, platform hints
- Output: Command execution results, platform information

### CDP Parser (`cdp_walker/parsing/cdp_parser.py`)

**Purpose**: Multi-platform CDP output parsing and neighbor extraction

**Key Methods**:
- `parse_cdp_detail()`: Extract neighbor information from CDP output
- `_extract_device_id()`: Parse device identifiers with hostname cleaning
- `_extract_ip_addresses()`: Extract and prioritize IPv4 addresses
- `_extract_platform()`: Parse platform information
- `_normalize_interface_name()`: Standardize interface naming conventions

**Interfaces**:
- Input: Raw CDP command output (IOS/IOS-XE/NX-OS formats)
- Output: Structured neighbor information dictionaries

### Network Walker (`cdp_walker/discovery/network_walker.py`)

**Purpose**: Breadth-first network topology discovery engine

**Key Methods**:
- `discover_topology()`: Main discovery orchestration with progress tracking
- `_process_device()`: Individual device processing with error handling
- `_add_neighbors_to_queue()`: Queue management with loop prevention
- `_should_exclude_device()`: Device filtering based on exclusion criteria

**Key Features**:
- Breadth-first traversal ensuring systematic discovery
- Concurrent processing using ThreadPoolExecutor
- Visited device tracking for loop prevention
- Configurable depth limiting
- Progress indicators for large networks

**Interfaces**:
- Input: Seed devices, discovery parameters
- Output: Complete network topology with device inventory

### Excel Exporter (`cdp_walker/export/excel_exporter.py`)

**Purpose**: Comprehensive Excel report generation with professional formatting

**Key Methods**:
- `export_topology()`: Main export orchestration
- `_create_consolidated_sheet()`: Network links summary
- `_create_device_inventory_sheet()`: Device details compilation
- `_create_device_sheets()`: Individual device worksheets
- `_apply_formatting()`: Professional styling and auto-sizing

**Output Format**:
- Consolidated sheet: All network connections
- Device inventory: Complete device information
- Individual sheets: Per-device CDP neighbor details
- Professional formatting with headers, filters, and auto-sizing

**Interfaces**:
- Input: Network topology data, device inventory
- Output: Excel files with timestamp-based naming

### Visio Exporter (`cdp_walker/export/visio_exporter.py`)

**Purpose**: Microsoft Visio network diagram generation using COM interface

**Key Methods**:
- `export_topology()`: Main Visio export orchestration
- `_create_visio_application()`: COM interface initialization
- `_create_new_document()`: Document creation from scratch
- `_load_network_stencils()`: Access built-in Visio stencils
- `_add_device_shapes()`: Device representation with type inference
- `_add_connection_lines()`: CDP adjacency visualization
- `_calculate_hierarchical_layout()`: Network depth-based positioning
- `_cleanup_visio_resources()`: COM resource management

**Architecture Features**:
- COM-only implementation using pywin32
- Template-free document creation
- Built-in stencil access through COM automation
- Hierarchical layout (core → distribution → access)
- Professional network styling
- Clean failure when Visio unavailable (no fallback routines)
- Disabled by default (enabled via configuration or CLI flag)

**Interfaces**:
- Input: Network topology data, device inventory
- Output: Professional Visio diagrams with hierarchical layout

## Data Models

### Device Information Structure
```python
{
    'hostname': str,           # Device hostname or IP
    'ip_address': str,         # Primary IP address
    'platform': str,           # Device platform (IOS/IOS-XE/NX-OS)
    'capabilities': str,       # Device capabilities
    'software_version': str,   # Software version information
    'serial_number': str,      # Device serial number
    'model': str,             # Hardware model
    'uptime': str,            # Device uptime
    'last_updated': datetime,  # Discovery timestamp
    'depth': int,             # Discovery depth level
    'seed_device': bool,      # Whether device was a seed
    'connection_status': str,  # Success/failure status
    'error_message': str      # Error details if applicable
}
```

### Network Link Structure
```python
{
    'local_device': str,       # Source device hostname
    'local_interface': str,    # Source interface
    'remote_device': str,      # Destination device hostname
    'remote_interface': str,   # Destination interface
    'remote_ip': str,         # Destination IP address
    'platform': str,          # Remote device platform
    'capabilities': str,      # Remote device capabilities
    'discovery_time': datetime # Link discovery timestamp
}
```

### Consolidated Connection Structure (Visio)
```python
{
    'device_a': str,          # First device in connection
    'device_b': str,          # Second device in connection
    'interfaces_a': List[str], # All interfaces on device A
    'interfaces_b': List[str], # All interfaces on device B
    'connection_count': int    # Number of physical connections
}
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Credential Consistency
*For any* network discovery session, all devices should be accessed using the same set of credentials provided at session start
**Validates: Requirements 1.2**

### Property 2: Credential Security
*For any* log output or configuration file, no credential information should be present in plain text
**Validates: Requirements 1.3, 8.2**

### Property 3: Network Traversal Completeness
*For any* set of seed devices, all reachable devices through CDP adjacencies should be discovered within the specified depth limit
**Validates: Requirements 2.1**

### Property 4: Breadth-First Traversal Order
*For any* network topology, devices should be discovered in breadth-first order with consistent depth level assignment
**Validates: Requirements 2.2, 2.5**

### Property 5: Loop Prevention
*For any* network with loops, the discovery process should terminate without infinite recursion
**Validates: Requirements 2.3**

### Property 6: Error Resilience
*For any* network discovery session, individual device failures should not prevent discovery of remaining reachable devices
**Validates: Requirements 2.4, 8.3**

### Property 7: Concurrency Control
*For any* concurrent device processing, the final topology should be identical to sequential processing results
**Validates: Requirements 2.6, 9.3**

### Property 8: CDP Command Execution
*For any* supported platform, CDP neighbor information should be successfully retrieved using appropriate platform-specific commands
**Validates: Requirements 3.1**

### Property 9: CDP Parsing Completeness
*For any* valid CDP output, all neighbor entries should be successfully parsed and extracted
**Validates: Requirements 3.2**

### Property 10: IPv4 Address Preference
*For any* CDP neighbor with multiple IP addresses, IPv4 addresses should be preferred over IPv6 addresses
**Validates: Requirements 3.3**

### Property 11: Cross-Platform Parsing
*For any* supported platform (IOS/IOS-XE/NX-OS), CDP output should be correctly parsed regardless of format variations
**Validates: Requirements 3.5, 4.4**

### Property 12: Interface Name Normalization
*For any* interface name variation, the normalized form should be consistent across different platform representations
**Validates: Requirements 3.6**

### Property 13: Platform Support
*For any* supported Cisco platform, automatic platform detection should correctly identify the device type
**Validates: Requirements 4.1, 4.3**

### Property 14: Excel Filename Format
*For any* Excel export operation, the generated filename should follow YYYYMMDD-HH-MM format with 24-hour time notation
**Validates: Requirements 5.1, 10.5**

### Property 15: Excel Structure Completeness
*For any* network topology, the Excel export should contain consolidated, inventory, and individual device sheets
**Validates: Requirements 5.2, 5.3**

### Property 16: Excel Data Completeness
*For any* discovered device, all available device information should be present in the Excel export
**Validates: Requirements 5.5**

### Property 17: Configuration Override Precedence
*For any* configuration parameter, CLI arguments should override INI file values when both are specified
**Validates: Requirements 6.3**

### Property 18: Configuration Storage Security
*For any* configuration file operation, sensitive information should never be stored in plain text
**Validates: Requirements 6.5**

### Property 19: Platform Parameter Validation
*For any* platform parameter value, only supported platforms (auto, ios, iosxe, nxos) should be accepted
**Validates: Requirements 7.2**

### Property 20: Error Status Documentation
*For any* device connection failure, the error condition should be documented in the Excel export
**Validates: Requirements 8.5**

### Property 21: Output Directory Creation
*For any* specified output directory, the directory should be created if it does not exist
**Validates: Requirements 5.7**

### Property 22: Default Output Directory
*For any* export operation without specified output directory, files should be placed in "./reports" directory
**Validates: Requirements 5.6, 7.6**

### Property 23: Visio File Generation
*For any* network topology with Visio export enabled, a valid VSDX file should be generated
**Validates: Requirements 11.1**

### Property 24: Dual Export Generation
*For any* discovery session with both Excel and Visio explicitly enabled, both file types should be generated successfully
**Validates: Requirements 11.2**

### Property 25: Configuration-Driven Visio Export
*For any* configuration with generate_visio enabled, Visio diagrams should be created when explicitly requested
**Validates: Requirements 11.3**

### Property 26: Device Node Completeness
*For any* discovered device, the device should appear as a node in the generated Visio diagram
**Validates: Requirements 11.4**

### Property 27: Device Type Inference
*For any* device with platform and hostname information, an appropriate device type should be inferred for Visio representation
**Validates: Requirements 11.5**

### Property 28: Connection Completeness
*For any* CDP adjacency in the network topology, a corresponding connection should exist in the Visio diagram
**Validates: Requirements 11.6**

### Property 29: Link Consolidation
*For any* multiple connections between the same device pair, they should be consolidated into a single connection in Visio diagrams
**Validates: Requirements 11.7**

### Property 30: Hierarchical Layout
*For any* network topology, devices should be positioned hierarchically by depth level in Visio diagrams
**Validates: Requirements 11.8**

### Property 32: Domain Suffix Removal
*For any* device hostname with domain suffix, the suffix should be removed for cleaner Visio diagram presentation
**Validates: Requirements 11.10**

### Property 33: Visio Filename Format
*For any* Visio export operation, the filename should follow "cdp_topology_<SEED>_<YYYYMMDD_HHMM>.vsdx" format
**Validates: Requirements 11.11**

### Property 54: Excel Default Behavior
*For any* discovery session without explicit diagram flags, only Excel reports should be generated by default
**Validates: Requirements 7.11**

### Property 55: COM Interface Exclusivity
*For any* Visio operation, only pywin32 COM interface should be used without any vsdx library dependencies
**Validates: Requirements 12.1, 12.2**

### Property 56: No Fallback Routines
*For any* Visio export attempt when Microsoft Visio is not installed, the system should fail cleanly without fallback routines
**Validates: Requirements 12.3**

### Property 57: Template-Free Creation
*For any* Visio document creation, documents should be created from scratch without requiring external templates
**Validates: Requirements 12.4**

### Property 58: COM Resource Management
*For any* Visio COM operation, all COM resources should be properly cleaned up after use
**Validates: Requirements 12.6**

## Error Handling

### Connection Error Handling
- **SSH Connection Failures**: Automatic fallback to Telnet with appropriate logging
- **Authentication Failures**: Clear error messages with credential validation guidance
- **Timeout Handling**: Configurable timeouts with graceful degradation
- **Platform Detection Failures**: Fallback to manual platform specification

### Discovery Error Handling
- **Individual Device Failures**: Continue processing remaining devices with error documentation
- **CDP Command Failures**: Attempt fallback commands before marking device as failed
- **Network Loops**: Visited device tracking prevents infinite recursion
- **Depth Limit Exceeded**: Graceful termination with progress reporting

### Export Error Handling
- **File System Errors**: Directory creation with permission validation
- **Excel Generation Errors**: Detailed error reporting with partial export capability
- **Visio COM Errors**: Clean failure with clear error messages when Visio unavailable
- **Resource Management**: Proper cleanup of file handles and COM objects

## Testing Strategy

### Dual Testing Approach
The system employs both unit testing and property-based testing for comprehensive coverage:

- **Unit Tests**: Verify specific examples, edge cases, and error conditions
- **Property Tests**: Verify universal properties across all inputs using Hypothesis library
- **Integration Tests**: End-to-end workflow validation with mocked network devices

### Property-Based Testing Configuration
- **Library**: Hypothesis for Python property-based testing
- **Iterations**: Minimum 100 iterations per property test
- **Test Tagging**: Each property test references its design document property
- **Tag Format**: **Feature: cdp-network-discovery, Property {number}: {property_text}**

### Unit Testing Focus Areas
- **SSH Manager**: Connection establishment, platform detection, command execution
- **CDP Parser**: Multi-platform parsing with real CDP output fixtures
- **Network Walker**: Traversal logic, concurrency, and error handling
- **Excel Exporter**: File generation, formatting, and data completeness
- **Visio Exporter**: COM interface operations and diagram generation
- **Configuration Manager**: INI file handling and CLI override logic

### Integration Testing Scenarios
- **Complete Discovery Workflows**: End-to-end testing with mocked devices
- **Error Scenarios**: Network failures, authentication issues, platform detection
- **Configuration Handling**: INI files, CLI overrides, and default behaviors
- **Export Generation**: Both Excel and Visio output validation

The testing strategy ensures that both concrete examples work correctly (unit tests) and universal properties hold across all possible inputs (property tests), providing comprehensive validation of system correctness.