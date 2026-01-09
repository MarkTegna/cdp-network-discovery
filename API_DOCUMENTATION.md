# CDP Network Discovery Tool - API Documentation

## Module APIs

### cdp_walker.network.network_walker

#### NetworkWalker Class

**Purpose**: Core network discovery engine using breadth-first traversal.

```python
class NetworkWalker:
    def __init__(self, max_depth: int, concurrency: int, auth_params: dict, 
                 dns_lookup: bool = False, exclude_hostnames: str = "", 
                 exclude_ip_ranges: str = "", exclude_platforms: str = "", 
                 exclude_capabilities: str = "")
```

**Parameters**:
- `max_depth`: Maximum traversal depth (0 = seed only, 1 = seed + neighbors)
- `concurrency`: Maximum number of concurrent SSH connections (1-50)
- `auth_params`: Authentication parameters dictionary
- `dns_lookup`: Enable DNS resolution for device names
- `exclude_hostnames`: Comma-separated hostname patterns (supports wildcards)
- `exclude_ip_ranges`: Comma-separated IP ranges in CIDR notation
- `exclude_platforms`: Platform patterns to exclude from SSH discovery
- `exclude_capabilities`: Capability patterns to exclude from SSH discovery

**Methods**:

##### discover_network()
```python
def discover_network(self, seed_host: str, seed_platform: str = "") -> Tuple[List[NetworkLink], List[DeviceInventory]]
```
Performs network discovery starting from seed device.

**Parameters**:
- `seed_host`: IP address or hostname of seed device
- `seed_platform`: Optional platform hint for seed device

**Returns**:
- Tuple of (network_links, device_inventory)

**Raises**:
- `ConnectionError`: If seed device is unreachable
- `AuthenticationError`: If authentication fails
- `ValueError`: If parameters are invalid

##### get_discovery_statistics()
```python
def get_discovery_statistics(self) -> Dict[str, Any]
```
Returns discovery statistics and metrics.

**Returns**:
- Dictionary containing discovery statistics

#### Data Classes

##### NetworkLink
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
    status: str = "success"
```

##### DeviceInventory
```python
@dataclass
class DeviceInventory:
    hostname: str
    ip_address: str
    platform: str
    capabilities: str = ""
    last_reboot_time: str = ""
    reboot_reason: str = ""
    uptime: str = ""
    ios_version: str = ""
    hardware_model: str = ""
    serial_number: str = ""
    last_reload_reason: str = ""
    system_restart_time: str = ""
    software_version: str = ""
    vtp_version: str = ""
    collection_timestamp: datetime = None
    depth: int = 0
    status: str = "success"
```

### cdp_walker.config.config_manager

#### ConfigManager Class

**Purpose**: Manages INI configuration files with validation and migration.

```python
class ConfigManager:
    def __init__(self, config_path: str = "cdp_walker.ini")
```

**Methods**:

##### load_config()
```python
def load_config(self) -> Dict[str, Any]
```
Loads and validates configuration from INI file.

**Returns**:
- Dictionary containing all configuration options

**Raises**:
- `ConfigValidationError`: If configuration validation fails

##### save_config()
```python
def save_config(self, options: Dict[str, Any]) -> None
```
Saves configuration options to INI file.

**Parameters**:
- `options`: Dictionary of configuration options

##### validate_config()
```python
def validate_config(self, config_dict: Dict[str, Any]) -> List[str]
```
Validates configuration against schema.

**Parameters**:
- `config_dict`: Configuration dictionary to validate

**Returns**:
- List of validation error messages (empty if valid)

##### migrate_config()
```python
def migrate_config(self, backup: bool = True) -> bool
```
Migrates configuration file to current version.

**Parameters**:
- `backup`: Whether to create backup of original file

**Returns**:
- True if migration was performed, False if not needed

**Raises**:
- `ConfigMigrationError`: If migration fails

##### create_sample_config()
```python
def create_sample_config(self, sample_path: str = "cdp_walker_sample.ini") -> None
```
Creates sample configuration file with all options and comments.

**Parameters**:
- `sample_path`: Path for the sample configuration file

### cdp_walker.auth.auth_manager

#### AuthManager Class

**Purpose**: Handles secure credential management and SSH authentication.

```python
class AuthManager:
    def __init__(self)
```

**Methods**:

##### get_credentials()
```python
def get_credentials(self, username: str = None, password: str = None, 
                   interactive: bool = True) -> Dict[str, str]
```
Gets authentication credentials securely.

**Parameters**:
- `username`: Optional username (prompts if not provided)
- `password`: Optional password (prompts if not provided)
- `interactive`: Whether to prompt interactively

**Returns**:
- Dictionary containing authentication parameters

##### validate_credentials()
```python
def validate_credentials(self, auth_params: Dict[str, str]) -> bool
```
Validates authentication parameters.

**Parameters**:
- `auth_params`: Authentication parameters dictionary

**Returns**:
- True if credentials are valid

### cdp_walker.parser.cdp_parser

#### CDPParser Class

**Purpose**: Parses CDP neighbor information from device output.

```python
class CDPParser:
    def __init__(self)
```

**Methods**:

##### parse_cdp_neighbors()
```python
def parse_cdp_neighbors(self, cdp_output: str, source_device: str) -> List[CDPNeighbor]
```
Parses CDP neighbor information from command output.

**Parameters**:
- `cdp_output`: Raw CDP command output
- `source_device`: Source device identifier

**Returns**:
- List of CDPNeighbor objects

##### parse_device_inventory()
```python
def parse_device_inventory(self, show_version_output: str, hostname: str, 
                          ip_address: str) -> DeviceInventory
```
Parses device inventory from show version output.

**Parameters**:
- `show_version_output`: Raw show version command output
- `hostname`: Device hostname
- `ip_address`: Device IP address

**Returns**:
- DeviceInventory object

#### CDPNeighbor Class

```python
@dataclass
class CDPNeighbor:
    device_id: str
    local_interface: str
    holdtime: int
    capability: str
    platform: str
    port_id: str
    ip_address: str = ""
```

### cdp_walker.export.excel_exporter

#### ExcelExporter Class

**Purpose**: Generates Excel reports from discovery data.

```python
class ExcelExporter:
    def __init__(self, output_dir: str = "./reports")
```

**Methods**:

##### export_to_excel()
```python
def export_to_excel(self, network_links: List[NetworkLink], 
                   device_inventory: List[DeviceInventory], 
                   seed_device: str, discovery_stats: Dict[str, Any] = None) -> str
```
Exports discovery data to Excel workbook.

**Parameters**:
- `network_links`: List of discovered network links
- `device_inventory`: List of device inventory data
- `seed_device`: Seed device identifier
- `discovery_stats`: Optional discovery statistics

**Returns**:
- Path to generated Excel file

### cdp_walker.logging_config

#### Logging Functions

##### setup_logging()
```python
def setup_logging(console_level: str = "INFO", log_file: Optional[str] = None, 
                 structured_logging: bool = False) -> None
```
Sets up enhanced logging configuration.

**Parameters**:
- `console_level`: Console logging level (DEBUG, INFO, WARNING, ERROR)
- `log_file`: Optional path to log file
- `structured_logging`: Enable structured JSON logging for files

##### log_error_with_context()
```python
def log_error_with_context(logger: logging.Logger, error_type: str, message: str, 
                          exception: Exception = None, context: Dict[str, Any] = None)
```
Logs error with enhanced context and tracking.

**Parameters**:
- `logger`: Logger instance to use
- `error_type`: Category of error for tracking
- `message`: Error message
- `exception`: Optional exception object
- `context`: Additional context information

##### log_performance_metric()
```python
def log_performance_metric(logger: logging.Logger, operation: str, duration: float, 
                          context: Dict[str, Any] = None)
```
Logs performance metrics for operations.

**Parameters**:
- `logger`: Logger instance to use
- `operation`: Name of the operation
- `duration`: Duration in seconds
- `context`: Additional context information

#### Utility Classes

##### ErrorTracker
```python
class ErrorTracker:
    def track_error(self, error_type: str, error_message: str, context: Dict[str, Any] = None)
    def get_error_summary(self) -> Dict[str, Any]
    def clear_errors(self)
```

##### CredentialFilter
```python
class CredentialFilter(logging.Filter):
    def add_credential_value(self, value: str) -> None
    def remove_credential_value(self, value: str) -> None
    def clear_credential_values(self) -> None
```

### cdp_walker.version

#### Version Functions

##### get_version()
```python
def get_version() -> str
```
Returns current version string.

##### get_version_info()
```python
def get_version_info() -> dict
```
Returns complete version information dictionary.

##### increment_patch_version()
```python
def increment_patch_version() -> str
```
Increments patch version and updates version file.

**Returns**:
- New version string after increment

##### update_version()
```python
def update_version(major: int = None, minor: int = None, patch: int = None) -> str
```
Updates version number manually.

**Parameters**:
- `major`: New major version number (optional)
- `minor`: New minor version number (optional)
- `patch`: New patch version number (optional)

**Returns**:
- New version string after update

## Exception Classes

### ConfigValidationError
```python
class ConfigValidationError(Exception):
    """Exception raised when configuration validation fails."""
```

### ConfigMigrationError
```python
class ConfigMigrationError(Exception):
    """Exception raised when configuration migration fails."""
```

## Usage Examples

### Basic Network Discovery
```python
from cdp_walker.network.network_walker import NetworkWalker
from cdp_walker.auth.auth_manager import AuthManager

# Set up authentication
auth_manager = AuthManager()
auth_params = auth_manager.get_credentials()

# Create network walker
walker = NetworkWalker(
    max_depth=2,
    concurrency=10,
    auth_params=auth_params,
    dns_lookup=True
)

# Perform discovery
links, inventory = walker.discover_network("192.168.1.1")

# Get statistics
stats = walker.get_discovery_statistics()
print(f"Discovered {len(links)} links and {len(inventory)} devices")
```

### Configuration Management
```python
from cdp_walker.config.config_manager import ConfigManager

# Load configuration
config_manager = ConfigManager("my_config.ini")
config = config_manager.load_config()

# Validate configuration
errors = config_manager.validate_config(config)
if errors:
    print("Configuration errors:", errors)

# Migrate configuration
if config_manager.migrate_config():
    print("Configuration migrated successfully")
```

### Excel Export
```python
from cdp_walker.export.excel_exporter import ExcelExporter

# Create exporter
exporter = ExcelExporter("./reports")

# Export data
excel_file = exporter.export_to_excel(
    network_links=links,
    device_inventory=inventory,
    seed_device="192.168.1.1",
    discovery_stats=stats
)

print(f"Report saved to: {excel_file}")
```

### Enhanced Logging
```python
from cdp_walker.logging_config import setup_logging, log_error_with_context
import logging

# Set up logging
setup_logging(
    console_level="INFO",
    log_file="discovery.log",
    structured_logging=True
)

logger = logging.getLogger(__name__)

# Log error with context
try:
    # Some operation
    pass
except Exception as e:
    log_error_with_context(
        logger=logger,
        error_type="connection",
        message="Failed to connect to device",
        exception=e,
        context={"device": "192.168.1.1", "attempt": 1}
    )
```

---

This API documentation provides comprehensive information about all public interfaces in the CDP Network Discovery Tool. For implementation examples, see the source code and test files.