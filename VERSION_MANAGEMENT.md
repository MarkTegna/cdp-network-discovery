# Version Management System

## Overview

The CDP Network Discovery Tool includes a comprehensive version management system that tracks version numbers, build numbers, and compilation dates across all modules. This system follows semantic versioning (MAJOR.MINOR.PATCH) and automatically increments build numbers during the build process.

## Version Information

All version information is centralized in the `cdp_walker/version.py` module, which provides:

- **Version Number**: Semantic versioning (MAJOR.MINOR.PATCH)
- **Author Information**: Mark Oldham
- **Compile Date**: Date when the version was last updated
- **Build Number**: Automatically incremented for each build
- **Build Date**: Timestamp of the last build increment

## Files and Components

### Core Version Module
- `cdp_walker/version.py` - Central version management module

### Version Management Scripts
- `increment_build.py` - Increments build number automatically
- `update_version.py` - Updates major, minor, or patch version numbers

### Updated Modules
All modules now import and use centralized version information:
- `cdp_walker/__init__.py` - Package version exports
- `cdp_walk.py` - Main entry point with version display
- `cdp_walker/cli/cli_parser.py` - CLI with --version argument
- `cdp_walker/config/config_manager.py` - Configuration management
- `cdp_walker/auth/auth_manager.py` - Authentication management
- `cdp_walker/network/network_walker.py` - Network traversal
- `cdp_walker/network/ssh_manager.py` - SSH connection management
- `cdp_walker/parser/cdp_parser.py` - CDP output parsing
- `cdp_walker/export/excel_exporter.py` - Excel export functionality
- `cdp_walker/logging_config.py` - Logging configuration

### Build Integration
- `build_exe.bat` - Updated to increment build number before compilation

## Usage

### Display Current Version
```bash
# Show version in application
python cdp_walk.py --version

# Show detailed version information
python update_version.py --show

# Show version from Python
python -c "from cdp_walker.version import print_version_info; print_version_info()"
```

### Increment Build Number
```bash
# Increment build number (done automatically during build)
python increment_build.py
```

### Update Version Numbers
```bash
# Update major version (e.g., 1.0.0 -> 2.0.0)
python update_version.py --major 2

# Update minor version (e.g., 1.0.0 -> 1.1.0)
python update_version.py --minor 1

# Update patch version (e.g., 1.0.0 -> 1.0.1)
python update_version.py --patch 1

# Update multiple components
python update_version.py --major 2 --minor 0 --patch 0
```

## Version Management Workflow

### For Regular Builds
1. Run `build_exe.bat` - automatically increments build number
2. Build number is incremented before PyInstaller compilation
3. Executable includes current version information

### For Version Releases
1. Update version using `update_version.py`
2. Commit version changes to version control
3. Run build process to create release executable
4. Tag release in version control system

### For GitHub Releases
According to project standards:
- Increment first or second digit → Update GitHub repository
- Third digit increments automatically with each build
- Use 3-dotted digit version numbers (MAJOR.MINOR.PATCH)

## Version Display

The application displays version information:
- At startup in console logs
- Via `--version` command-line argument
- In help text and documentation
- In error messages and debug output

## API Reference

### Functions Available

```python
from cdp_walker.version import (
    get_version,           # Returns version string
    get_full_version,      # Returns version with build number
    get_version_info,      # Returns complete version dictionary
    increment_build_number, # Increments build number
    update_version,        # Updates version components
    print_version_info     # Prints formatted version info
)
```

### Version Information Dictionary
```python
{
    "version": "1.0.0",
    "author": "Mark Oldham", 
    "compile_date": "2026-01-01",
    "build_number": 2,
    "build_date": "2026-01-01 17:38:08",
    "full_version": "1.0.0.2"
}
```

## Integration with Build Process

The version management system is integrated into the build process:

1. **Pre-build**: `increment_build.py` increments build number
2. **Build**: PyInstaller creates executable with current version
3. **Post-build**: Version information is embedded in executable
4. **Distribution**: Version appears in filename and metadata

## Benefits

- **Centralized Management**: Single source of truth for version information
- **Automatic Incrementing**: Build numbers increment automatically
- **Consistent Display**: Version appears consistently across all modules
- **Build Integration**: Seamless integration with build and release process
- **Traceability**: Clear tracking of builds and releases
- **Standards Compliance**: Follows project standards for version control

## Maintenance

To maintain the version management system:

1. Keep `cdp_walker/version.py` as the single source of truth
2. Use provided scripts for version updates
3. Ensure all new modules import version information
4. Update build scripts when changing version workflow
5. Document version changes in release notes