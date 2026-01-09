"""
Device Name Validation Utilities

This module provides validation functions for device names according to
Cisco naming standards and RFC compliance.

Author: Mark Oldham
"""

import re
from typing import Optional


def validate_device_name(name: str) -> bool:
    """
    Validate device name according to Cisco standards.
    
    Validates that a device name meets Cisco hostname requirements:
    - Length: 1-63 characters (RFC compliant)
    - Character Set: Alphanumeric, hyphens, dots, underscores
    - Cannot start or end with hyphens
    - Must contain at least one alphanumeric character
    
    Args:
        name: Device name to validate
        
    Returns:
        True if valid, False otherwise
        
    Examples:
        >>> validate_device_name("switch-01")
        True
        >>> validate_device_name("device.example.com")
        True
        >>> validate_device_name("-invalid-start")
        False
        >>> validate_device_name("toolongdevicenamethatexceedssixtythreecharacterslimitforvalidation")
        False
    """
    if not name or not isinstance(name, str):
        return False
    
    # Check length (1-63 characters per RFC standards)
    if len(name) < 1 or len(name) > 63:
        return False
    
    # Cannot start or end with hyphens
    if name.startswith('-') or name.endswith('-'):
        return False
    
    # Must contain only valid characters (alphanumeric, hyphens, dots, underscores)
    if not all(c.isalnum() or c in '-._' for c in name):
        return False
    
    # Must contain at least one alphanumeric character
    if not any(c.isalnum() for c in name):
        return False
    
    return True


def validate_hostname_strict(hostname: str, fallback_ip: str = "") -> bool:
    """
    Strict hostname validation for network devices.
    
    More restrictive validation that excludes certain patterns
    that might be valid device names but not suitable hostnames.
    
    Args:
        hostname: Hostname to validate
        fallback_ip: Fallback IP address for comparison
        
    Returns:
        True if valid hostname, False otherwise
    """
    if not validate_device_name(hostname):
        return False
    
    # Must not be the same as fallback IP
    if hostname == fallback_ip:
        return False
    
    # Must not be just numbers (likely an IP fragment)
    if hostname.replace('.', '').replace('-', '').replace('_', '').isdigit():
        return False
    
    # Must not start with special characters that indicate prompts
    if hostname.startswith(('^', '#', '>', '(', ')')):
        return False
    
    return True


def validate_hostname_relaxed(hostname: str, fallback_ip: str = "") -> bool:
    """
    Relaxed hostname validation for candidate selection.
    
    Less restrictive validation used when evaluating hostname candidates
    from various sources.
    
    Args:
        hostname: Hostname to validate
        fallback_ip: Fallback IP address for comparison
        
    Returns:
        True if acceptable hostname candidate, False otherwise
    """
    if not hostname or not isinstance(hostname, str):
        return False
    
    # Must not be the same as fallback IP
    if hostname == fallback_ip:
        return False
    
    # Must not be too short
    if len(hostname) <= 1:
        return False
    
    # Must not start with special characters that indicate prompts
    if hostname.startswith(('^', '#', '>', '(', ')')):
        return False
    
    # Must contain at least some letters (not just numbers and symbols)
    if not any(c.isalpha() for c in hostname):
        return False
    
    return True


def clean_device_name(name: str) -> str:
    """
    Clean device name by removing common suffixes and formatting issues.
    
    Removes domain suffixes and cleans up formatting while preserving
    the core device name.
    
    Args:
        name: Original device name
        
    Returns:
        Cleaned device name
    """
    if not name:
        return ""
    
    cleaned_name = name.strip()
    
    # Common domain suffixes to remove for comparison
    domain_suffixes = [
        '.default',
        '.local',
        '.company.com',
        '.corp.com',
        '.internal',
        '.lan',
        '.domain.com',
        '.example.com',
        '.test.com',
        '.dev.com'
    ]
    
    # Remove domain suffixes (case-insensitive)
    for suffix in domain_suffixes:
        if cleaned_name.lower().endswith(suffix.lower()):
            cleaned_name = cleaned_name[:-len(suffix)]
            break  # Only remove one suffix
    
    return cleaned_name.strip()


def normalize_device_name(name: str) -> str:
    """
    Normalize device name for consistent comparison.
    
    Applies standard normalization while preserving the original
    case and structure of the device name.
    
    Args:
        name: Original device name
        
    Returns:
        Normalized device name
    """
    if not name:
        return ""
    
    # Remove control characters and extra whitespace
    normalized = ''.join(char for char in name if char.isprintable() and ord(char) >= 32)
    normalized = normalized.strip()
    
    # Remove common prompt artifacts
    normalized = normalized.replace('#', '').replace('>', '').replace('(config)', '')
    
    # Handle prompts with multiple parts (take the last meaningful part)
    if '(' in normalized:
        normalized = normalized.split('(')[0].strip()
    
    return normalized


def get_device_name_info(name: str) -> dict:
    """
    Get comprehensive information about a device name.
    
    Provides detailed analysis of a device name including validation
    results, characteristics, and recommendations.
    
    Args:
        name: Device name to analyze
        
    Returns:
        Dictionary containing device name analysis
    """
    if not name:
        return {
            'original': name,
            'valid': False,
            'length': 0,
            'issues': ['Empty or None'],
            'recommendations': ['Provide a valid device name']
        }
    
    info = {
        'original': name,
        'length': len(name),
        'cleaned': clean_device_name(name),
        'normalized': normalize_device_name(name),
        'valid': validate_device_name(name),
        'strict_valid': validate_hostname_strict(name),
        'relaxed_valid': validate_hostname_relaxed(name),
        'issues': [],
        'recommendations': [],
        'characteristics': {
            'has_domain': '.' in name,
            'has_hyphens': '-' in name,
            'has_underscores': '_' in name,
            'has_numbers': any(c.isdigit() for c in name),
            'has_uppercase': any(c.isupper() for c in name),
            'all_lowercase': name.islower(),
            'starts_with_letter': name[0].isalpha() if name else False,
            'ends_with_letter': name[-1].isalpha() if name else False
        }
    }
    
    # Identify issues
    if len(name) > 63:
        info['issues'].append(f'Too long ({len(name)} > 63 characters)')
        info['recommendations'].append('Shorten device name to 63 characters or less')
    
    if name.startswith('-') or name.endswith('-'):
        info['issues'].append('Cannot start or end with hyphens')
        info['recommendations'].append('Remove leading/trailing hyphens')
    
    if not any(c.isalnum() for c in name):
        info['issues'].append('Must contain at least one alphanumeric character')
        info['recommendations'].append('Include letters or numbers in device name')
    
    if not all(c.isalnum() or c in '-._' for c in name):
        invalid_chars = [c for c in name if not (c.isalnum() or c in '-._')]
        info['issues'].append(f'Contains invalid characters: {set(invalid_chars)}')
        info['recommendations'].append('Use only letters, numbers, hyphens, dots, and underscores')
    
    return info


# Validation patterns for common device name formats
DEVICE_NAME_PATTERNS = {
    'cisco_standard': re.compile(r'^[a-zA-Z][a-zA-Z0-9-]{0,62}$'),
    'fqdn': re.compile(r'^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$'),
    'simple': re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9-_]{0,62}$'),
    'descriptive': re.compile(r'^[a-zA-Z][a-zA-Z0-9-_\.]{0,62}$')
}


def validate_device_name_pattern(name: str, pattern_name: str = 'descriptive') -> bool:
    """
    Validate device name against specific naming patterns.
    
    Args:
        name: Device name to validate
        pattern_name: Pattern to validate against ('cisco_standard', 'fqdn', 'simple', 'descriptive')
        
    Returns:
        True if name matches pattern, False otherwise
    """
    if not name or pattern_name not in DEVICE_NAME_PATTERNS:
        return False
    
    pattern = DEVICE_NAME_PATTERNS[pattern_name]
    return bool(pattern.match(name))