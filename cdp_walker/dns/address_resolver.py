"""Address resolution component for CDP Network Discovery Tool.

This module provides the AddressResolver class for intelligent IP address
resolution based on RFC-1918 analysis and DNS lookups.

Author: Mark Oldham
"""

import ipaddress
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from .dns_verifier import DNSVerifier
from ..logging_config import log_error_with_context, log_performance_metric


class AddressResolutionResult:
    """Container for address resolution results."""
    
    def __init__(self, hostname: str, original_ip: str):
        """Initialize address resolution result.
        
        Args:
            hostname: Device hostname
            original_ip: Original CDP-reported IP address
        """
        self.hostname = hostname
        self.original_ip = original_ip
        self.resolved_ip = original_ip  # Default to original
        self.connection_ip = original_ip  # Default to original
        self.is_rfc1918_original = False
        self.is_rfc1918_resolved = False
        self.resolution_reason = "No resolution needed"
        self.dns_lookup_performed = False
        self.dns_resolved_ips = []
        self.resolution_timestamp = datetime.now()


class AddressResolver:
    """Determines optimal IP addresses for device connections based on RFC-1918 analysis."""
    
    # RFC-1918 private address ranges
    RFC1918_NETWORKS = [
        ipaddress.IPv4Network('10.0.0.0/8'),      # Class A private
        ipaddress.IPv4Network('172.16.0.0/12'),   # Class B private
        ipaddress.IPv4Network('192.168.0.0/16'),  # Class C private
    ]
    
    # Additional private/reserved ranges for completeness
    PRIVATE_NETWORKS = RFC1918_NETWORKS + [
        ipaddress.IPv4Network('127.0.0.0/8'),     # Loopback
        ipaddress.IPv4Network('169.254.0.0/16'),  # Link-local
        ipaddress.IPv4Network('224.0.0.0/4'),     # Multicast
        ipaddress.IPv4Network('240.0.0.0/4'),     # Reserved
    ]
    
    def __init__(self, dns_verifier: Optional[DNSVerifier] = None, config: Dict[str, Any] = None):
        """Initialize address resolver.
        
        Args:
            dns_verifier: DNSVerifier instance for DNS lookups
            config: Configuration dictionary
        """
        self.dns_verifier = dns_verifier
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # Configuration options
        self.enable_dns_fallback = self.config.get('enable_dns_fallback', True)
        self.prefer_private_addresses = self.config.get('prefer_private_addresses', True)
        self.log_resolution_decisions = self.config.get('log_resolution_decisions', True)
        
        # Metrics
        self.metrics = {
            'total_resolutions': 0,
            'rfc1918_original': 0,
            'public_original': 0,
            'dns_lookups_performed': 0,
            'dns_fallback_used': 0,
            'address_changes': 0
        }
        
        self.logger.info(f"Address Resolver initialized - DNS fallback: {self.enable_dns_fallback}")
    
    def resolve_connection_address(self, hostname: str, cdp_ip: str) -> AddressResolutionResult:
        """Main address resolution logic for determining connection IP.
        
        Args:
            hostname: Device hostname from CDP
            cdp_ip: IP address reported by CDP
            
        Returns:
            AddressResolutionResult containing resolution decision and metadata
        """
        result = AddressResolutionResult(hostname, cdp_ip)
        
        try:
            # Update metrics
            self.metrics['total_resolutions'] += 1
            
            # Step 1: Determine if original IP is RFC-1918
            result.is_rfc1918_original = self._is_rfc1918_address(cdp_ip)
            
            if result.is_rfc1918_original:
                self.metrics['rfc1918_original'] += 1
                # RFC-1918 address - use it directly
                result.connection_ip = cdp_ip
                result.resolution_reason = "Original IP is RFC-1918 private address"
                
                if self.log_resolution_decisions:
                    self.logger.debug(f"Address resolution for {hostname}: Using RFC-1918 IP {cdp_ip}")
            
            else:
                self.metrics['public_original'] += 1
                # Public address - attempt DNS resolution if enabled
                if self.enable_dns_fallback and self.dns_verifier:
                    result = self._resolve_public_address(result)
                else:
                    result.connection_ip = cdp_ip
                    result.resolution_reason = "Public IP used (DNS fallback disabled)"
                    
                    if self.log_resolution_decisions:
                        self.logger.debug(f"Address resolution for {hostname}: Using public IP {cdp_ip} (DNS disabled)")
        
        except Exception as e:
            log_error_with_context(
                self.logger,
                'address_resolution',
                f"Address resolution failed for {hostname} ({cdp_ip})",
                e,
                {'hostname': hostname, 'cdp_ip': cdp_ip}
            )
            # Fallback to original IP on error
            result.connection_ip = cdp_ip
            result.resolution_reason = f"Error during resolution, using original IP: {str(e)}"
        
        return result
    
    def _resolve_public_address(self, result: AddressResolutionResult) -> AddressResolutionResult:
        """Resolve public address using DNS lookup.
        
        Args:
            result: AddressResolutionResult to update
            
        Returns:
            Updated AddressResolutionResult
        """
        hostname = result.hostname
        original_ip = result.original_ip
        
        try:
            # Perform forward DNS lookup
            self.metrics['dns_lookups_performed'] += 1
            result.dns_lookup_performed = True
            
            dns_result = self.dns_verifier.forward_lookup(hostname)
            
            if dns_result['status'] == 'PASS' and dns_result['resolved_ips']:
                result.dns_resolved_ips = dns_result['resolved_ips']
                
                # Find preferred address from DNS results
                preferred_ip = self._get_preferred_address(dns_result['resolved_ips'])
                
                if preferred_ip:
                    result.resolved_ip = preferred_ip
                    result.is_rfc1918_resolved = self._is_rfc1918_address(preferred_ip)
                    
                    if result.is_rfc1918_resolved and self.prefer_private_addresses:
                        # Use DNS-resolved private address
                        result.connection_ip = preferred_ip
                        result.resolution_reason = f"DNS resolved private IP {preferred_ip} preferred over public IP {original_ip}"
                        self.metrics['dns_fallback_used'] += 1
                        self.metrics['address_changes'] += 1
                        
                        if self.log_resolution_decisions:
                            self.logger.info(f"Address resolution for {hostname}: Using DNS-resolved private IP {preferred_ip} instead of public IP {original_ip}")
                    
                    else:
                        # DNS resolved to another public address - use original
                        result.connection_ip = original_ip
                        result.resolution_reason = f"DNS resolved to public IP {preferred_ip}, using original public IP {original_ip}"
                        
                        if self.log_resolution_decisions:
                            self.logger.debug(f"Address resolution for {hostname}: DNS resolved to public IP {preferred_ip}, keeping original {original_ip}")
                
                else:
                    # No valid IP found in DNS results
                    result.connection_ip = original_ip
                    result.resolution_reason = f"No valid IP in DNS results {dns_result['resolved_ips']}, using original IP {original_ip}"
            
            else:
                # DNS lookup failed - use original IP
                result.connection_ip = original_ip
                result.resolution_reason = f"DNS lookup failed: {dns_result.get('error_message', 'Unknown error')}, using original IP {original_ip}"
                
                if self.log_resolution_decisions:
                    self.logger.debug(f"Address resolution for {hostname}: DNS lookup failed, using original IP {original_ip}")
        
        except Exception as e:
            # Error during DNS resolution - use original IP
            result.connection_ip = original_ip
            result.resolution_reason = f"DNS resolution error: {str(e)}, using original IP {original_ip}"
            
            log_error_with_context(
                self.logger,
                'dns_resolution',
                f"DNS resolution error for {hostname}",
                e,
                {'hostname': hostname, 'original_ip': original_ip}
            )
        
        return result
    
    def _is_rfc1918_address(self, ip_address: str) -> bool:
        """Check if IP address is within RFC-1918 private ranges.
        
        Args:
            ip_address: IP address string to check
            
        Returns:
            True if address is RFC-1918 private, False otherwise
        """
        try:
            ip = ipaddress.IPv4Address(ip_address)
            
            # Check against RFC-1918 networks
            for network in self.RFC1918_NETWORKS:
                if ip in network:
                    return True
            
            return False
            
        except (ipaddress.AddressValueError, ValueError):
            # Invalid IP address format
            self.logger.warning(f"Invalid IP address format: {ip_address}")
            return False
    
    def _is_private_address(self, ip_address: str) -> bool:
        """Check if IP address is within any private/reserved ranges.
        
        Args:
            ip_address: IP address string to check
            
        Returns:
            True if address is private/reserved, False otherwise
        """
        try:
            ip = ipaddress.IPv4Address(ip_address)
            
            # Check against all private networks
            for network in self.PRIVATE_NETWORKS:
                if ip in network:
                    return True
            
            return False
            
        except (ipaddress.AddressValueError, ValueError):
            # Invalid IP address format
            self.logger.warning(f"Invalid IP address format: {ip_address}")
            return False
    
    def _get_preferred_address(self, resolved_ips: List[str]) -> Optional[str]:
        """Select best IP address from DNS resolution results.
        
        Args:
            resolved_ips: List of IP addresses from DNS lookup
            
        Returns:
            Preferred IP address or None if no valid address found
        """
        if not resolved_ips:
            return None
        
        # Separate IPv4 and IPv6 addresses
        ipv4_addresses = []
        ipv6_addresses = []
        
        for ip_str in resolved_ips:
            try:
                ip = ipaddress.ip_address(ip_str)
                if isinstance(ip, ipaddress.IPv4Address):
                    ipv4_addresses.append(ip_str)
                else:
                    ipv6_addresses.append(ip_str)
            except ValueError:
                continue
        
        # Prefer IPv4 over IPv6 for compatibility
        candidate_addresses = ipv4_addresses + ipv6_addresses
        
        if not candidate_addresses:
            return None
        
        # If preferring private addresses, look for RFC-1918 first
        if self.prefer_private_addresses:
            for ip_str in candidate_addresses:
                if self._is_rfc1918_address(ip_str):
                    return ip_str
        
        # Return first valid address
        return candidate_addresses[0]
    
    def _validate_address_connectivity(self, ip_address: str) -> bool:
        """Optional connectivity pre-check for IP address.
        
        This is a placeholder for future connectivity validation.
        Could implement ping or basic socket connection test.
        
        Args:
            ip_address: IP address to validate
            
        Returns:
            True if address appears reachable, False otherwise
        """
        # For now, just validate IP format
        try:
            ipaddress.ip_address(ip_address)
            return True
        except ValueError:
            return False
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get address resolution performance metrics.
        
        Returns:
            Dictionary containing performance metrics
        """
        metrics = dict(self.metrics)
        
        # Calculate derived metrics
        if metrics['total_resolutions'] > 0:
            metrics['rfc1918_percentage'] = (metrics['rfc1918_original'] / metrics['total_resolutions']) * 100
            metrics['public_percentage'] = (metrics['public_original'] / metrics['total_resolutions']) * 100
            metrics['dns_lookup_rate'] = (metrics['dns_lookups_performed'] / metrics['total_resolutions']) * 100
            metrics['address_change_rate'] = (metrics['address_changes'] / metrics['total_resolutions']) * 100
        else:
            metrics['rfc1918_percentage'] = 0.0
            metrics['public_percentage'] = 0.0
            metrics['dns_lookup_rate'] = 0.0
            metrics['address_change_rate'] = 0.0
        
        if metrics['dns_lookups_performed'] > 0:
            metrics['dns_success_rate'] = (metrics['dns_fallback_used'] / metrics['dns_lookups_performed']) * 100
        else:
            metrics['dns_success_rate'] = 0.0
        
        return metrics
    
    def reset_metrics(self) -> None:
        """Reset performance metrics."""
        self.metrics = {
            'total_resolutions': 0,
            'rfc1918_original': 0,
            'public_original': 0,
            'dns_lookups_performed': 0,
            'dns_fallback_used': 0,
            'address_changes': 0
        }
        self.logger.info("Address resolver metrics reset")
    
    def log_resolution_summary(self) -> None:
        """Log summary of address resolution activity."""
        metrics = self.get_metrics()
        
        self.logger.info(f"Address Resolution Summary:")
        self.logger.info(f"  Total resolutions: {metrics['total_resolutions']}")
        self.logger.info(f"  RFC-1918 addresses: {metrics['rfc1918_original']} ({metrics['rfc1918_percentage']:.1f}%)")
        self.logger.info(f"  Public addresses: {metrics['public_original']} ({metrics['public_percentage']:.1f}%)")
        self.logger.info(f"  DNS lookups performed: {metrics['dns_lookups_performed']}")
        self.logger.info(f"  DNS fallback used: {metrics['dns_fallback_used']}")
        self.logger.info(f"  Address changes: {metrics['address_changes']} ({metrics['address_change_rate']:.1f}%)")