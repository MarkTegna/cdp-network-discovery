# Design Document: CDP Network Discovery Tool

## Overview

The CDP Network Discovery Tool is a Windows-native Python application that performs automated network topology discovery using Cisco Discovery Protocol (CDP). The system connects to a seed Cisco device via SSH, collects CDP neighbor information, and performs breadth-first traversal of the network topology up to a configurable depth. All discovered network information is exported to Excel format with comprehensive device and link details.

The tool is designed for network administrators who need to map and document network topologies in enterprise environments, supporting concurrent device connections for efficient discovery of large networks.

## Architecture

The system follows a modular architecture with clear separation of concerns:

```mermaid
graph TB
    CLI[CLI Interface] --> Config[Configuration Manager]
    CLI --> Auth[Authentication Manager]
    CLI --> Walker[Network Walker]
    
    Config --> INI[INI File Handler]
    Auth --> Creds[Credential Prompt]
    
    Walker --> Queue[Device Queue]
    Walker --> Pool[Thread Pool]
    Walker --> Visited[Visited Set]
    
    Pool --> Conn[SSH Connection Manager]
    Conn --> CDP[CDP Command Executor]
    CDP --> Parser[CDP Output Parser]
    
    Parser --> Data[Network Data Model]
    Data --> Excel[Excel Exporter]
    Data --> Visio[Visio Exporter]
    
    Walker --> Logger[Logging System]
    Excel --> File[Output File]
    Visio --> VFile[Visio File]
```

### Core Components

1. **CLI Interface**: Handles command-line argument parsing and validation
2. **Configuration Manager**: Manages INI file-based configuration with CLI override support
3. **Authentication Manager**: Securely handles credential collection and SSH key management
4. **Network Walker**: Orchestrates breadth-first network traversal with concurrency control
5. **SSH Connection Manager**: Manages netmiko connections with platform detection
6. **CDP Parser**: Extracts structured data from CDP command output
7. **Excel Exporter**: Generates formatted .xlsx files with multiple sheets
8. **Visio Exporter**: Generates professional network topology diagrams in Visio format
9. **Logging System**: Provides console and file-based logging without credential exposure

## Components and Interfaces

### CLI Interface
```python
class CLIParser:
    def parse_arguments() -> argparse.Namespace
    def validate_required_options(args: Namespace, config: ConfigManager) -> None
```

**Responsibilities:**
- Parse command-line arguments with validation
- Integrate with configuration manager for defaults
- Prompt for missing required parameters

### Configuration Manager
```python
class ConfigManager:
    def __init__(config_path: str)
    def load_config() -> dict
    def save_config(options: dict) -> None
    def get_option(key: str, default: Any) -> Any
    def update_option(key: str, value: Any) -> None
```

**Responsibilities:**
- Load and save INI configuration files
- Provide default values with CLI override support
- Create configuration file if it doesn't exist

### Authentication Manager
```python
class AuthManager:
    def collect_credentials() -> tuple[str, str]
    def setup_ssh_params(args: Namespace) -> dict
    def validate_ssh_key(key_path: str) -> bool
```

**Responsibilities:**
- Securely prompt for username/password using getpass
- Handle SSH key authentication setup
- Configure host key checking parameters

### Network Walker
```python
class NetworkWalker:
    def __init__(max_depth: int, concurrency: int, auth_params: dict)
    def discover_topology(seed_host: str, seed_platform: str) -> list[NetworkLink]
    def _process_device_queue() -> None
    def _add_neighbors_to_queue(device_ip: str, neighbors: list) -> None
```

**Responsibilities:**
- Coordinate breadth-first network traversal
- Manage device queue and visited set
- Control concurrent SSH connections using ThreadPoolExecutor
- Handle device discovery failures gracefully

### SSH Connection Manager
```python
class SSHManager:
    def connect_device(host: str, platform: str, auth_params: dict) -> ConnectHandler
    def detect_platform(connection: ConnectHandler) -> str
    def execute_command(connection: ConnectHandler, command: str) -> str
    def disconnect(connection: ConnectHandler) -> None
```

**Responsibilities:**
- Establish netmiko SSH connections with appropriate device types
- Auto-detect platform using "show version" when not specified
- Execute CDP commands with error handling
- Manage connection lifecycle

### CDP Parser
```python
class CDPParser:
    def parse_cdp_detail(output: str, local_device: str) -> list[CDPNeighbor]
    def _extract_device_id(block: str) -> str
    def _extract_ip_address(block: str) -> str
    def _extract_platform(block: str) -> str
    def _extract_interfaces(block: str) -> tuple[str, str]
    def _normalize_interface_name(interface: str) -> str
```

**Responsibilities:**
- Parse CDP neighbors detail output from IOS/IOS-XE and NX-OS
- Extract structured neighbor information using regex patterns
- Handle missing fields and format variations
- Normalize interface names for consistency

### Excel Exporter
```python
class ExcelExporter:
    def __init__(output_path: str = None, output_dir: str = "./reports")
    def export_topology(links: list[NetworkLink], seed_device: str) -> None
    def _create_consolidated_sheet(links: list[NetworkLink]) -> None
    def _create_device_sheets(links: list[NetworkLink]) -> None
    def _format_worksheet(worksheet: Worksheet) -> None
    def _ensure_output_directory(directory: str) -> None
```

**Responsibilities:**
- Generate .xlsx files with openpyxl
- Create consolidated sheet with all links
- Create per-device sheets with device-specific links
- Apply formatting (bold headers, autofilter, column width)
- Create output directory if it doesn't exist
- Default to "./reports" directory when no specific path provided

### Visio Exporter
```python
class VisioExporter:
    def __init__(output_dir: str = "./reports")
    def export_topology(links: list[NetworkLink], seed_device: str, device_inventory: list[DeviceInventory] = None) -> str
    def _build_network_graph(links: list[NetworkLink]) -> NetworkGraph
    def _consolidate_connections(links: list[NetworkLink]) -> list[ConsolidatedLink]
    def _infer_device_type(device_name: str, platform: str, capabilities: str) -> DeviceType
    def _clean_device_name(device_name: str) -> str
    def _calculate_hierarchical_layout(graph: NetworkGraph) -> dict[str, Position]
    def _create_visio_document() -> VisioDocument
    def _add_device_shapes(doc: VisioDocument, devices: dict, layout: dict) -> None
    def _add_connection_lines(doc: VisioDocument, connections: list) -> None
    def _apply_network_styling(doc: VisioDocument) -> None
```

**Responsibilities:**
- Generate .vsdx files using python-docx or vsdx library
- Build network graph from CDP links with device nodes and connections
- Consolidate multiple links between same device pairs
- Infer device types (router, switch, firewall, AP) from names and platforms
- Clean device names by removing domain suffixes
- Calculate hierarchical layout (core → distribution → access)
- Create professional Visio diagrams with appropriate shapes and connectors
- Apply consistent styling, spacing, and labeling

## Data Models

### NetworkLink
```python
@dataclass
class NetworkLink:
    local_device: str
    local_interface: str
    neighbor_device_id: str
    neighbor_ip_address: str
    neighbor_platform: str
    neighbor_interface: str
    capabilities: str
    holdtime: int
    depth: int
    collection_timestamp: datetime
    status: str = "success"  # success, auth_failed, timeout, unreachable
```

### CDPNeighbor
```python
@dataclass
class CDPNeighbor:
    device_id: str
    ip_address: str
    platform: str
    local_interface: str
    remote_interface: str
    capabilities: str
    holdtime: int
```

### DeviceInfo
```python
@dataclass
class DeviceInfo:
    hostname: str
    ip_address: str
    platform: str
    depth: int
    visited: bool = False
```

### ConsolidatedLink
```python
@dataclass
class ConsolidatedLink:
    """Represents a consolidated connection between two devices for Visio diagrams."""
    local_device: str
    remote_device: str
    interface_pairs: list[tuple[str, str]]  # [(local_int, remote_int), ...]
    connection_type: str  # "single", "multiple", "trunk"
    primary_platform: str
    capabilities: str
```

### DeviceType
```python
from enum import Enum

class DeviceType(Enum):
    ROUTER = "router"
    SWITCH = "switch" 
    FIREWALL = "firewall"
    ACCESS_POINT = "access_point"
    UNKNOWN = "unknown"
```

### Position
```python
@dataclass
class Position:
    """Represents device position in Visio diagram."""
    x: float
    y: float
    layer: int  # 0=core, 1=distribution, 2=access
```

### NetworkGraph
```python
@dataclass
class NetworkGraph:
    """Graph representation of network topology for layout calculation."""
    devices: dict[str, DeviceNode]
    connections: list[ConsolidatedLink]
    
@dataclass
class DeviceNode:
    name: str
    clean_name: str
    device_type: DeviceType
    platform: str
    capabilities: str
    depth: int
    connections: list[str]  # Connected device names
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Based on the prework analysis, I've identified properties that can be tested across all inputs and examples for specific cases. After reviewing for redundancy, here are the consolidated correctness properties:

### Property 1: Credential Consistency
*For any* network discovery session, all SSH connection attempts should use identical credential parameters throughout the entire traversal.
**Validates: Requirements 1.2**

### Property 2: Credential Security
*For any* logging or output operation, credentials should never appear in console output, log files, or Excel exports.
**Validates: Requirements 1.3, 8.2**

### Property 3: Network Traversal Completeness
*For any* valid seed device, the system should successfully connect and collect CDP neighbor information.
**Validates: Requirements 2.1**

### Property 4: Breadth-First Traversal Order
*For any* network topology, devices should be discovered in breadth-first order with correct depth assignment and respect for maximum depth limits.
**Validates: Requirements 2.2, 2.5**

### Property 5: Loop Prevention
*For any* network topology including loops, no device should be visited more than once during traversal.
**Validates: Requirements 2.3**

### Property 6: Error Resilience
*For any* network discovery session with device failures, the system should continue processing remaining devices and log appropriate warnings.
**Validates: Requirements 2.4, 8.3**

### Property 7: Concurrency Control
*For any* configured thread pool size, the number of simultaneous SSH connections should not exceed the specified concurrency limit.
**Validates: Requirements 2.6, 9.3**

### Property 8: CDP Command Execution
*For any* successfully connected device, the "show cdp neighbors detail" command should be executed.
**Validates: Requirements 3.1**

### Property 9: CDP Parsing Completeness
*For any* valid CDP output, all required fields (device ID, IP address, platform, interfaces, capabilities, holdtime) should be extracted when present.
**Validates: Requirements 3.2**

### Property 10: IPv4 Address Preference
*For any* CDP output containing multiple IP addresses, IPv4 addresses should be preferred over IPv6 for neighbor connectivity.
**Validates: Requirements 3.3**

### Property 11: Cross-Platform Parsing
*For any* IOS, IOS-XE, or NX-OS CDP output, the parser should successfully extract neighbor information despite format variations.
**Validates: Requirements 3.5, 4.4**

### Property 12: Interface Name Normalization
*For any* interface name in CDP output, the normalized form should be consistent regardless of the original format variation.
**Validates: Requirements 3.6**

### Property 13: Platform Support
*For any* supported platform (IOS, IOS-XE, NX-OS), the system should use the appropriate netmiko device type.
**Validates: Requirements 4.1, 4.3**

### Property 14: Excel Filename Format
*For any* seed device and timestamp, the generated Excel filename should follow the format "cdp_walk_<SEED>_<YYYYMMDD_HHMM>.xlsx".
**Validates: Requirements 5.1, 10.5**

### Property 15: Excel Structure Completeness
*For any* discovered network topology, the Excel output should contain a consolidated sheet with all links and individual sheets for each device.
**Validates: Requirements 5.2, 5.3**

### Property 16: Excel Data Completeness
*For any* network link in Excel output, depth information and collection timestamps should be included.
**Validates: Requirements 5.5**

### Property 17: Configuration Override Precedence
*For any* configuration option, CLI flag values should take precedence over INI file values.
**Validates: Requirements 6.3**

### Property 18: Configuration Storage Security
*For any* configuration save operation, credentials should never be stored in the INI file.
**Validates: Requirements 6.5**

### Property 19: Platform Parameter Validation
*For any* --seed-platform parameter value, only "ios", "iosxe", or "nxos" should be accepted.
**Validates: Requirements 7.2**

### Property 21: Output Directory Creation
*For any* specified output directory that doesn't exist, the system should create the directory before attempting to write Excel files.
**Validates: Requirements 5.7**

### Property 22: Default Output Directory
*For any* Excel export operation without a specified output directory, files should be placed in the "./reports" directory.
**Validates: Requirements 5.6, 7.6**

### Property 23: Visio File Generation
*For any* network topology data, when Visio export is enabled, a .vsdx file should be generated with valid Visio format structure.
**Validates: Requirements 11.1**

### Property 24: Dual Export Generation
*For any* network discovery with --generate-visio flag, both Excel (.xlsx) and Visio (.vsdx) files should be created in the output directory.
**Validates: Requirements 11.2**

### Property 25: Configuration-Driven Visio Export
*For any* network discovery with generate_visio configuration enabled, Visio files should be generated without requiring CLI flags.
**Validates: Requirements 11.3**

### Property 26: Device Node Completeness
*For any* network topology, every discovered device should appear as a node in the generated Visio diagram.
**Validates: Requirements 11.4**

### Property 27: Device Type Inference
*For any* device with name and platform information, the inferred device type should be consistent and appropriate for the device characteristics.
**Validates: Requirements 11.5**

### Property 28: Connection Completeness
*For any* network topology, every CDP adjacency should appear as a connection in the generated Visio diagram.
**Validates: Requirements 11.6**

### Property 29: Link Consolidation
*For any* pair of devices with multiple CDP entries, they should be represented by a single connection in the Visio diagram with consolidated interface information.
**Validates: Requirements 11.7**

### Property 30: Hierarchical Layout
*For any* network topology, devices should be positioned in the Visio diagram according to their depth level (core → distribution → access).
**Validates: Requirements 11.8**

### Property 31: Consistent Spacing
*For any* network diagram, devices at the same hierarchical level should have consistent Y-coordinates and uniform spacing between levels.
**Validates: Requirements 11.9**

### Property 32: Domain Suffix Removal
*For any* device name containing domain suffixes (.default, .local, .company.com), the suffix should be removed in the Visio diagram labels.
**Validates: Requirements 11.10**

### Property 33: Visio Filename Format
*For any* Visio export, the generated filename should follow the format "cdp_topology_<SEED>_<YYYYMMDD_HHMM>.vsdx".
**Validates: Requirements 11.11**

### Property 34: Consistent Output Directory
*For any* discovery session generating both Excel and Visio files, both file types should be placed in the same output directory.
**Validates: Requirements 11.12**

## Error Handling

The system implements comprehensive error handling at multiple levels:

### Connection-Level Errors
- **SSH Authentication Failures**: Log warning, mark device as failed, continue with remaining devices
- **Network Timeouts**: Implement configurable timeout with retry logic
- **Host Unreachable**: Log error, skip device, continue traversal
- **Platform Detection Failures**: Fall back to manual platform specification

### Parsing-Level Errors
- **Malformed CDP Output**: Log warning, attempt fallback parsing with "show cdp entry *"
- **Missing Required Fields**: Mark fields as unknown, continue processing
- **Interface Name Variations**: Apply normalization rules, log inconsistencies

### System-Level Errors
- **Thread Pool Exhaustion**: Queue devices for later processing
- **Memory Constraints**: Implement streaming processing for large networks
- **File System Errors**: Provide clear error messages with suggested solutions
- **Configuration Errors**: Prompt user for corrections, validate input

### Graceful Degradation
- Individual device failures don't stop overall discovery
- Partial CDP information is still collected and exported
- Failed devices are documented in Excel output with error details
- System continues with reduced functionality when possible

## Testing Strategy

The testing approach combines unit testing for specific examples and property-based testing for universal properties:

### Unit Testing
- **Specific Examples**: Test known CDP output formats from different platforms
- **Edge Cases**: Empty CDP output, malformed responses, missing IP addresses
- **Error Conditions**: Authentication failures, network timeouts, invalid configurations
- **Integration Points**: CLI argument parsing, configuration file handling, Excel generation

### Property-Based Testing
- **Universal Properties**: Test correctness properties across randomized inputs
- **Configuration**: Minimum 100 iterations per property test using Hypothesis library
- **Test Tagging**: Each property test references its design document property
- **Coverage**: Properties validate behavior across all possible input combinations

### Test Organization
```
tests/
├── unit/
│   ├── test_cli_parser.py
│   ├── test_config_manager.py
│   ├── test_cdp_parser.py
│   ├── test_excel_exporter.py
│   └── fixtures/
│       ├── ios_cdp_output.txt
│       ├── nxos_cdp_output.txt
│       └── malformed_cdp_output.txt
├── property/
│   ├── test_network_properties.py
│   ├── test_parsing_properties.py
│   └── test_excel_properties.py
└── integration/
    ├── test_end_to_end.py
    └── test_mock_devices.py
```

### Property Test Configuration
Each property-based test will:
- Run minimum 100 iterations with randomized inputs
- Use Hypothesis library for Python property-based testing
- Include tag comments referencing design properties
- Tag format: **Feature: cdp-network-discovery, Property {number}: {property_text}**

### Mock Testing Strategy
- Mock SSH connections for unit tests to avoid requiring real network devices
- Use recorded CDP output samples for parser testing
- Mock file system operations for configuration and Excel testing
- Simulate network failures and timeouts for error handling tests

<function_calls>
<invoke name="prework">
<parameter name="featureName">cdp-network-discovery