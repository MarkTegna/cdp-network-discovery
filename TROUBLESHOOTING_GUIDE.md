# CDP Network Discovery Tool - Troubleshooting Guide

## Common Issues and Solutions

### Authentication Issues

#### Issue: "Authentication failed" errors
**Symptoms**:
- SSH connection failures
- "Permission denied" messages
- Credential prompts not working

**Solutions**:
1. **Verify Credentials**:
   ```bash
   # Test SSH connection manually
   ssh username@device_ip
   ```

2. **Check SSH Configuration**:
   - Ensure SSH is enabled on target devices
   - Verify SSH version compatibility
   - Check if key-based authentication is required

3. **Configuration Options**:
   ```ini
   [connection]
   strict_hostkey_check = false  # For new devices
   connection_timeout = 60       # Increase timeout
   ```

4. **Debug Authentication**:
   ```bash
   cdp_walk.exe --debug --seed-host 192.168.1.1
   ```

#### Issue: "Host key verification failed"
**Symptoms**:
- SSH host key warnings
- Connection refused due to host key mismatch

**Solutions**:
1. **Disable Host Key Checking** (for discovery environments):
   ```ini
   [connection]
   strict_hostkey_check = false
   ```

2. **Add Host Keys Manually**:
   ```bash
   ssh-keyscan device_ip >> ~/.ssh/known_hosts
   ```

3. **Clear Known Hosts** (if keys changed):
   ```bash
   ssh-keygen -R device_ip
   ```

### Network Discovery Issues

#### Issue: Discovery stops after seed device
**Symptoms**:
- Only seed device discovered
- No neighbor devices found
- Empty network topology

**Solutions**:
1. **Check CDP Status**:
   ```bash
   # On Cisco devices
   show cdp
   show cdp neighbors
   ```

2. **Verify Platform Support**:
   - Ensure devices support CDP
   - Check if CDP is enabled globally and on interfaces

3. **Review Exclusion Filters**:
   ```ini
   [exclusions]
   exclude_platforms = # Remove overly broad exclusions
   exclude_capabilities = # Check capability filters
   ```

4. **Increase Discovery Depth**:
   ```ini
   [connection]
   max_depth = 2  # Increase from default
   ```

#### Issue: "Connection timeout" errors
**Symptoms**:
- Devices timing out during discovery
- Slow discovery performance
- Incomplete device inventory

**Solutions**:
1. **Increase Timeouts**:
   ```ini
   [connection]
   connection_timeout = 60  # SSH connection timeout
   command_timeout = 120    # Command execution timeout
   ```

2. **Reduce Concurrency**:
   ```ini
   [connection]
   concurrency = 5  # Reduce from default 10
   ```

3. **Network Connectivity Check**:
   ```bash
   ping device_ip
   telnet device_ip 22
   ```

#### Issue: Devices excluded unexpectedly
**Symptoms**:
- Expected devices not discovered
- Discovery stops at certain device types
- Missing network segments

**Solutions**:
1. **Review Exclusion Patterns**:
   ```ini
   [exclusions]
   exclude_hostnames = LUMT*, LUMV*  # Check patterns
   exclude_ip_ranges = 10.70.0.0/16  # Verify IP ranges
   ```

2. **Check Platform Exclusions**:
   ```ini
   [exclusions]
   exclude_platforms = # Remove platforms you want to discover
   ```

3. **Debug Exclusion Logic**:
   - Enable debug logging to see exclusion decisions
   - Check device capabilities against exclusion filters

### Performance Issues

#### Issue: Slow discovery performance
**Symptoms**:
- Discovery takes very long time
- High CPU or memory usage
- System becomes unresponsive

**Solutions**:
1. **Optimize Concurrency**:
   ```ini
   [connection]
   concurrency = 20  # Increase for faster discovery
   ```

2. **Limit Discovery Scope**:
   ```ini
   [connection]
   max_depth = 1     # Reduce depth
   
   [exclusions]
   exclude_platforms = server, printer  # Exclude non-network devices
   ```

3. **Use Exclusion Filters**:
   ```ini
   [exclusions]
   exclude_ip_ranges = 10.100.0.0/16  # Exclude large subnets
   exclude_hostnames = *-server-*      # Exclude server patterns
   ```

#### Issue: Memory usage grows during discovery
**Symptoms**:
- Increasing memory consumption
- System slowdown over time
- Out of memory errors

**Solutions**:
1. **Reduce Discovery Scope**:
   - Limit max_depth
   - Use more restrictive exclusion filters
   - Discover network segments separately

2. **Monitor Resource Usage**:
   ```bash
   # Check memory usage during discovery
   tasklist /fi "imagename eq cdp_walk.exe"
   ```

3. **Restart for Large Networks**:
   - Break large discoveries into smaller segments
   - Restart application between segments

### Configuration Issues

#### Issue: Configuration file not found
**Symptoms**:
- "Configuration file not found" warnings
- Using default settings unexpectedly
- Configuration changes not taking effect

**Solutions**:
1. **Create Configuration File**:
   ```bash
   cdp_walk.exe --create-sample-config
   cp cdp_walker_sample.ini cdp_walker.ini
   ```

2. **Specify Configuration Path**:
   ```bash
   cdp_walk.exe --config my_config.ini
   ```

3. **Check File Permissions**:
   - Ensure configuration file is readable
   - Verify file is in correct directory

#### Issue: Configuration validation errors
**Symptoms**:
- Configuration validation warnings
- Invalid parameter values
- Application using defaults instead of configured values

**Solutions**:
1. **Check Configuration Syntax**:
   ```ini
   # Ensure proper INI format
   [section]
   key = value
   ```

2. **Validate Parameter Ranges**:
   ```ini
   [connection]
   max_depth = 5      # Must be 0-10
   concurrency = 25   # Must be 1-50
   ```

3. **Use Sample Configuration**:
   ```bash
   cdp_walk.exe --create-sample-config
   # Copy and modify sample configuration
   ```

### Output and Reporting Issues

#### Issue: Excel file not generated
**Symptoms**:
- No Excel output file created
- "Failed to create Excel file" errors
- Empty or corrupted Excel files

**Solutions**:
1. **Check Output Directory**:
   ```ini
   [output]
   output_dir = ./reports  # Ensure directory exists
   ```

2. **Verify File Permissions**:
   - Ensure write permissions to output directory
   - Check if file is already open in Excel

3. **Check Disk Space**:
   - Ensure sufficient disk space for output files
   - Large discoveries can create large Excel files

#### Issue: Missing data in reports
**Symptoms**:
- Incomplete device inventory
- Missing network links
- Empty data fields

**Solutions**:
1. **Check Discovery Success**:
   - Review discovery logs for errors
   - Verify devices were successfully accessed

2. **Enable Inventory Collection**:
   ```ini
   [discovery]
   collect_inventory = true
   collect_vtp_version = true
   ```

3. **Review Command Output**:
   - Check if devices support required commands
   - Verify command output parsing

### Logging and Debugging Issues

#### Issue: No log output or insufficient logging
**Symptoms**:
- Missing log files
- No debug information
- Cannot troubleshoot issues

**Solutions**:
1. **Enable File Logging**:
   ```ini
   [output]
   log_file = discovery.log
   
   [logging]
   console_level = INFO
   file_level = DEBUG
   ```

2. **Increase Logging Verbosity**:
   ```bash
   cdp_walk.exe --debug --seed-host 192.168.1.1
   ```

3. **Check Log File Location**:
   ```ini
   [output]
   output_dir = ./reports  # Log files created here
   ```

#### Issue: Credentials appearing in logs
**Symptoms**:
- Passwords visible in log files
- Security concerns with log content

**Solutions**:
1. **Verify Credential Filtering**:
   - Credential filtering is automatic
   - Check for "[CREDENTIAL FILTERED]" messages

2. **Review Log Configuration**:
   - Ensure proper logging setup
   - Check for custom logging modifications

3. **Secure Log Files**:
   - Restrict log file permissions
   - Store logs in secure location

## Diagnostic Commands

### Network Connectivity Testing
```bash
# Test basic connectivity
ping device_ip

# Test SSH connectivity
telnet device_ip 22

# Test SSH authentication
ssh -v username@device_ip

# Check CDP on device
ssh username@device_ip "show cdp neighbors"
```

### Application Diagnostics
```bash
# Run with debug logging
cdp_walk.exe --debug --seed-host 192.168.1.1

# Test configuration
cdp_walk.exe --validate-config

# Create sample configuration
cdp_walk.exe --create-sample-config

# Check version information
cdp_walk.exe --version
```

### System Diagnostics
```bash
# Check system resources
tasklist /fi "imagename eq cdp_walk.exe"

# Monitor network connections
netstat -an | findstr :22

# Check disk space
dir /s reports\
```

## Log Analysis

### Common Log Messages

#### Success Messages
```
INFO - Network discovery completed successfully
INFO - Discovered X devices and Y links
INFO - Excel report generated: path/to/file.xlsx
```

#### Warning Messages
```
WARNING - Device authentication failed: device_ip
WARNING - Command timeout on device: device_ip
WARNING - Configuration validation errors found
```

#### Error Messages
```
ERROR - Failed to connect to seed device: device_ip
ERROR - SSH connection failed: connection_error_details
ERROR - Failed to parse CDP output: parsing_error_details
```

### Debug Log Analysis
1. **Search for Error Patterns**:
   ```bash
   findstr /i "error\|failed\|timeout" discovery.log
   ```

2. **Check Authentication Issues**:
   ```bash
   findstr /i "auth\|permission\|denied" discovery.log
   ```

3. **Review Discovery Progress**:
   ```bash
   findstr /i "discovered\|processing\|completed" discovery.log
   ```

## Performance Optimization

### For Large Networks (1000+ devices)
```ini
[connection]
max_depth = 2
concurrency = 30
connection_timeout = 45
command_timeout = 90

[exclusions]
exclude_platforms = server, printer, phone, camera
exclude_capabilities = phone, printer, server

[logging]
console_level = WARNING
file_level = INFO
```

### For Slow Networks
```ini
[connection]
max_depth = 1
concurrency = 5
connection_timeout = 120
command_timeout = 180

[output]
structured_logging = false
```

### For High-Security Environments
```ini
[connection]
strict_hostkey_check = true
connection_timeout = 30

[logging]
console_level = ERROR
file_level = WARNING
max_log_size_mb = 50
```

## Getting Help

### Log Collection for Support
1. **Enable Debug Logging**:
   ```ini
   [logging]
   console_level = DEBUG
   file_level = DEBUG
   structured_logging = true
   ```

2. **Run Discovery with Full Logging**:
   ```bash
   cdp_walk.exe --debug --seed-host device_ip
   ```

3. **Collect Relevant Files**:
   - Configuration file (cdp_walker.ini)
   - Log files from output directory
   - Error messages and screenshots

### Information to Include in Support Requests
- Application version (`cdp_walk.exe --version`)
- Operating system version
- Network environment description
- Configuration file (with credentials removed)
- Complete error messages
- Log files (with credentials filtered)
- Steps to reproduce the issue

---

This troubleshooting guide covers the most common issues encountered with the CDP Network Discovery Tool. For additional support, refer to the technical documentation and API reference.