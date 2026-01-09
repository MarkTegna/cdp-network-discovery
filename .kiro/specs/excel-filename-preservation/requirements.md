# Excel Filename Preservation - Requirements

## Problem Statement

The Excel filename generation currently uses the resolved IP address instead of the original seed device text entered by the user. When DNS lookup is enabled, the system resolves hostnames to IP addresses for network discovery, but this resolved IP address is then used in the Excel filename instead of preserving the original user input.

## User Stories

### Story 1: Preserve Original Seed Device Input in Filename
**As a** network administrator  
**I want** the Excel filename to use the original seed device text I entered (hostname or IP)  
**So that** I can easily identify my reports based on the device name I used to start discovery  

**Acceptance Criteria:**
- Excel filename uses original seed device input text, not resolved IP address
- Works correctly whether user enters hostname or IP address
- Maintains backward compatibility with existing filename format
- DNS resolution still works for network discovery functionality

### Story 2: Consistent Filename Behavior
**As a** network administrator  
**I want** consistent Excel filename behavior regardless of DNS lookup settings  
**So that** my report filenames are predictable and meaningful  

**Acceptance Criteria:**
- Filename behavior is identical whether `--dns-lookup` is enabled or disabled
- Original seed device text is preserved in all cases
- Log filename also uses original seed device text for consistency

## Technical Requirements

### Requirement 1: Separate Original and Resolved Seed Device Values
- Preserve original `args.seed_host` value for filename generation
- Use resolved IP address only for network discovery operations
- Pass original seed device text to Excel exporter

### Requirement 2: Update Excel Exporter Interface
- Excel exporter should receive original seed device text for filename
- Maintain existing filename cleaning and formatting logic
- Ensure Windows filename compatibility

### Requirement 3: Update Log Filename Generation
- Log filename should also use original seed device text
- Maintain consistency between Excel and log filenames
- Follow existing YYYYMMDD-HH-MM timestamp format

### Requirement 4: Backward Compatibility
- No changes to existing CLI arguments or configuration options
- Existing Excel export functionality remains unchanged
- No impact on network discovery logic

## Success Criteria

### Functional Success
- Excel filename contains original seed device text (hostname or IP as entered)
- Network discovery still works with DNS resolution when enabled
- Log filename matches Excel filename convention
- All existing functionality preserved

### Test Cases
1. **Hostname Input with DNS Lookup Enabled**
   - Input: `wusa-core-a`
   - Expected Excel filename: `cdp_walk_wusa-core-a_YYYYMMDD-HH-MM.xlsx`
   - Network discovery uses resolved IP address

2. **Hostname Input with DNS Lookup Disabled**
   - Input: `wusa-core-a`
   - Expected Excel filename: `cdp_walk_wusa-core-a_YYYYMMDD-HH-MM.xlsx`
   - Network discovery uses hostname directly

3. **IP Address Input**
   - Input: `192.168.1.1`
   - Expected Excel filename: `cdp_walk_192.168.1.1_YYYYMMDD-HH-MM.xlsx`
   - Network discovery uses IP address directly

4. **Special Characters in Hostname**
   - Input: `test-device.domain.com`
   - Expected Excel filename: `cdp_walk_test-device_domain_com_YYYYMMDD-HH-MM.xlsx`
   - Filename cleaning applied to original input

## Non-Functional Requirements

### Performance
- No performance impact on network discovery
- Minimal memory overhead for storing original seed device text

### Maintainability
- Clean separation between filename generation and network discovery
- Clear variable naming to distinguish original vs resolved values
- Comprehensive logging for debugging

### Compatibility
- Windows filename compatibility maintained
- Excel file format unchanged
- CLI interface unchanged

## Dependencies

### Internal Dependencies
- `cdp_walk.py` - Main entry point requiring modification
- `cdp_walker/export/excel_exporter.py` - Filename generation logic
- `cdp_walker/logging_config.py` - Log filename generation

### External Dependencies
- No new external dependencies required
- Existing Excel export libraries unchanged

## Constraints

### Technical Constraints
- Must maintain existing Excel export functionality
- Cannot break existing CLI interface
- Must preserve DNS resolution functionality for network discovery

### Business Constraints
- No impact on existing user workflows
- Maintain filename format consistency
- Preserve all existing configuration options

## Assumptions

- Users expect filenames to reflect their input, not resolved values
- DNS resolution is still required for network discovery functionality
- Existing filename cleaning logic is appropriate for original input
- Log and Excel filenames should use consistent naming convention