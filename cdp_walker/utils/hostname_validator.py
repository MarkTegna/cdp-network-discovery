"""
Comprehensive Hostname Validation Utility

This module provides comprehensive hostname validation and truncation detection
for the CDP Network Discovery Tool.

Author: Mark Oldham
"""

import logging
import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class HostnameValidationResult:
    """Result of hostname validation."""
    hostname: str
    is_valid: bool
    length: int
    potential_truncation: bool
    truncation_indicators: List[str]
    validation_errors: List[str]
    recommendations: List[str]


class HostnameValidator:
    """Comprehensive hostname validator with truncation detection."""
    
    def __init__(self):
        """Initialize the hostname validator."""
        self.logger = logging.getLogger(__name__)
        
        # Common truncation patterns
        self.truncation_indicators = [
            {'pattern': r'^.{16}$', 'description': 'Exactly 16 characters - common truncation length'},
            {'pattern': r'^.{15}$', 'description': 'Exactly 15 characters - possible truncation'},
            {'pattern': r'^.{17}$', 'description': 'Exactly 17 characters - check for truncation'},
            {'pattern': r'.*-C$', 'description': 'Ends with -C - possible truncation indicator'},
            {'pattern': r'.*-$', 'description': 'Ends with hyphen - possible truncation'},
            {'pattern': r'.*_$', 'description': 'Ends with underscore - possible truncation'},
            {'pattern': r'.*\.$', 'description': 'Ends with dot - possible truncation'},
        ]
    
    def validate_hostname(self, hostname: str, source: str = "unknown") -> HostnameValidationResult:
        """Perform comprehensive hostname validation.
        
        Args:
            hostname: Hostname to validate
            source: Source of the hostname (for logging)
            
        Returns:
            HostnameValidationResult with detailed analysis
        """
        result = HostnameValidationResult(
            hostname=hostname,
            is_valid=True,
            length=len(hostname) if hostname else 0,
            potential_truncation=False,
            truncation_indicators=[],
            validation_errors=[],
            recommendations=[]
        )
        
        # Basic validation
        if not hostname:
            result.is_valid = False
            result.validation_errors.append("Hostname is empty or None")
            return result
        
        if len(hostname) <= 1:
            result.is_valid = False
            result.validation_errors.append("Hostname is too short (1 character or less)")
        
        # Check for invalid starting characters
        if hostname.startswith(('^', '#', '>', '(', ')')):
            result.is_valid = False
            result.validation_errors.append(f"Hostname starts with invalid character: '{hostname[0]}'")
        
        # Check for valid characters
        if not hostname.replace('-', '').replace('_', '').replace('.', '').isalnum():
            result.is_valid = False
            result.validation_errors.append("Hostname contains invalid characters")
        
        # Check if it's just numbers (likely IP fragment)
        if hostname.replace('.', '').isdigit():
            result.is_valid = False
            result.validation_errors.append("Hostname appears to be an IP address")
        
        # Check for truncation indicators
        for indicator in self.truncation_indicators:
            if re.match(indicator['pattern'], hostname):
                result.potential_truncation = True
                result.truncation_indicators.append(indicator['description'])
        
        # Generate recommendations
        if result.potential_truncation:
            result.recommendations.append("Investigate potential hostname truncation")
            result.recommendations.append("Check device configuration with 'show running-config | include hostname'")
            result.recommendations.append("Verify CDP neighbor information with 'show cdp neighbors detail'")
        
        if len(hostname) > 50:
            result.recommendations.append("Very long hostname - ensure Excel column width is adequate")
        
        # Log the validation result
        self.logger.info(f"Hostname validation for '{hostname}' from {source}: "
                        f"Valid={result.is_valid}, Truncation={result.potential_truncation}")
        
        if result.truncation_indicators:
            for indicator in result.truncation_indicators:
                self.logger.warning(f"Truncation indicator for '{hostname}': {indicator}")
        
        if result.validation_errors:
            for error in result.validation_errors:
                self.logger.error(f"Validation error for '{hostname}': {error}")
        
        return result
    
    def compare_hostnames(self, hostname1: str, hostname2: str, 
                         source1: str = "source1", source2: str = "source2") -> Dict[str, any]:
        """Compare two hostnames to detect potential truncation.
        
        Args:
            hostname1: First hostname
            hostname2: Second hostname
            source1: Source of first hostname
            source2: Source of second hostname
            
        Returns:
            Dictionary with comparison results
        """
        comparison = {
            'hostname1': hostname1,
            'hostname2': hostname2,
            'source1': source1,
            'source2': source2,
            'are_identical': hostname1 == hostname2,
            'length_difference': abs(len(hostname1) - len(hostname2)) if hostname1 and hostname2 else 0,
            'potential_truncation': False,
            'truncation_analysis': [],
            'recommendations': []
        }
        
        if not hostname1 or not hostname2:
            comparison['truncation_analysis'].append("One or both hostnames are empty")
            return comparison
        
        if hostname1 == hostname2:
            comparison['truncation_analysis'].append("Hostnames are identical - no truncation detected")
            return comparison
        
        # Check if one is a prefix of the other (truncation)
        if hostname1.startswith(hostname2):
            comparison['potential_truncation'] = True
            comparison['truncation_analysis'].append(f"'{hostname2}' appears to be truncated version of '{hostname1}'")
            comparison['recommendations'].append(f"Investigate why {source2} has shorter hostname")
        elif hostname2.startswith(hostname1):
            comparison['potential_truncation'] = True
            comparison['truncation_analysis'].append(f"'{hostname1}' appears to be truncated version of '{hostname2}'")
            comparison['recommendations'].append(f"Investigate why {source1} has shorter hostname")
        else:
            comparison['truncation_analysis'].append("Hostnames are different but neither is a prefix of the other")
        
        # Check length differences
        if comparison['length_difference'] > 5:
            comparison['potential_truncation'] = True
            comparison['truncation_analysis'].append(f"Significant length difference: {comparison['length_difference']} characters")
        
        self.logger.info(f"Hostname comparison: '{hostname1}' vs '{hostname2}' - "
                        f"Truncation={comparison['potential_truncation']}")
        
        return comparison
    
    def analyze_hostname_collection(self, hostnames: List[Tuple[str, str]]) -> Dict[str, any]:
        """Analyze a collection of hostnames for truncation patterns.
        
        Args:
            hostnames: List of (hostname, source) tuples
            
        Returns:
            Dictionary with collection analysis results
        """
        analysis = {
            'total_hostnames': len(hostnames),
            'unique_hostnames': len(set(h[0] for h in hostnames if h[0])),
            'length_distribution': {},
            'truncation_candidates': [],
            'validation_summary': {
                'valid': 0,
                'invalid': 0,
                'potential_truncation': 0
            },
            'recommendations': []
        }
        
        # Analyze each hostname
        for hostname, source in hostnames:
            if not hostname:
                continue
                
            # Length distribution
            length = len(hostname)
            analysis['length_distribution'][length] = analysis['length_distribution'].get(length, 0) + 1
            
            # Validate hostname
            validation = self.validate_hostname(hostname, source)
            
            if validation.is_valid:
                analysis['validation_summary']['valid'] += 1
            else:
                analysis['validation_summary']['invalid'] += 1
            
            if validation.potential_truncation:
                analysis['validation_summary']['potential_truncation'] += 1
                analysis['truncation_candidates'].append({
                    'hostname': hostname,
                    'source': source,
                    'indicators': validation.truncation_indicators
                })
        
        # Generate recommendations based on analysis
        if analysis['truncation_candidates']:
            analysis['recommendations'].append(f"Investigate {len(analysis['truncation_candidates'])} potential truncation cases")
        
        # Check for suspicious length patterns
        common_lengths = [15, 16, 17, 20]
        for length in common_lengths:
            count = analysis['length_distribution'].get(length, 0)
            if count > 1:
                analysis['recommendations'].append(f"Multiple hostnames with {length} characters - check for truncation pattern")
        
        self.logger.info(f"Hostname collection analysis: {analysis['total_hostnames']} total, "
                        f"{analysis['validation_summary']['potential_truncation']} potential truncations")
        
        return analysis


def create_hostname_validator() -> HostnameValidator:
    """Factory function to create a hostname validator.
    
    Returns:
        HostnameValidator instance
    """
    return HostnameValidator()
