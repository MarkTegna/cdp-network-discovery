"""DNS verification component for CDP Network Discovery Tool.

This module provides the DNSVerifier class for performing forward and reverse
DNS lookups with caching, timeout handling, and comprehensive error management.

Author: Mark Oldham
"""

import socket
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import ipaddress

from ..logging_config import log_error_with_context, log_performance_metric


class DNSVerificationResult:
    """Container for DNS verification results."""
    
    def __init__(self, hostname: str, ip_address: str):
        """Initialize DNS verification result.
        
        Args:
            hostname: Original device hostname
            ip_address: Original CDP IP address
        """
        self.hostname = hostname
        self.ip_address = ip_address
        self.forward_lookup = {
            'status': 'PENDING',
            'resolved_ips': [],
            'response_time_ms': 0.0,
            'error_message': '',
            'timestamp': datetime.now()
        }
        self.reverse_lookup = {
            'status': 'PENDING',
            'resolved_hostname': '',
            'response_time_ms': 0.0,
            'error_message': '',
            'timestamp': datetime.now()
        }


class DNSCache:
    """Thread-safe DNS result cache with TTL support."""
    
    def __init__(self, ttl_seconds: int = 300):
        """Initialize DNS cache.
        
        Args:
            ttl_seconds: Time-to-live for cached entries in seconds
        """
        self.ttl_seconds = ttl_seconds
        self._cache: Dict[str, Tuple[Any, datetime]] = {}
        self._lock = threading.RLock()
    
    def get(self, key: str) -> Optional[Any]:
        """Get cached value if not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        with self._lock:
            if key in self._cache:
                value, timestamp = self._cache[key]
                if datetime.now() - timestamp < timedelta(seconds=self.ttl_seconds):
                    return value
                else:
                    # Remove expired entry
                    del self._cache[key]
            return None
    
    def set(self, key: str, value: Any) -> None:
        """Set cached value with current timestamp.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        with self._lock:
            self._cache[key] = (value, datetime.now())
    
    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()
    
    def size(self) -> int:
        """Get number of cached entries."""
        with self._lock:
            return len(self._cache)


class DNSVerifier:
    """Performs DNS verification for discovered devices with caching and error handling."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize DNS verifier with configuration.
        
        Args:
            config: DNS verification configuration dictionary
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Configuration parameters
        self.enabled = config.get('enabled', False)
        self.timeout_seconds = config.get('timeout_seconds', 5.0)
        self.retry_count = config.get('retry_count', 2)
        self.cache_enabled = config.get('cache_enabled', True)
        self.cache_ttl_seconds = config.get('cache_ttl_seconds', 300)
        self.concurrent_lookups = config.get('concurrent_lookups', 5)
        self.performance_logging = config.get('performance_logging', False)
        
        # Initialize cache if enabled
        self.cache = DNSCache(self.cache_ttl_seconds) if self.cache_enabled else None
        
        # Performance metrics
        self.metrics = {
            'total_lookups': 0,
            'successful_forward': 0,
            'successful_reverse': 0,
            'failed_forward': 0,
            'failed_reverse': 0,
            'cache_hits': 0,
            'total_time_ms': 0.0
        }
        
        self.logger.info(f"DNS Verifier initialized - Enabled: {self.enabled}, "
                        f"Timeout: {self.timeout_seconds}s, Cache: {self.cache_enabled}")
    
    def verify_device_dns(self, hostname: str, ip_address: str) -> DNSVerificationResult:
        """Main DNS verification orchestration for a single device.
        
        Args:
            hostname: Device hostname to verify
            ip_address: Device IP address to verify
            
        Returns:
            DNSVerificationResult containing forward and reverse lookup results
        """
        result = DNSVerificationResult(hostname, ip_address)
        
        if not self.enabled:
            result.forward_lookup['status'] = 'DISABLED'
            result.reverse_lookup['status'] = 'DISABLED'
            return result
        
        start_time = time.time()
        
        try:
            # Perform forward and reverse lookups concurrently
            with ThreadPoolExecutor(max_workers=2) as executor:
                # Submit both lookup tasks
                forward_future = executor.submit(self._perform_forward_lookup, hostname)
                reverse_future = executor.submit(self._perform_reverse_lookup, ip_address)
                
                # Collect results
                try:
                    forward_result = forward_future.result(timeout=self.timeout_seconds + 1)
                    result.forward_lookup.update(forward_result)
                except Exception as e:
                    result.forward_lookup.update({
                        'status': 'FAIL',
                        'error_message': f"Forward lookup failed: {str(e)}",
                        'timestamp': datetime.now()
                    })
                
                try:
                    reverse_result = reverse_future.result(timeout=self.timeout_seconds + 1)
                    result.reverse_lookup.update(reverse_result)
                except Exception as e:
                    result.reverse_lookup.update({
                        'status': 'FAIL',
                        'error_message': f"Reverse lookup failed: {str(e)}",
                        'timestamp': datetime.now()
                    })
            
            # Perform comparison logic
            self._compare_dns_results(result)
            
            # Update metrics
            self.metrics['total_lookups'] += 1
            if result.forward_lookup['status'] == 'PASS':
                self.metrics['successful_forward'] += 1
            else:
                self.metrics['failed_forward'] += 1
                
            if result.reverse_lookup['status'] == 'PASS':
                self.metrics['successful_reverse'] += 1
            else:
                self.metrics['failed_reverse'] += 1
            
            total_time = (time.time() - start_time) * 1000
            self.metrics['total_time_ms'] += total_time
            
            if self.performance_logging:
                log_performance_metric(
                    self.logger,
                    f"DNS verification for {hostname}",
                    total_time / 1000,
                    {
                        'hostname': hostname,
                        'ip_address': ip_address,
                        'forward_status': result.forward_lookup['status'],
                        'reverse_status': result.reverse_lookup['status']
                    }
                )
        
        except Exception as e:
            log_error_with_context(
                self.logger,
                'dns_verification',
                f"DNS verification failed for {hostname} ({ip_address})",
                e,
                {'hostname': hostname, 'ip_address': ip_address}
            )
            result.forward_lookup['status'] = 'FAIL'
            result.reverse_lookup['status'] = 'FAIL'
            result.forward_lookup['error_message'] = str(e)
            result.reverse_lookup['error_message'] = str(e)
        
        return result
    
    def forward_lookup(self, hostname: str) -> Dict[str, Any]:
        """Perform forward DNS lookup for hostname.
        
        Args:
            hostname: Hostname to resolve
            
        Returns:
            Dictionary containing lookup results
        """
        return self._perform_forward_lookup(hostname)
    
    def reverse_lookup(self, ip_address: str) -> Dict[str, Any]:
        """Perform reverse DNS lookup for IP address.
        
        Args:
            ip_address: IP address to resolve
            
        Returns:
            Dictionary containing lookup results
        """
        return self._perform_reverse_lookup(ip_address)
    
    def _perform_forward_lookup(self, hostname: str) -> Dict[str, Any]:
        """Perform forward DNS lookup with caching and retry logic.
        
        Args:
            hostname: Hostname to resolve
            
        Returns:
            Dictionary containing lookup results
        """
        cache_key = f"forward:{hostname}"
        
        # Check cache first
        if self.cache:
            cached_result = self.cache.get(cache_key)
            if cached_result:
                self.metrics['cache_hits'] += 1
                return cached_result
        
        start_time = time.time()
        
        for attempt in range(self.retry_count + 1):
            try:
                # Use socket.getaddrinfo for forward lookup (respects /etc/hosts)
                result = socket.getaddrinfo(
                    hostname, 
                    None, 
                    socket.AF_UNSPEC,  # Allow both IPv4 and IPv6
                    socket.SOCK_STREAM
                )
                
                # Extract IP addresses from results
                resolved_ips = []
                for family, socktype, proto, canonname, sockaddr in result:
                    ip = sockaddr[0]
                    if ip not in resolved_ips:
                        resolved_ips.append(ip)
                
                response_time = (time.time() - start_time) * 1000
                
                lookup_result = {
                    'status': 'PASS',
                    'resolved_ips': resolved_ips,
                    'response_time_ms': response_time,
                    'error_message': '',
                    'timestamp': datetime.now()
                }
                
                # Cache the result
                if self.cache:
                    self.cache.set(cache_key, lookup_result)
                
                return lookup_result
                
            except socket.gaierror as e:
                if attempt < self.retry_count:
                    time.sleep(0.5 * (attempt + 1))  # Exponential backoff
                    continue
                
                response_time = (time.time() - start_time) * 1000
                error_msg = f"DNS resolution failed: {str(e)}"
                
                lookup_result = {
                    'status': 'FAIL',
                    'resolved_ips': [],
                    'response_time_ms': response_time,
                    'error_message': error_msg,
                    'timestamp': datetime.now()
                }
                
                # Cache failed results too (with shorter TTL)
                if self.cache:
                    self.cache.set(cache_key, lookup_result)
                
                return lookup_result
                
            except Exception as e:
                response_time = (time.time() - start_time) * 1000
                error_msg = f"Unexpected error during forward lookup: {str(e)}"
                
                return {
                    'status': 'FAIL',
                    'resolved_ips': [],
                    'response_time_ms': response_time,
                    'error_message': error_msg,
                    'timestamp': datetime.now()
                }
    
    def _perform_reverse_lookup(self, ip_address: str) -> Dict[str, Any]:
        """Perform reverse DNS lookup with caching and retry logic.
        
        Args:
            ip_address: IP address to resolve
            
        Returns:
            Dictionary containing lookup results
        """
        cache_key = f"reverse:{ip_address}"
        
        # Check cache first
        if self.cache:
            cached_result = self.cache.get(cache_key)
            if cached_result:
                self.metrics['cache_hits'] += 1
                return cached_result
        
        start_time = time.time()
        
        for attempt in range(self.retry_count + 1):
            try:
                # Use socket.gethostbyaddr for reverse lookup
                hostname, aliases, addresses = socket.gethostbyaddr(ip_address)
                
                response_time = (time.time() - start_time) * 1000
                
                lookup_result = {
                    'status': 'PASS',
                    'resolved_hostname': hostname,
                    'response_time_ms': response_time,
                    'error_message': '',
                    'timestamp': datetime.now()
                }
                
                # Cache the result
                if self.cache:
                    self.cache.set(cache_key, lookup_result)
                
                return lookup_result
                
            except socket.herror as e:
                if attempt < self.retry_count:
                    time.sleep(0.5 * (attempt + 1))  # Exponential backoff
                    continue
                
                response_time = (time.time() - start_time) * 1000
                error_msg = f"Reverse DNS resolution failed: {str(e)}"
                
                lookup_result = {
                    'status': 'FAIL',
                    'resolved_hostname': '',
                    'response_time_ms': response_time,
                    'error_message': error_msg,
                    'timestamp': datetime.now()
                }
                
                # Cache failed results too (with shorter TTL)
                if self.cache:
                    self.cache.set(cache_key, lookup_result)
                
                return lookup_result
                
            except Exception as e:
                response_time = (time.time() - start_time) * 1000
                error_msg = f"Unexpected error during reverse lookup: {str(e)}"
                
                return {
                    'status': 'FAIL',
                    'resolved_hostname': '',
                    'response_time_ms': response_time,
                    'error_message': error_msg,
                    'timestamp': datetime.now()
                }
    
    def _compare_dns_results(self, result: DNSVerificationResult) -> None:
        """Compare DNS lookup results with original CDP data.
        
        Args:
            result: DNSVerificationResult to update with comparison results
        """
        # Forward lookup comparison
        if result.forward_lookup['status'] == 'PASS':
            resolved_ips = result.forward_lookup['resolved_ips']
            if self._is_dns_match(result.ip_address, resolved_ips):
                # Keep PASS status - DNS matches CDP
                pass
            else:
                # Change to FAIL - DNS doesn't match CDP
                result.forward_lookup['status'] = 'FAIL'
                result.forward_lookup['error_message'] = (
                    f"DNS resolved IPs {resolved_ips} do not match CDP IP {result.ip_address}"
                )
        
        # Reverse lookup comparison
        if result.reverse_lookup['status'] == 'PASS':
            resolved_hostname = result.reverse_lookup['resolved_hostname']
            if self._is_hostname_match(result.hostname, resolved_hostname):
                # Keep PASS status - DNS matches CDP
                pass
            else:
                # Change to FAIL - DNS doesn't match CDP
                result.reverse_lookup['status'] = 'FAIL'
                result.reverse_lookup['error_message'] = (
                    f"DNS resolved hostname '{resolved_hostname}' does not match CDP hostname '{result.hostname}'"
                )
    
    def _is_dns_match(self, original_ip: str, resolved_ips: List[str]) -> bool:
        """Compare original IP with resolved IP addresses for consistency.
        
        Args:
            original_ip: Original CDP-reported IP address
            resolved_ips: List of DNS-resolved IP addresses
            
        Returns:
            True if there's a match, False otherwise
        """
        if not resolved_ips:
            return False
        
        try:
            # Normalize IP addresses for comparison
            original_addr = ipaddress.ip_address(original_ip)
            
            for resolved_ip in resolved_ips:
                try:
                    resolved_addr = ipaddress.ip_address(resolved_ip)
                    if original_addr == resolved_addr:
                        return True
                except ValueError:
                    continue
            
            return False
            
        except ValueError:
            # If original IP is invalid, do string comparison
            return original_ip in resolved_ips
    
    def _is_hostname_match(self, original_hostname: str, resolved_hostname: str) -> bool:
        """Compare original hostname with resolved hostname for consistency.
        
        Args:
            original_hostname: Original CDP-reported hostname
            resolved_hostname: DNS-resolved hostname
            
        Returns:
            True if there's a match, False otherwise
        """
        if not original_hostname or not resolved_hostname:
            return False
        
        # Normalize hostnames for comparison (case-insensitive)
        original_lower = original_hostname.lower().strip()
        resolved_lower = resolved_hostname.lower().strip()
        
        # Direct match
        if original_lower == resolved_lower:
            return True
        
        # Check if one is a FQDN of the other
        if original_lower.startswith(resolved_lower + '.') or resolved_lower.startswith(original_lower + '.'):
            return True
        
        # Check if they match after removing domain suffixes
        original_short = original_lower.split('.')[0]
        resolved_short = resolved_lower.split('.')[0]
        
        return original_short == resolved_short
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get DNS verification performance metrics.
        
        Returns:
            Dictionary containing performance metrics
        """
        metrics = dict(self.metrics)
        
        # Calculate derived metrics
        if metrics['total_lookups'] > 0:
            metrics['average_time_ms'] = metrics['total_time_ms'] / metrics['total_lookups']
            metrics['forward_success_rate'] = metrics['successful_forward'] / metrics['total_lookups']
            metrics['reverse_success_rate'] = metrics['successful_reverse'] / metrics['total_lookups']
        else:
            metrics['average_time_ms'] = 0.0
            metrics['forward_success_rate'] = 0.0
            metrics['reverse_success_rate'] = 0.0
        
        if self.cache:
            metrics['cache_size'] = self.cache.size()
            if metrics['total_lookups'] > 0:
                metrics['cache_hit_rate'] = metrics['cache_hits'] / (metrics['total_lookups'] * 2)  # *2 for forward+reverse
            else:
                metrics['cache_hit_rate'] = 0.0
        
        return metrics
    
    def clear_cache(self) -> None:
        """Clear DNS cache if enabled."""
        if self.cache:
            self.cache.clear()
            self.logger.info("DNS cache cleared")
    
    def reset_metrics(self) -> None:
        """Reset performance metrics."""
        self.metrics = {
            'total_lookups': 0,
            'successful_forward': 0,
            'successful_reverse': 0,
            'failed_forward': 0,
            'failed_reverse': 0,
            'cache_hits': 0,
            'total_time_ms': 0.0
        }
        self.logger.info("DNS metrics reset")