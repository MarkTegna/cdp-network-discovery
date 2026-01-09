# CDP Network Discovery Tool - Technical Architecture

## Overview

The CDP Network Discovery Tool is a Python-based application that performs automated network topology discovery using Cisco Discovery Protocol (CDP). It uses breadth-first traversal to map network connections, collect device inventory, and generate comprehensive reports.

**Author**: Mark Oldham  
**Version**: 2.2.1  
**Platform**: Windows  
**Language**: Python 3.11+

## Architecture Principles

### Design Philosophy
- **Safety First**: Robust error handling and graceful degradation
- **Modularity**: Clear separation of concerns with well-defined interfaces
- **Configurability**: Extensive configuration options via INI files
- **Security**: Credentials never stored in configuration files
- **Observability**: Comprehensive logging and error tracking

### Key Architectural Decisions
1. **Breadth-First Discovery**: Ensures systematic network traversal
2. **Concurrent Processing**: Parallel SSH connections for performance
3. **Loop Prevention**: Visited device tracking prevents infinite loops
4. **Graceful Degradation**: Continues discovery even when individual devices fail
5. **Structured Logging**: Enhanced debugging and monitoring capabilities

## System Components

### Core Modules

#### 1. Network Walker (`cdp_walker/network/`)
**Purpose**: Core discovery engine and network traversal logic

**Key Classes**:
- `NetworkWalker`: Main discovery orchestrator
- `NetworkLink`: Represents discovered network connections
- `DeviceInfo`: Device information for traversal
- `DeviceInventory`: Comprehensive device inventory data

**Responsibilities**:
- Breadth-first network traversal
- Concurrent SSH connection management
- Loop detection and prevention
- Device inventory collection
- VTP version discovery

#### 2. Configuration Management (`cdp_walker/config/`)
**Purpose**: INI-based configuration handling with validation

**Key Classes**:
- `ConfigManager`: Configuration loading, validation, and migration
- `ConfigValidationError`: Configuration validation exceptions
- `ConfigMigrationError`: Configuration migration exceptions

**Features**:
- Schema-based validation
- Automatic configuration migration
- Sample configuration generation
- Default value management

#### 3. Authentication (`cdp_walker/auth/`)
**Purpose**: Secure credential management and SSH authentication

**Key Classes**:
- `AuthManager`: Credential handling and SSH authentication

**Security Features**:
- No credential storage in configuration files
- Interactive credential prompting
- SSH key-based authentication support
- Credential filtering in logs

#### 4. Parsing (`cdp_walker/parser/`)
**Purpose**: CDP output parsing and data extraction

**Key Classes**:
- `CDPParser`: Parses CDP neighbor information
- `CDPNeighbor`: Represents parsed CDP neighbor data

**Capabilities**:
- Multi-platform CDP output parsing
- Robust regex-based extraction
- Error handling for malformed output

#### 5. Export (`cdp_walker/export/`)
**Purpose**: Report generation and data export

**Key Classes**:
- `ExcelExporter`: Excel report generation
- `VisioExporter`: Visio diagram generation (optional)

**Output Formats**:
- Excel workbooks with multiple sheets
- Visio network diagrams
- Structured data export

#### 6. CLI Interface (`cdp_walker/cli/`)
**Purpose**: Command-line interface and argument parsing

**Key Classes**:
- `CLIParser`: Command-line argument processing

**Features**:
- Comprehensive argument validation
- Help system integration
- Configuration override support

#### 7. Utilities (`cdp_walker/utils/`)
**Purpose**: Shared utility functions

**Key Classes**:
- `ExclusionChecker`: Device and IP exclusion logic

### Supporting Infrastructure

#### Logging System (`cdp_walker/logging_config.py`)
**Features**:
- Structured logging with JSON support
- Credential filtering for security
- Error tracking and categorization
- Performance metrics logging
- Configurable log levels and outputs

#### Version Management (`cdp_walker/version.py`)
**Features**:
- Semantic versioning (MAJOR.MINOR.PATCH)
- Automatic version increment for builds
- Build metadata tracking
- Version validation

## Data Flow Architecture

### Discovery Process Flow

```
1. Configuration Loading
   ├── Load INI configuration
   ├── Validate configuration schema
   ├── Apply command-line overrides
   └── Initialize logging

2. Authentication Setup
   ├── Prompt for credentials (if needed)
   ├── Set up SSH authentication
   └── Configure credential filtering

3. Network Discovery
   ├── Initialize seed device
   ├── Create device queue (breadth-first)
   ├── Process devices concurrently
   │   ├── SSH connection establishment
   │   ├── CDP neighbor discovery
   │   ├── Device inventory collection
   │   └── VTP version collection
   ├── Update visited device tracking
   └── Add new neighbors to queue

4. Data Processing
   ├── Aggregate discovery results
   ├── Apply exclusion filters
   ├── Validate data integrity
   └── Prepare for export

5. Report Generation
   ├── Generate Excel reports
   ├── Create Visio diagrams (optional)
   ├── Save to configured output directory
   └── Log completion statistics
```

### Error Handling Flow

```
1. Error Detection
   ├── SSH connection failures
   ├── Authentication failures
   ├── Command execution timeouts
   ├── Parsing errors
   └── Configuration validation errors

2. Error Classification
   ├── Recoverable errors (continue discovery)
   ├── Device-specific errors (skip device)
   ├── Critical errors (abort discovery)
   └── Configuration errors (fail fast)

3. Error Response
   ├── Log error with context
   ├── Track error statistics
   ├── Apply retry logic (if applicable)
   ├── Update device status
   └── Continue or abort based on severity

4. Error Reporting
   ├── Include error summary in reports
   ├── Log error statistics
   └── Provide troubleshooting guidance
```

## Configuration Architecture

### Configuration Hierarchy
1. **Default Values**: Built-in schema defaults
2. **Configuration File**: INI file settings
3. **Command Line**: Runtime overrides
4. **Environment Variables**: System-level settings (future)

### Configuration Sections

#### Connection Settings
- SSH connection parameters
- Timeout configurations
- Concurrency limits
- Host key checking

#### Discovery Settings
- Traversal depth limits
- Platform filtering
- Inventory collection options
- VTP version collection

#### Output Settings
- Report generation options
- File paths and directories
- Logging configuration
- Export formats

#### Exclusion Settings
- Hostname patterns
- IP range exclusions
- Platform exclusions
- Capability exclusions

## Security Architecture

### Credential Security
- **No Storage**: Credentials never stored in files
- **Runtime Only**: Credentials exist only in memory during execution
- **Log Filtering**: Automatic credential filtering in all log output
- **Secure Prompting**: Interactive credential collection

### Network Security
- **SSH Only**: All network communication via SSH
- **Host Key Validation**: Configurable SSH host key checking
- **Connection Limits**: Configurable concurrent connection limits
- **Timeout Protection**: Connection and command timeouts

### Data Security
- **Local Processing**: All data processing occurs locally
- **No External Dependencies**: No external API calls or data transmission
- **Secure Defaults**: Conservative default configurations
- **Audit Trail**: Comprehensive logging for security auditing

## Performance Architecture

### Concurrency Model
- **Thread Pool**: Configurable thread pool for SSH connections
- **Breadth-First**: Optimal traversal order for network discovery
- **Connection Reuse**: SSH connection pooling where possible
- **Resource Limits**: Configurable limits to prevent resource exhaustion

### Memory Management
- **Streaming Processing**: Process devices as discovered
- **Garbage Collection**: Explicit cleanup of SSH connections
- **Memory Monitoring**: Track memory usage during discovery
- **Data Structures**: Efficient data structures for large networks

### Scalability Considerations
- **Horizontal Scaling**: Multiple discovery instances for large networks
- **Depth Limiting**: Configurable depth limits for performance
- **Exclusion Filtering**: Early filtering to reduce processing load
- **Progress Reporting**: Real-time progress updates for long-running discoveries

## Extensibility Architecture

### Plugin Architecture (Future)
- **Discovery Plugins**: Support for additional discovery protocols
- **Export Plugins**: Additional export formats
- **Authentication Plugins**: Alternative authentication methods
- **Validation Plugins**: Custom validation rules

### Configuration Extensions
- **Custom Sections**: Support for plugin-specific configuration
- **Schema Extensions**: Extensible configuration validation
- **Migration Framework**: Automatic configuration migration
- **Environment Integration**: Environment-specific configurations

## Deployment Architecture

### Build System
- **PyInstaller**: Single executable generation
- **Dependency Bundling**: All dependencies included
- **Version Management**: Automatic version increment
- **Distribution Packaging**: ZIP distribution with documentation

### Installation Options
- **Portable**: No installation required, run from any directory
- **System Integration**: Optional system PATH integration
- **Configuration Management**: Centralized or distributed configuration
- **Update Mechanism**: Manual update process with version checking

## Monitoring and Observability

### Logging Framework
- **Structured Logging**: JSON-formatted logs for analysis
- **Log Levels**: Configurable verbosity levels
- **Log Rotation**: Automatic log file management
- **Error Aggregation**: Error tracking and categorization

### Metrics Collection
- **Performance Metrics**: Operation timing and throughput
- **Error Metrics**: Error rates and categories
- **Discovery Metrics**: Network size and topology statistics
- **Resource Metrics**: Memory and CPU usage tracking

### Health Monitoring
- **Configuration Validation**: Startup configuration checks
- **Dependency Verification**: Required component availability
- **Network Connectivity**: Basic connectivity validation
- **Resource Availability**: System resource checks

## Quality Assurance

### Testing Strategy
- **Unit Tests**: Individual component testing
- **Integration Tests**: End-to-end workflow testing
- **Property-Based Tests**: Randomized input validation
- **Performance Tests**: Scalability and performance validation

### Code Quality
- **Static Analysis**: Automated code quality checks
- **Type Hints**: Comprehensive type annotations
- **Documentation**: Inline and external documentation
- **Code Reviews**: Systematic code review process

### Reliability Features
- **Error Recovery**: Graceful error handling and recovery
- **Data Validation**: Input and output data validation
- **Rollback Capability**: Configuration and deployment rollback
- **Monitoring Integration**: Health check and alerting support

---

This architecture document provides a comprehensive overview of the CDP Network Discovery Tool's technical design. For implementation details, see the individual module documentation and source code comments.