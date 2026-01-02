# Requirements Document

## Introduction

A Windows-only Python 3 program that securely connects to Cisco network devices via SSH, discovers network topology using CDP (Cisco Discovery Protocol), and exports the discovered network information to Excel format. The tool performs breadth-first traversal of the network starting from a seed device, collecting CDP neighbor information and device attributes.

## Glossary

- **CDP_Walker**: The main system that performs network discovery
- **Seed_Device**: The initial Cisco router/switch used as the starting point for discovery
- **Network_Hop**: A single step in the network traversal from one device to its directly connected neighbor
- **Device_Credentials**: Username and password used for SSH authentication across all devices
- **Excel_Exporter**: Component responsible for generating .xlsx output files
- **CDP_Parser**: Component that extracts neighbor information from CDP command output

## Requirements

### Requirement 1: Secure Device Authentication

**User Story:** As a network administrator, I want to securely authenticate to network devices, so that I can access CDP information without exposing credentials.

#### Acceptance Criteria

1. WHEN the program starts, THE CDP_Walker SHALL prompt for username and password using masked input 
2. THE CDP_Walker SHALL use the same credentials for all devices in the network walk
3. THE CDP_Walker SHALL never echo credentials to console or write them to disk
4. WHERE SSH key authentication is available, THE CDP_Walker SHALL support key-based authentication via --key flag
5. WHERE strict host key checking is enabled, THE CDP_Walker SHALL validate SSH host keys
6. WHEN a test_creds.ini file exists, THE CDP_Walker SHALL use credentials from that file instead of prompting
7. THE CDP_Walker SHALL support test_creds.ini format with [credentials] section containing username and password

### Requirement 2: Network Discovery and Traversal

**User Story:** As a network administrator, I want to discover network topology starting from a seed device, so that I can map the connected infrastructure.

#### Acceptance Criteria

1. WHEN provided with a seed device, THE CDP_Walker SHALL connect via SSH and collect CDP neighbor information
2. THE CDP_Walker SHALL perform breadth-first traversal of discovered neighbors up to the specified hop limit
3. THE CDP_Walker SHALL maintain a visited device set to prevent loops and duplicate connections
4. WHEN a device is unreachable or authentication fails, THE CDP_Walker SHALL continue with remaining devices and log warnings
5. THE CDP_Walker SHALL respect the maximum depth parameter to limit traversal scope
6. THE CDP_Walker SHALL use concurrent connections with configurable thread pool size

### Requirement 3: CDP Data Collection

**User Story:** As a network administrator, I want to collect comprehensive CDP neighbor information, so that I can understand device connectivity and attributes.

#### Acceptance Criteria

1. THE CDP_Walker SHALL execute "show cdp neighbors detail" command on each discovered device
2. THE CDP_Parser SHALL extract local device name, local interface, neighbor device ID, neighbor IP address, neighbor platform, neighbor interface, capabilities, and holdtime from CDP output
3. WHEN multiple IP addresses are present, THE CDP_Parser SHALL prefer IPv4 addresses for neighbor connectivity
4. WHEN no IP address is available in CDP output, THE CDP_Parser SHALL attempt "show cdp entry *" command
5. THE CDP_Parser SHALL handle both IOS/IOS-XE and NX-OS CDP output format variations
6. THE CDP_Parser SHALL normalize interface names for consistency across device types

### Requirement 4: Platform Detection and Support

**User Story:** As a network administrator, I want the tool to work with different Cisco platforms, so that I can discover mixed-vendor network topologies.

#### Acceptance Criteria

1. THE CDP_Walker SHALL support Cisco IOS, IOS-XE, and NX-OS platforms
2. WHEN platform is not specified, THE CDP_Walker SHALL auto-detect platform using "show version" command
3. THE CDP_Walker SHALL use appropriate netmiko device types for each platform (cisco_ios, cisco_xe, cisco_nxos)
4. THE CDP_Walker SHALL handle platform-specific CDP command variations and output formats

### Requirement 5: Excel Report Generation

**User Story:** As a network administrator, I want network topology exported to Excel format, so that I can analyze and share the discovered information.

#### Acceptance Criteria

1. THE Excel_Exporter SHALL create .xlsx files with filename format "cdp_walk_<SEED>_<YYYYMMDD_HHMM>.xlsx"
2. THE Excel_Exporter SHALL create a "Consolidated" sheet containing all discovered links with columns: Local Device, Local Interface, Neighbor Device ID, Neighbor IP Address, Neighbor Platform, Neighbor Interface, Capabilities, Holdtime, Depth, Collection Timestamp
3. THE Excel_Exporter SHALL create individual sheets for each discovered device using the device short name
4. THE Excel_Exporter SHALL format headers in bold, enable autofilter, and auto-adjust column widths
5. THE Excel_Exporter SHALL include depth information (0 for seed device) and collection timestamps for each entry
6. WHEN no output directory is specified, THE Excel_Exporter SHALL default to placing output files in ".\reports" directory
7. THE Excel_Exporter SHALL create the output directory if it does not exist

### Requirement 6: Configuration Management

**User Story:** As a network administrator, I want to save and reuse connection parameters, so that I can efficiently run repeated discoveries.

#### Acceptance Criteria

1. THE CDP_Walker SHALL support INI configuration files for storing default parameters
2. WHEN configuration file does not exist, THE CDP_Walker SHALL create it with current options
3. THE CDP_Walker SHALL allow CLI flags to override configuration file values
4. WHEN required options are missing, THE CDP_Walker SHALL prompt user and update the configuration file
5. THE CDP_Walker SHALL store all configurable options except credentials in the INI file

### Requirement 7: Command Line Interface

**User Story:** As a network administrator, I want flexible command-line options, so that I can customize discovery behavior for different scenarios.

#### Acceptance Criteria

1. THE CDP_Walker SHALL require --seed-host parameter for the starting device
2. THE CDP_Walker SHALL support optional --seed-platform parameter with values ios, iosxe, or nxos
3. THE CDP_Walker SHALL support --max-depth parameter with default value 1
4. THE CDP_Walker SHALL support --concurrency parameter with default value 10
5. THE CDP_Walker SHALL support --out parameter for specifying output file path
6. THE CDP_Walker SHALL support --output-dir parameter for specifying output directory with default value ".\reports"
7. THE CDP_Walker SHALL support --log-file parameter for file-based logging
8. THE CDP_Walker SHALL support --dns-lookup flag for resolving device names to IP addresses
9. THE CDP_Walker SHALL support --strict-hostkey-check flag for SSH host key validation

### Requirement 8: Logging and Error Handling

**User Story:** As a network administrator, I want comprehensive logging and error handling, so that I can troubleshoot discovery issues and monitor progress.

#### Acceptance Criteria

1. THE CDP_Walker SHALL log INFO level messages to console for connection status and discovery progress
2. THE CDP_Walker SHALL support optional file-based logging without exposing credentials
3. WHEN device authentication or connection fails, THE CDP_Walker SHALL log warnings and continue with remaining devices
4. WHEN all devices fail to connect, THE CDP_Walker SHALL exit with non-zero status code
5. THE CDP_Walker SHALL include error status information in Excel output for failed devices

### Requirement 9: Performance and Scalability

**User Story:** As a network administrator, I want the tool to handle large networks efficiently, so that I can discover enterprise-scale topologies.

#### Acceptance Criteria

1. THE CDP_Walker SHALL support concurrent device connections using ThreadPoolExecutor
2. THE CDP_Walker SHALL handle at least 3000 devices without crashing
3. THE CDP_Walker SHALL respect concurrency limits to avoid overwhelming network devices
4. THE CDP_Walker SHALL maintain efficient memory usage during large network traversals

### Requirement 10: Windows Platform Compatibility

**User Story:** As a network administrator using Windows workstations, I want a native Windows solution, so that I can run the tool without additional virtualization or subsystems.

#### Acceptance Criteria

1. THE CDP_Walker SHALL run natively on Windows 10/11 without requiring WSL or Docker
2. THE CDP_Walker SHALL use Python 3.11+ with netmiko and openpyxl libraries
3. THE CDP_Walker SHALL provide requirements.txt for dependency management
4. THE CDP_Walker SHALL optionally support building to Windows executable using PyInstaller
5. THE CDP_Walker SHALL follow Windows filename conventions with YYYYMMDD-HH-MM format

### Requirement 11: Network Diagram Generation

**User Story:** As a network administrator, I want to generate professional network topology diagrams, so that I can visualize and document network architecture for presentations and documentation.

#### Acceptance Criteria

1. THE Visio_Exporter SHALL optionally generate network topology diagrams in Microsoft Visio format (.vsdx)
2. WHEN --generate-visio flag is provided, THE CDP_Walker SHALL create Visio diagrams in addition to Excel reports
3. WHEN generate_visio option is enabled in configuration, THE CDP_Walker SHALL create Visio diagrams by default
4. THE Visio_Exporter SHALL represent each discovered device as a network node with appropriate device type icons
5. THE Visio_Exporter SHALL infer device types from device names and platforms (router, switch, firewall, access point)
6. THE Visio_Exporter SHALL represent each CDP adjacency as a labeled connection between device nodes
7. WHEN multiple CDP entries exist between the same two devices, THE Visio_Exporter SHALL consolidate them into a single connection with interface labels
8. THE Visio_Exporter SHALL organize diagram layout following network hierarchy conventions (core → distribution → access)
9. THE Visio_Exporter SHALL use consistent spacing, clean alignment, and readable device labels
10. THE Visio_Exporter SHALL remove domain suffixes (.default, .local, .company.com) from device names for diagram clarity
11. THE Visio_Exporter SHALL create output files with filename format "cdp_topology_<SEED>_<YYYYMMDD_HHMM>.vsdx"
12. THE Visio_Exporter SHALL place Visio files in the same output directory as Excel reports