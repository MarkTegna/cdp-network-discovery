# CDP Network Discovery Tool - Changelog

## Version 1.0.12 (2026-01-01)

### 🎉 New Features
- **Enhanced Non-Cisco Device Support**: The tool now intelligently handles mixed-vendor environments
  - Linux servers, Windows machines, phones, cameras, and other non-Cisco devices are properly identified
  - Non-Cisco devices appear in Excel output with complete CDP information
  - Non-Cisco devices are NOT queued for SSH connection attempts (prevents authentication failures)
  - Significantly faster discovery in mixed-vendor networks
  - Reduced log noise from failed connection attempts to non-Cisco devices

### 🔧 Technical Improvements
- Added `_is_non_cisco_device()` method to NetworkWalker for intelligent platform detection
- Enhanced `_add_neighbors_to_queue()` method with non-Cisco device filtering
- Improved logging to distinguish between Cisco devices queued for discovery and non-Cisco devices listed only
- Added comprehensive platform detection for Linux, Windows, Unix, VMware, phones, cameras, and other devices

### 📋 Supported Non-Cisco Platforms
- Linux servers and workstations
- Windows servers and workstations  
- Unix/FreeBSD/OpenBSD/NetBSD systems
- VMware virtual machines and containers
- IP phones (various vendors)
- IP cameras and security devices
- Network printers
- Generic servers and workstations

### 🐛 Bug Fixes
- Fixed build number error in executable startup
- Enhanced version management system with proper build number tracking
- Improved error handling for mixed-vendor environments

### 📖 Documentation Updates
- Updated configuration files with new feature documentation
- Enhanced README with mixed-vendor environment guidance
- Added comprehensive configuration examples for enterprise networks

---

## Version 1.0.11 (2026-01-01)

### 🔧 Bug Fixes
- Fixed fatal 'build_number' error in executable
- Enhanced version management system
- Added build number tracking and increment functionality

---

## Version 1.0.10 (2026-01-01)

### 🔧 Improvements
- Updated distribution package with comprehensive configuration files
- Enhanced documentation and configuration examples
- Improved build process and version management

---

## Previous Versions

See git history for detailed changes in earlier versions.

---

**Author:** Mark Oldham  
**Repository:** https://github.com/MarkTegna/cdp-network-discovery  
**License:** See LICENSE file