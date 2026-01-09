"""
Network Walker Module

This module provides the NetworkWalker class for performing breadth-first traversal
of network topology using CDP discovery. Handles concurrent connections, loop prevention,
and error resilience with comprehensive performance monitoring.

Author: Mark Oldham
"""

import logging
import time
import socket
import re
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from typing import List, Set, Dict, Optional, Tuple
from netmiko import ConnectHandler

from ..version import get_version_info
from ..utils.performance_profiler import profile_performance, profile_memory_usage, PerformanceContext, get_profiler

from ..network.ssh_manager import SSHManager
from ..network.connection_pool import get_connection_pool
from ..parser.cdp_parser import CDPParser, CDPNeighbor
from ..dns.dns_verifier import DNSVerifier
from ..dns.address_resolver import AddressResolver


@dataclass
class NetworkLink:
    """Data class representing a network link discovered via CDP."""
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
    status: str = "success"  # success, auth_failed, timeout, unreachable


@dataclass
class DeviceInfo:
    """Data class representing device information for traversal."""
    hostname: str
    ip_address: str
    platform: str
    depth: int
    visited: bool = False


@dataclass
class DeviceInventory:
    """Data class representing comprehensive device inventory information."""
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
    # New fields requested by user
    last_reload_reason: str = ""
    system_restart_time: str = ""
    software_version: str = ""
    vtp_version: str = ""
    collection_timestamp: datetime = None
    depth: int = 0
    status: str = "success"
    # DNS verification fields
    dns_forward_status: str = "DISABLED"
    dns_reverse_status: str = "DISABLED"
    dns_forward_error: str = ""
    dns_reverse_error: str = ""
    dns_forward_resolved_ips: List[str] = None
    dns_forward_response_time_ms: float = 0.0
    dns_reverse_resolved_hostname: str = ""
    dns_reverse_response_time_ms: float = 0.0
    original_cdp_ip: str = ""
    resolved_connection_ip: str = ""
    address_resolution_reason: str = ""
    
    def __post_init__(self):
        """Initialize mutable default values."""
        if self.dns_forward_resolved_ips is None:
            self.dns_forward_resolved_ips = []


class NetworkWalker:
    """
    Network topology discovery engine using breadth-first traversal.
    
    Performs concurrent CDP-based discovery starting from a seed device,
    with loop prevention, depth limiting, and error resilience.
    """
    
    def __init__(self, max_depth: int, concurrency: int, auth_params: dict, dns_lookup: bool = False, 
                 exclude_hostnames: str = "", exclude_ip_ranges: str = "", 
                 exclude_platforms: str = "", exclude_capabilities: str = "",
                 dns_config: dict = None):
        """
        Initialize the NetworkWalker.
        
        Args:
            max_depth: Maximum traversal depth (0 = seed only, 1 = seed + neighbors)
            concurrency: Maximum number of concurrent SSH connections
            auth_params: Authentication parameters for SSH connections
            dns_lookup: Enable DNS resolution for device names (requirement 7.8)
            exclude_hostnames: Comma-separated hostname patterns to exclude (supports wildcards)
            exclude_ip_ranges: Comma-separated IP ranges to exclude (CIDR notation)
            exclude_platforms: Comma-separated platform patterns to exclude from SSH discovery
            exclude_capabilities: Comma-separated capability patterns to exclude from SSH discovery
            dns_config: DNS verification configuration dictionary
        """
        self.max_depth = max_depth
        self.concurrency = concurrency
        self.auth_params = auth_params
        self.dns_lookup = dns_lookup
        
        self.ssh_manager = SSHManager()
        self.connection_pool = get_connection_pool()
        self.cdp_parser = CDPParser()
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        
        # Initialize DNS components
        self.dns_config = dns_config or {'enabled': False}
        self.dns_verifier = DNSVerifier(self.dns_config) if self.dns_config.get('enabled', False) else None
        self.address_resolver = AddressResolver(self.dns_verifier, self.dns_config) if self.dns_config.get('enabled', False) else None
        
        # Initialize exclusion checker
        from ..utils.exclusion_checker import ExclusionChecker
        self.exclusion_checker = ExclusionChecker(exclude_hostnames, exclude_ip_ranges)
        
        # Store platform exclusion configuration
        self.exclude_platforms = [p.strip().lower() for p in exclude_platforms.split(',') if p.strip()]
        self.exclude_capabilities = [c.strip().lower() for c in exclude_capabilities.split(',') if c.strip()]
        
        # Traversal state - optimized data structures
        self.device_queue: deque[DeviceInfo] = deque()
        self.visited_devices: Set[str] = set()
        self.discovered_links: List[NetworkLink] = []
        self.device_inventory: List[DeviceInventory] = []
        
        # Memory optimization: Use generators for large data processing
        self._link_generator_cache = None
        self._inventory_generator_cache = None
        
        # Seed device tracking for deduplication (Requirement 12.2)
        self.seed_device_ip: Optional[str] = None
        self.seed_device_hostname: Optional[str] = None
        
        # Error tracking
        self.failed_devices: Dict[str, str] = {}  # device -> error_reason
        
    @profile_performance(operation="network_discovery", include_context=True)
    @profile_memory_usage
    def discover_topology(self, seed_host: str, seed_platform: str = 'auto') -> List[NetworkLink]:
        """
        Discover network topology starting from seed device.
        
        Performs breadth-first traversal up to max_depth, collecting CDP neighbor
        information and building a comprehensive network link database.
        
        Implements comprehensive error handling and resilience:
        - Validates seed device connectivity before starting
        - Continues processing despite individual device failures
        - Provides detailed error reporting and recovery
        - Ensures at least partial results are returned when possible
        
        Args:
            seed_host: IP address or hostname of seed device
            seed_platform: Platform type (ios, iosxe, nxos, auto)
            
        Returns:
            List of NetworkLink objects representing discovered topology
            
        Raises:
            Exception: If seed device cannot be reached and no alternative devices discovered
        """
        self.logger.info(f"Starting network discovery from seed {seed_host} with max depth {self.max_depth}")
        
        # Validate inputs
        if not seed_host or not seed_host.strip():
            raise ValueError("Seed host cannot be empty")
        
        if self.max_depth < 0:
            raise ValueError("Max depth cannot be negative")
        
        if self.concurrency < 1:
            raise ValueError("Concurrency must be at least 1")
        
        # Initialize traversal state
        self.device_queue.clear()
        self.visited_devices.clear()
        self.discovered_links.clear()
        self.device_inventory.clear()
        self.failed_devices.clear()
        
        # Store seed device information for deduplication (Requirement 12.2)
        self.seed_device_ip = seed_host
        self.seed_device_hostname = seed_host  # Will be updated with actual hostname after connection
        
        # Add seed device to queue
        seed_device = DeviceInfo(
            hostname=seed_host,
            ip_address=seed_host,
            platform=seed_platform,
            depth=0
        )
        self.device_queue.append(seed_device)
        
        try:
            # Process device queue with breadth-first traversal
            self._process_device_queue()
            
            # Optimize memory usage after discovery
            self.optimize_memory_usage()
            
            # Generate discovery summary
            summary = self.get_discovery_summary()
            
            # Check if we discovered anything useful
            successful_links = len([l for l in self.discovered_links if l.status == "success"])
            
            if successful_links == 0 and len(self.visited_devices) == 0:
                # Complete failure - no devices could be reached
                error_details = []
                for device_ip, error in self.failed_devices.items():
                    error_details.append(f"{device_ip}: {error}")
                
                raise Exception(f"No devices could be reached starting from {seed_host}. "
                              f"Errors: {'; '.join(error_details)}")
            
            # Log comprehensive discovery summary
            self.logger.info(f"Discovery complete from seed {seed_host}:")
            self.logger.info(f"  - Total devices processed: {summary['total_devices_processed']}")
            self.logger.info(f"  - Successful devices: {summary['successful_devices']}")
            self.logger.info(f"  - Failed devices: {summary['failed_devices']}")
            self.logger.info(f"  - Successful links: {successful_links}")
            self.logger.info(f"  - Failed links: {summary['total_failed_links']}")
            self.logger.info(f"  - Max depth reached: {summary['max_depth_reached']}")
            
            if summary['error_types']:
                self.logger.info(f"  - Error breakdown: {summary['error_types']}")
            
            # Warn if seed device failed but others succeeded
            if seed_host in self.failed_devices and successful_links > 0:
                self.logger.warning(f"Seed device {seed_host} failed ({self.failed_devices[seed_host]}) "
                                  f"but discovery continued with {successful_links} links found")
            
            return self.discovered_links
            
        except Exception as e:
            # Log the error and re-raise with context
            self.logger.error(f"Discovery failed with exception: {str(e)}")
            
            # If we have partial results, log them before failing
            if self.discovered_links:
                partial_count = len([l for l in self.discovered_links if l.status == "success"])
                self.logger.info(f"Partial results available: {partial_count} successful links before failure")
            
            raise
    
    @profile_performance(operation="device_queue_processing")
    def _process_device_queue(self) -> None:
        """
        Process the device queue using breadth-first traversal with concurrency.
        
        Uses ThreadPoolExecutor to handle multiple devices concurrently while
        respecting the concurrency limit and maintaining breadth-first order.
        """
        total_devices_to_process = 0
        devices_processed = 0
        
        while self.device_queue:
            # Get current depth devices (breadth-first)
            current_depth_devices = []
            current_depth = self.device_queue[0].depth if self.device_queue else 0
            
            # Collect all devices at current depth
            while self.device_queue and self.device_queue[0].depth == current_depth:
                device = self.device_queue.popleft()
                if device.ip_address not in self.visited_devices:
                    current_depth_devices.append(device)
            
            if not current_depth_devices:
                continue
            
            # Update total count for progress tracking
            if total_devices_to_process == 0:
                # Initial estimate - will be updated as we discover more devices
                total_devices_to_process = len(current_depth_devices) + len(self.device_queue)
            else:
                # Update estimate as we discover more devices
                total_devices_to_process = max(total_devices_to_process, devices_processed + len(current_depth_devices) + len(self.device_queue))
                
            self.logger.info(f"Processing {len(current_depth_devices)} devices at depth {current_depth}")
            
            # Process devices concurrently
            with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
                # Submit all devices for processing
                future_to_device = {
                    executor.submit(self._process_single_device, device): device
                    for device in current_depth_devices
                }
                
                # Track progress within this depth level
                completed_in_depth = 0
                
                # Collect results as they complete
                for future in as_completed(future_to_device):
                    device = future_to_device[future]
                    completed_in_depth += 1
                    devices_processed += 1
                    
                    # Calculate and display progress
                    progress_percent = min(100, (devices_processed / total_devices_to_process) * 100)
                    
                    try:
                        neighbors = future.result()
                        if neighbors is not None:
                            self._add_neighbors_to_queue(device, neighbors)
                            self.logger.info(f"Progress: {devices_processed}/{total_devices_to_process} devices ({progress_percent:.1f}%) - "
                                           f"Completed {device.ip_address} at depth {current_depth} "
                                           f"({completed_in_depth}/{len(current_depth_devices)} in this depth)")
                        else:
                            self.logger.info(f"Progress: {devices_processed}/{total_devices_to_process} devices ({progress_percent:.1f}%) - "
                                           f"Failed {device.ip_address} at depth {current_depth} "
                                           f"({completed_in_depth}/{len(current_depth_devices)} in this depth)")
                    except Exception as e:
                        self.logger.error(f"Unexpected error processing device {device.ip_address}: {e}")
                        self.failed_devices[device.ip_address] = f"processing_error: {str(e)}"
                        self.logger.info(f"Progress: {devices_processed}/{total_devices_to_process} devices ({progress_percent:.1f}%) - "
                                       f"Error {device.ip_address} at depth {current_depth} "
                                       f"({completed_in_depth}/{len(current_depth_devices)} in this depth)")
                
                # Show completion of this depth level
                remaining_devices = len(self.device_queue)
                if remaining_devices > 0:
                    self.logger.info(f"Depth {current_depth} complete. {remaining_devices} devices queued for next depth levels.")
                else:
                    self.logger.info(f"Depth {current_depth} complete. No more devices to process.")
    
    def _process_single_device(self, device: DeviceInfo) -> Optional[List[CDPNeighbor]]:
        """
        Process a single device: connect, collect CDP info, create links.
        
        Implements comprehensive error handling and resilience:
        - Graceful handling of connection failures
        - Fallback CDP command attempts
        - Detailed error classification and logging
        - Continuation of processing despite individual failures
        - Address resolution using DNS when enabled
        
        Args:
            device: DeviceInfo object for the device to process
            
        Returns:
            List of CDPNeighbor objects if successful, None if failed
        """
        device_ip = device.ip_address
        original_ip = device_ip
        
        # Skip if already visited (thread safety)
        if device_ip in self.visited_devices:
            self.logger.debug(f"Device {device_ip} already visited, skipping")
            return None
        
        # Use Address Resolver to determine connection IP if DNS verification is enabled
        connection_ip = device_ip
        address_resolution_result = None
        
        if self.address_resolver:
            try:
                address_resolution_result = self.address_resolver.resolve_connection_address(
                    device.hostname, device_ip
                )
                connection_ip = address_resolution_result.connection_ip
                
                if connection_ip != device_ip:
                    self.logger.info(f"Address resolution: Using {connection_ip} instead of {device_ip} for {device.hostname}")
                
            except Exception as e:
                self.logger.warning(f"Address resolution failed for {device.hostname} ({device_ip}): {e}")
                # Continue with original IP on address resolution failure
                connection_ip = device_ip
            
        self.logger.info(f"Connecting to device {connection_ip} (original: {device_ip}) at depth {device.depth}")
        
        connection = None
        connection_id = None
        try:
            # Mark as visited immediately to prevent duplicate processing
            self.visited_devices.add(device_ip)
            
            # Establish SSH connection with retry logic using resolved IP
            connection_id, connection, connection_type = self._connect_with_retry(connection_ip, device.platform)
            
            if not connection:
                error_msg = "connection_failed"
                self.logger.warning(f"Failed to establish connection to {connection_ip} (original: {device_ip})")
                self.failed_devices[device_ip] = error_msg
                self._create_failed_link(device, error_msg)
                
                # Try fallback to original IP if address resolution was used
                if connection_ip != device_ip and self.address_resolver:
                    self.logger.info(f"Attempting fallback connection to original IP {device_ip}")
                    try:
                        connection_id, connection, connection_type = self._connect_with_retry(device_ip, device.platform)
                        if connection:
                            self.logger.info(f"Fallback connection successful to {device_ip}")
                            connection_ip = device_ip  # Update connection_ip for logging
                        else:
                            return None
                    except Exception as e:
                        self.logger.warning(f"Fallback connection also failed for {device_ip}: {e}")
                        return None
                else:
                    return None
            
            try:
                # Get device hostname from prompt or show hostname
                actual_hostname = self._get_device_hostname(connection, connection_ip)
                
                # Update seed device hostname if this is the seed device (Requirement 12.2)
                if device.depth == 0 and device_ip == self.seed_device_ip:
                    self.seed_device_hostname = actual_hostname
                    self.logger.debug(f"Updated seed device hostname to: {actual_hostname}")
                
                # Collect device inventory FIRST (before CDP collection)
                # This ensures we get device inventory even if CDP collection fails
                try:
                    device_inventory = self._collect_device_inventory(
                        connection, actual_hostname, device_ip, device.depth, connection_type,
                        original_ip, connection_ip, address_resolution_result
                    )
                    if device_inventory:
                        self.device_inventory.append(device_inventory)
                        self.logger.debug(f"Device inventory collected for {actual_hostname}")
                    else:
                        self.logger.debug(f"Device inventory collection failed for {actual_hostname}")
                except Exception as e:
                    self.logger.debug(f"Device inventory collection error for {actual_hostname}: {str(e)}")
                
                # Execute CDP neighbors detail command (most critical for network discovery)
                neighbors = self._collect_cdp_neighbors(connection, actual_hostname, connection_ip)
                
                if neighbors is None:
                    error_msg = "cdp_collection_failed"
                    self.logger.warning(f"Failed to collect CDP neighbors from {connection_ip}")
                    self.failed_devices[device_ip] = error_msg
                    self._create_failed_link(device, error_msg)
                    return None
                
                # Create network links for each neighbor
                collection_time = datetime.now()
                created_links = 0
                
                for neighbor in neighbors:
                    try:
                        # Set status based on connection type
                        link_status = "TELNET" if connection_type == 'telnet' else "success"
                        
                        link = NetworkLink(
                            local_device=actual_hostname,
                            local_interface=neighbor.local_interface,
                            neighbor_device_id=neighbor.device_id,
                            neighbor_ip_address=neighbor.ip_address,
                            neighbor_platform=neighbor.platform,
                            neighbor_interface=neighbor.remote_interface,
                            capabilities=neighbor.capabilities,
                            holdtime=neighbor.holdtime,
                            depth=device.depth,
                            collection_timestamp=collection_time,
                            status=link_status
                        )
                        self.discovered_links.append(link)
                        created_links += 1
                        
                    except Exception as e:
                        self.logger.warning(f"Failed to create link for neighbor {neighbor.device_id} "
                                          f"from {connection_ip}: {str(e)}")
                        continue
                
                self.logger.info(f"Successfully processed {connection_ip}: {created_links} links created "
                               f"from {len(neighbors)} neighbors")
                return neighbors
                
            except Exception as e:
                error_type = self._classify_error(e)
                self.logger.warning(f"Error during CDP collection from {connection_ip}: {error_type} - {str(e)}")
                self.failed_devices[device_ip] = error_type
                self._create_failed_link(device, error_type)
                return None
                
        except Exception as e:
            error_type = self._classify_error(e)
            self.logger.error(f"Unexpected error processing device {connection_ip}: {error_type} - {str(e)}")
            self.failed_devices[device_ip] = error_type
            self._create_failed_link(device, error_type)
            return None
            
        finally:
            # Always disconnect, even if connection failed
            if connection:
                try:
                    if connection_id:
                        # Return pooled connection to pool
                        self.connection_pool.return_connection(connection_id)
                        self.logger.debug(f"Returned pooled connection for {connection_ip}")
                    else:
                        # Direct connection - disconnect normally
                        self.ssh_manager.disconnect(connection)
                        self.logger.debug(f"Disconnected from {connection_ip}")
                except Exception as e:
                    self.logger.warning(f"Error disconnecting from {connection_ip}: {str(e)}")
    
    def _connect_with_retry(self, device_ip: str, platform: str, max_retries: int = 2) -> tuple:
        """
        Attempt to connect to device with retry logic for resilience.
        
        Uses connection pooling for improved performance and resource management.
        
        Args:
            device_ip: IP address of device
            platform: Platform type
            max_retries: Maximum number of connection attempts
            
        Returns:
            Tuple of (connection_id, connection, connection_type) if successful, (None, None, None) if all attempts fail
            connection_type is either 'ssh' or 'telnet'
        """
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                self.logger.debug(f"Connection attempt {attempt + 1}/{max_retries} to {device_ip}")
                
                # Try connection pool first
                pool_result = self.connection_pool.get_connection(device_ip, self.auth_params)
                if pool_result:
                    connection_id, connection = pool_result
                    self.logger.debug(f"Successfully got pooled connection to {device_ip} on attempt {attempt + 1}")
                    return connection_id, connection, 'ssh'
                
                # Fallback to direct connection via SSH manager
                connection, connection_type = self.ssh_manager.connect_device(
                    host=device_ip,
                    platform=platform,
                    auth_params=self.auth_params
                )
                
                if connection:
                    self.logger.debug(f"Successfully connected to {device_ip} on attempt {attempt + 1} (direct)")
                    return None, connection, connection_type
                    
            except Exception as e:
                last_exception = e
                self.logger.debug(f"Connection attempt {attempt + 1} failed for {device_ip}: {str(e)}")
                
                # Wait before retry (except on last attempt)
                if attempt < max_retries - 1:
                    time.sleep(1)
        
        # Log final failure
        if last_exception:
            self.logger.warning(f"All connection attempts failed for {device_ip}: {str(last_exception)}")
        else:
            self.logger.warning(f"All connection attempts failed for {device_ip}: No connection returned")
            
        return None, None, None
    
    def _collect_cdp_neighbors(self, connection, hostname: str, device_ip: str) -> Optional[List[CDPNeighbor]]:
        """
        Collect CDP neighbor information with robust retry logic and fallback strategies.
        
        Implements requirement 3.4: fallback to "show cdp entry *" when needed.
        Uses adaptive timeout based on device size - larger devices need more time.
        Enhanced with retry logic and multiple strategies for improved reliability.
        
        Args:
            connection: Active SSH connection
            hostname: Device hostname
            device_ip: Device IP address for logging
            
        Returns:
            List of CDPNeighbor objects if successful, None if failed
        """
        # Check if this device might have many neighbors by doing a quick check
        neighbor_count_estimate = self._estimate_neighbor_count(connection, device_ip)
        
        # Adaptive timeout based on estimated neighbor count
        if neighbor_count_estimate > 30:
            cdp_timeout = 120  # 2 minutes for devices with many neighbors
            self.logger.info(f"Device {device_ip} has ~{neighbor_count_estimate} neighbors, using extended timeout: {cdp_timeout}s")
        elif neighbor_count_estimate > 15:
            cdp_timeout = 90   # 1.5 minutes for medium-sized devices
            self.logger.info(f"Device {device_ip} has ~{neighbor_count_estimate} neighbors, using medium timeout: {cdp_timeout}s")
        else:
            cdp_timeout = 60   # 1 minute for smaller devices

        # Define CDP command strategies in order of preference
        cdp_strategies = [
            {
                'name': 'show cdp neighbors detail',
                'command': 'show cdp neighbors detail',
                'timeout': cdp_timeout,
                'retry_count': 2
            },
            {
                'name': 'show cdp entry *',
                'command': 'show cdp entry *',
                'timeout': cdp_timeout,
                'retry_count': 2
            },
            {
                'name': 'show cdp neighbors detail (extended timeout)',
                'command': 'show cdp neighbors detail',
                'timeout': cdp_timeout + 60,  # Add extra 60 seconds
                'retry_count': 1
            }
        ]

        # Try each strategy with retry logic
        for strategy in cdp_strategies:
            self.logger.info(f"Executing '{strategy['command']}' on {device_ip} (timeout: {strategy['timeout']}s)...")
            
            for attempt in range(strategy['retry_count']):
                try:
                    if attempt > 0:
                        self.logger.info(f"Retry attempt {attempt + 1}/{strategy['retry_count']} for '{strategy['command']}' on {device_ip}")
                        # Add a small delay between retries to let the device recover
                        import time
                        time.sleep(2)
                    
                    # Execute the command with enhanced error handling
                    cdp_output = self._execute_cdp_command_robust(connection, strategy['command'], strategy['timeout'])
                    
                    if cdp_output and cdp_output.strip():
                        # Try to parse the output
                        neighbors = self.cdp_parser.parse_cdp_detail(cdp_output, hostname)
                        if neighbors:
                            self.logger.info(f"Successfully parsed {len(neighbors)} neighbors from '{strategy['name']}' on {device_ip}")
                            return neighbors
                        else:
                            self.logger.debug(f"'{strategy['name']}' returned output but no neighbors parsed on {device_ip}")
                    else:
                        self.logger.debug(f"'{strategy['name']}' returned empty output on {device_ip}")
                        
                except Exception as e:
                    error_msg = str(e)
                    if attempt < strategy['retry_count'] - 1:
                        self.logger.warning(f"'{strategy['name']}' attempt {attempt + 1} failed on {device_ip}: {error_msg}, retrying...")
                    else:
                        self.logger.warning(f"'{strategy['name']}' failed on {device_ip} after {strategy['retry_count']} attempts: {error_msg}")

        # All strategies failed
        self.logger.warning(f"All CDP collection strategies failed for {device_ip}, no neighbor information available")
        return None

    def _execute_cdp_command_robust(self, connection, command: str, timeout: int) -> Optional[str]:
        """Execute a CDP command with enhanced robustness.
        
        Args:
            connection: Active SSH connection
            command: Command to execute
            timeout: Command timeout in seconds
            
        Returns:
            Command output or None if failed
        """
        try:
            # Clear any pending output first
            try:
                connection.clear_buffer()
            except:
                pass  # Some netmiko versions don't have clear_buffer
            
            # Use send_command with enhanced parameters for reliability
            output = connection.send_command(
                command,
                read_timeout=timeout,
                cmd_verify=True,  # Enable command verification for CDP commands
                expect_string=r'#',  # Explicitly wait for prompt
                strip_prompt=True,
                strip_command=True,
                normalize=True
            )
            
            self.logger.debug(f"Command '{command}' executed successfully, output length: {len(output) if output else 0} characters")
            return output
            
        except Exception as e:
            error_msg = str(e)
            # Provide more specific error handling
            if "Pattern not detected" in error_msg or "Timed out" in error_msg:
                self.logger.debug(f"Command '{command}' timed out - device may be slow or busy")
            elif "Connection" in error_msg:
                self.logger.warning(f"Connection issue during command '{command}': {error_msg}")
            else:
                self.logger.warning(f"Command '{command}' failed: {error_msg}")
            return None
    
    def _estimate_neighbor_count(self, connection, device_ip: str) -> int:
        """
        Estimate the number of CDP neighbors by running a quick 'show cdp neighbors' command.
        
        This helps determine appropriate timeout values for the detailed CDP commands.
        
        Args:
            connection: Active SSH connection
            device_ip: Device IP address for logging
            
        Returns:
            Estimated number of neighbors (0 if command fails)
        """
        try:
            self.logger.debug(f"Estimating neighbor count for {device_ip}...")
            cdp_basic_output = self.ssh_manager.execute_command(connection, "show cdp neighbors", timeout=30)
            
            if cdp_basic_output and cdp_basic_output.strip():
                # Count lines that look like neighbor entries (have device names and interfaces)
                lines = cdp_basic_output.split('\n')
                neighbor_count = 0
                
                for line in lines:
                    line = line.strip()
                    # Look for lines that contain interface names (typical CDP neighbor format)
                    if (line and 
                        not line.startswith('Capability') and 
                        not line.startswith('Device ID') and
                        not line.startswith('Total cdp entries') and
                        not line.startswith('---') and
                        not line.endswith('#') and
                        ('Twe' in line or 'Gig' in line or 'Ten' in line or 'Eth' in line or 'Fas' in line)):
                        neighbor_count += 1
                
                # Also look for "Total cdp entries displayed" line
                for line in lines:
                    if 'Total cdp entries displayed' in line:
                        try:
                            # Extract number from "Total cdp entries displayed : 41"
                            parts = line.split(':')
                            if len(parts) > 1:
                                total_count = int(parts[1].strip())
                                self.logger.debug(f"Found total CDP entries: {total_count} for {device_ip}")
                                return total_count
                        except (ValueError, IndexError):
                            pass
                
                self.logger.debug(f"Estimated {neighbor_count} neighbors for {device_ip} by counting lines")
                return neighbor_count
            else:
                self.logger.debug(f"No CDP basic output for {device_ip}")
                return 0
                
        except Exception as e:
            self.logger.debug(f"Failed to estimate neighbor count for {device_ip}: {str(e)}")
            return 0
    
    def _add_neighbors_to_queue(self, device: DeviceInfo, neighbors: List[CDPNeighbor]) -> None:
        """
        Add discovered neighbors to the device queue for further traversal.
        
        Implements intelligent neighbor filtering and queue management:
        - Respects maximum depth limits
        - Prevents duplicate device processing
        - Validates neighbor IP addresses
        - Handles DNS resolution if enabled
        - Filters out non-Cisco devices (Linux, etc.) from SSH connection attempts
          while still including them in the Excel output
        
        Args:
            device: Current device that was processed
            neighbors: List of CDP neighbors discovered
        """
        if device.depth >= self.max_depth:
            self.logger.debug(f"Max depth {self.max_depth} reached, not queuing neighbors from {device.ip_address}")
            return
        
        next_depth = device.depth + 1
        queued_count = 0
        skipped_count = 0
        non_cisco_count = 0
        
        for neighbor in neighbors:
            try:
                # Check if this is a non-Cisco device that should not be queued for SSH
                if self._is_non_cisco_device(neighbor.platform, neighbor.capabilities):
                    self.logger.info(f"Skipping SSH connection to non-Cisco device {neighbor.device_id} "
                                   f"(platform: {neighbor.platform}) - will appear in Excel output only")
                    non_cisco_count += 1
                    continue
                
                # Check if device is excluded by hostname or IP range
                is_excluded, exclusion_reason = self.exclusion_checker.is_device_excluded(
                    neighbor.device_id, neighbor.ip_address
                )
                if is_excluded:
                    self.logger.info(f"Excluding device {neighbor.device_id} ({neighbor.ip_address}) - {exclusion_reason}")
                    skipped_count += 1
                    continue
                
                # Skip if no IP address available
                if not neighbor.ip_address or neighbor.ip_address.strip() == "":
                    # If DNS lookup is enabled and we have a device ID, try to resolve it
                    if self.dns_lookup and neighbor.device_id:
                        resolved_ip = self._resolve_device_name(neighbor.device_id)
                        if resolved_ip:
                            neighbor.ip_address = resolved_ip
                            self.logger.info(f"Resolved {neighbor.device_id} to {resolved_ip} via DNS")
                        else:
                            self.logger.debug(f"Skipping neighbor {neighbor.device_id} - no IP address and DNS resolution failed")
                            skipped_count += 1
                            continue
                    else:
                        self.logger.debug(f"Skipping neighbor {neighbor.device_id} - no IP address")
                        skipped_count += 1
                        continue
                
                # Validate IP address format
                if not self._is_valid_ip_address(neighbor.ip_address):
                    self.logger.debug(f"Skipping neighbor {neighbor.device_id} - invalid IP address: {neighbor.ip_address}")
                    skipped_count += 1
                    continue
                
                # Skip if already visited or queued
                if neighbor.ip_address in self.visited_devices:
                    self.logger.debug(f"Skipping neighbor {neighbor.ip_address} - already visited")
                    skipped_count += 1
                    continue
                
                # Check if already in queue
                already_queued = any(
                    d.ip_address == neighbor.ip_address for d in self.device_queue
                )
                if already_queued:
                    self.logger.debug(f"Skipping neighbor {neighbor.ip_address} - already queued")
                    skipped_count += 1
                    continue
                
                # Check if this neighbor is the seed device (Requirement 12.1, 12.4)
                if self._is_seed_device(neighbor.ip_address, neighbor.device_id):
                    self.logger.info(f"Seed device deduplication: Skipping re-queuing of seed device "
                                   f"{neighbor.device_id} ({neighbor.ip_address}) discovered by "
                                   f"{device.hostname} - network links will still be created")
                    skipped_count += 1
                    continue
                
                # Add to queue
                neighbor_device = DeviceInfo(
                    hostname=neighbor.device_id,
                    ip_address=neighbor.ip_address,
                    platform='auto',  # Will be detected during connection
                    depth=next_depth
                )
                self.device_queue.append(neighbor_device)
                queued_count += 1
                
                self.logger.debug(f"Queued neighbor {neighbor.ip_address} ({neighbor.device_id}) at depth {next_depth}")
                
            except Exception as e:
                self.logger.warning(f"Error processing neighbor {neighbor.device_id} from {device.ip_address}: {str(e)}")
                skipped_count += 1
                continue
        
        if queued_count > 0 or skipped_count > 0 or non_cisco_count > 0:
            self.logger.info(f"From {device.ip_address}: queued {queued_count} Cisco neighbors, "
                           f"skipped {non_cisco_count} non-Cisco devices, "
                           f"skipped {skipped_count} other neighbors for depth {next_depth}")
    
    def _is_non_cisco_device(self, platform: str, capabilities: str = "") -> bool:
        """
        Determine if a device platform indicates a non-Cisco device that should not be queued for SSH.
        
        Non-Cisco devices (like Linux servers, phones, etc.) will still appear in the Excel output
        but will not be added to the discovery queue for SSH connection attempts.
        
        Uses configurable platform and capability exclusion lists from INI file.
        
        Args:
            platform: Platform string from CDP neighbor information
            capabilities: Capabilities string from CDP neighbor information
            
        Returns:
            True if this is a non-Cisco device, False if it's a Cisco device or unknown
        """
        if not platform or not isinstance(platform, str):
            platform = ""
        
        if not capabilities or not isinstance(capabilities, str):
            capabilities = ""
        
        platform_lower = platform.lower().strip()
        capabilities_lower = capabilities.lower().strip()
        
        # Check platform against configured exclusion patterns
        for exclude_pattern in self.exclude_platforms:
            if exclude_pattern in platform_lower:
                self.logger.debug(f"Identified non-Cisco platform: {platform} (matched: {exclude_pattern})")
                return True
        
        # Check capabilities against configured exclusion patterns
        for exclude_pattern in self.exclude_capabilities:
            if exclude_pattern in capabilities_lower:
                self.logger.debug(f"Identified non-Cisco capabilities: {capabilities} (matched: {exclude_pattern})")
                return True
        
        # Additional pattern-based checks for common server/workstation patterns
        server_patterns = [
            r'\bpc\b',           # Personal computers
            r'\bworkstation\b',  # Workstations
            r'\bdesktop\b',      # Desktop computers
            r'\blaptop\b',       # Laptops
            r'\bvm\b',           # Virtual machines
            r'\bcontainer\b',    # Containers
        ]
        
        for pattern in server_patterns:
            if re.search(pattern, platform_lower):
                self.logger.debug(f"Identified non-Cisco platform via pattern: {platform} (pattern: {pattern})")
                return True
        
        # If we can't identify it as non-Cisco, assume it might be Cisco and allow queuing
        # This is safer than accidentally skipping Cisco devices
        return False
    
    def _is_valid_ip_address(self, ip: str) -> bool:
        """
        Validate if string is a valid IPv4 address.
        
        Args:
            ip: IP address string to validate
            
        Returns:
            True if valid IPv4, False otherwise
        """
        try:
            if not ip or not isinstance(ip, str):
                return False
                
            ip = ip.strip()
            parts = ip.split('.')
            
            if len(parts) != 4:
                return False
                
            for part in parts:
                if not part.isdigit():
                    return False
                num = int(part)
                if num < 0 or num > 255:
                    return False
                    
            return True
            
        except (ValueError, AttributeError):
            return False
    
    def _is_seed_device(self, device_ip: str, device_hostname: str) -> bool:
        """
        Check if a discovered neighbor matches the original seed device.
        
        Implements seed device deduplication logic (Requirement 12.1, 12.2):
        - Compares IP addresses for exact match
        - Compares hostnames (both original and cleaned versions)
        - Handles cases where seed device hostname was updated after connection
        
        Args:
            device_ip: IP address of the discovered neighbor
            device_hostname: Hostname of the discovered neighbor
            
        Returns:
            True if this neighbor is the seed device, False otherwise
        """
        if not self.seed_device_ip or not device_ip:
            return False
        
        # Check IP address match (primary identifier)
        if device_ip == self.seed_device_ip:
            return True
        
        # Check hostname matches (both original and current seed hostname)
        if device_hostname and self.seed_device_hostname:
            # Direct hostname match
            if device_hostname == self.seed_device_hostname:
                return True
            
            # Clean hostname comparison (remove domain suffixes)
            clean_neighbor = self._clean_device_name(device_hostname)
            clean_seed = self._clean_device_name(self.seed_device_hostname)
            if clean_neighbor and clean_seed and clean_neighbor == clean_seed:
                return True
        
        return False
    
    def _clean_device_name(self, device_name: str) -> str:
        """
        Clean device name for comparison by removing domain suffixes.
        
        Args:
            device_name: Original device name
            
        Returns:
            Cleaned device name without domain suffixes
        """
        if not device_name:
            return ""
        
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
        
        cleaned_name = device_name.strip()
        
        # Remove domain suffixes (case-insensitive)
        for suffix in domain_suffixes:
            if cleaned_name.lower().endswith(suffix.lower()):
                cleaned_name = cleaned_name[:-len(suffix)]
                break  # Only remove one suffix
        
        return cleaned_name.strip()
    
    def _get_device_hostname(self, connection, fallback_ip: str) -> str:
        """
        Get the actual hostname of the device with enhanced robustness.
        
        Uses multiple strategies to determine hostname:
        1. show hostname command
        2. SSH prompt extraction
        3. show running-config | include hostname
        4. show version | include hostname
        5. Enhanced prompt parsing with multiple attempts
        6. Netmiko find_prompt() method
        
        Args:
            connection: Active SSH connection
            fallback_ip: IP address to use if hostname cannot be determined
            
        Returns:
            Device hostname or IP address as fallback
        """
        hostname_candidates = []
        
        try:
            self.logger.debug(f"Starting enhanced hostname detection for {fallback_ip}")
            
            # Strategy 1: Try show hostname command with increased timeout
            try:
                self.logger.debug(f"Strategy 1: Attempting 'show hostname' for {fallback_ip}")
                hostname_output = self.ssh_manager.execute_command(connection, "show hostname", timeout=15)
                self.logger.debug(f"show hostname output: {repr(hostname_output)}")
                
                if hostname_output and hostname_output.strip():
                    # Clean the hostname output - remove control characters and extra whitespace
                    hostname = hostname_output.strip()
                    # Take only the first line and remove any non-printable characters
                    hostname = ''.join(char for char in hostname.split('\n')[0] if char.isprintable() and ord(char) >= 32).strip()
                    self.logger.debug(f"Cleaned hostname from show hostname: {repr(hostname)}")
                    
                    if self._validate_hostname(hostname, fallback_ip):
                        self.logger.info(f"Successfully extracted hostname from 'show hostname': {hostname}")
                        return hostname
                    else:
                        hostname_candidates.append(('show hostname', hostname))
            except Exception as e:
                self.logger.debug(f"Strategy 1 failed: {e}")
            
            # Strategy 2: Use netmiko's find_prompt() method for fresh prompt (PRIORITY - most reliable)
            try:
                self.logger.debug(f"Strategy 2: Using netmiko find_prompt() for {fallback_ip}")
                fresh_prompt = connection.find_prompt()
                self.logger.debug(f"Fresh prompt from find_prompt(): {repr(fresh_prompt)}")
                
                if fresh_prompt:
                    hostname = self._extract_hostname_from_prompt(fresh_prompt)
                    if hostname and self._validate_hostname(hostname, fallback_ip):
                        self.logger.info(f"Successfully extracted hostname from fresh prompt: {hostname}")
                        return hostname
                    elif hostname:
                        hostname_candidates.append(('fresh prompt', hostname))
            except Exception as e:
                self.logger.debug(f"Strategy 2 failed: {e}")
            
            # Strategy 3: Extract from current SSH prompt (base_prompt) - FALLBACK due to 16-char truncation
            try:
                self.logger.debug(f"Strategy 3: Extracting from SSH base_prompt for {fallback_ip}")
                prompt = getattr(connection, 'base_prompt', '')
                self.logger.debug(f"SSH base_prompt: {repr(prompt)}")
                
                if prompt:
                    hostname = self._extract_hostname_from_prompt(prompt)
                    # Log warning if base_prompt appears truncated
                    if hostname and len(hostname) == 16:
                        self.logger.warning(f"SSH base_prompt appears truncated at 16 characters: '{hostname}' - using as fallback only")
                    
                    if hostname and self._validate_hostname(hostname, fallback_ip):
                        self.logger.info(f"Successfully extracted hostname from SSH prompt: {hostname}")
                        return hostname
                    elif hostname:
                        hostname_candidates.append(('SSH prompt', hostname))
            except Exception as e:
                self.logger.debug(f"Strategy 3 failed: {e}")
            
            # Strategy 4: Try running-config hostname
            try:
                self.logger.debug(f"Strategy 4: Trying 'show running-config | include hostname' for {fallback_ip}")
                output = self.ssh_manager.execute_command(connection, "show running-config | include hostname", timeout=20)
                self.logger.debug(f"Running config hostname output: {repr(output)}")
                
                if output and 'hostname' in output.lower():
                    # Extract hostname from config line like "hostname DEVICE-NAME"
                    match = re.search(r'hostname\s+(\S+)', output, re.IGNORECASE)
                    if match:
                        hostname = match.group(1).strip()
                        hostname = ''.join(char for char in hostname if char.isprintable() and ord(char) >= 32).strip()
                        self.logger.debug(f"Extracted hostname from running config: {repr(hostname)}")
                        
                        if self._validate_hostname(hostname, fallback_ip):
                            self.logger.info(f"Successfully extracted hostname from running config: {hostname}")
                            return hostname
                        else:
                            hostname_candidates.append(('running config', hostname))
            except Exception as e:
                self.logger.debug(f"Strategy 4 failed: {e}")
            
            # Strategy 5: Try show version hostname
            try:
                self.logger.debug(f"Strategy 5: Trying 'show version | include hostname' for {fallback_ip}")
                output = self.ssh_manager.execute_command(connection, "show version | include hostname", timeout=20)
                self.logger.debug(f"Show version hostname output: {repr(output)}")
                
                if output and 'hostname' in output.lower():
                    # Extract hostname from version output
                    match = re.search(r'hostname[:\s]+(\S+)', output, re.IGNORECASE)
                    if match:
                        hostname = match.group(1).strip()
                        hostname = ''.join(char for char in hostname if char.isprintable() and ord(char) >= 32).strip()
                        self.logger.debug(f"Extracted hostname from show version: {repr(hostname)}")
                        
                        if self._validate_hostname(hostname, fallback_ip):
                            self.logger.info(f"Successfully extracted hostname from show version: {hostname}")
                            return hostname
                        else:
                            hostname_candidates.append(('show version', hostname))
            except Exception as e:
                self.logger.debug(f"Strategy 5 failed: {e}")
            
            # Strategy 6: If we have candidates, pick the best one
            if hostname_candidates:
                self.logger.debug(f"Evaluating hostname candidates: {hostname_candidates}")
                # Prefer longer, more descriptive hostnames
                best_candidate = max(hostname_candidates, key=lambda x: (len(x[1]), x[1].count('-')))
                hostname = best_candidate[1]
                
                # Apply relaxed validation for candidates
                if self._validate_hostname_relaxed(hostname, fallback_ip):
                    self.logger.info(f"Using best hostname candidate from {best_candidate[0]}: {hostname}")
                    return hostname
                    
        except Exception as e:
            self.logger.warning(f"Hostname detection failed for {fallback_ip}: {e}")
        
        # Final fallback to IP address
        self.logger.warning(f"All hostname detection strategies failed for {fallback_ip}, using IP address")
        return fallback_ip
    
    def _extract_hostname_from_prompt(self, prompt: str) -> str:
        """Extract hostname from a device prompt."""
        if not prompt:
            return ""
        
        # Remove common prompt characters and clean
        hostname = prompt.replace('#', '').replace('>', '').replace('(config)', '').strip()
        # Clean any control characters
        hostname = ''.join(char for char in hostname if char.isprintable() and ord(char) >= 32).strip()
        
        # Handle prompts with multiple parts (take the last meaningful part)
        if '(' in hostname:
            hostname = hostname.split('(')[0].strip()
        
        return hostname
    
    def _validate_hostname(self, hostname: str, fallback_ip: str) -> bool:
        """Strict hostname validation."""
        if not hostname or hostname == fallback_ip or len(hostname) <= 1:
            return False
        
        # Must not start with special characters
        if hostname.startswith(('^', '#', '>', '(', ')')):
            return False
        
        # Must contain alphanumeric characters (allowing hyphens, underscores, dots)
        if not hostname.replace('-', '').replace('_', '').replace('.', '').isalnum():
            return False
        
        # Must not be just numbers (likely an IP fragment)
        if hostname.replace('.', '').isdigit():
            return False
        
        return True
    
    def _validate_hostname_relaxed(self, hostname: str, fallback_ip: str) -> bool:
        """Relaxed hostname validation for candidate selection."""
        if not hostname or hostname == fallback_ip or len(hostname) <= 1:
            return False
        
        # Must not start with special characters
        if hostname.startswith(('^', '#', '>', '(', ')')):
            return False
        
        # Must contain at least some letters
        if not any(c.isalpha() for c in hostname):
            return False
        
        return True
    
    @profile_performance(operation="device_inventory_collection", include_context=True)
    def _collect_device_inventory(self, connection, hostname: str, device_ip: str, depth: int, 
                                connection_type: str = 'ssh', original_ip: str = None, 
                                connection_ip: str = None, address_resolution_result = None) -> Optional[DeviceInventory]:
        """
        Collect comprehensive device inventory information.
        
        This method attempts to collect additional device information but is designed
        to be resilient - failures in inventory collection will not prevent CDP discovery.
        
        Args:
            connection: Active SSH connection
            hostname: Device hostname
            device_ip: Device IP address
            depth: Discovery depth
            connection_type: Type of connection ('ssh' or 'telnet')
            original_ip: Original CDP-reported IP address
            connection_ip: IP address used for connection
            address_resolution_result: Result from address resolution
            
        Returns:
            DeviceInventory object with collected information, or basic inventory if collection fails
        """
        try:
            collection_time = datetime.now()
            
            # Set status based on connection type
            inventory_status = "TELNET" if connection_type == 'telnet' else "success"
            
            # Initialize inventory with basic info
            inventory = DeviceInventory(
                hostname=hostname,
                ip_address=device_ip,
                platform="",
                collection_timestamp=collection_time,
                depth=depth,
                status=inventory_status,
                # Initialize DNS and address resolution fields
                original_cdp_ip=original_ip or device_ip,
                resolved_connection_ip=connection_ip or device_ip,
                address_resolution_reason=address_resolution_result.resolution_reason if address_resolution_result else "No address resolution performed"
            )
            
            # Perform DNS verification if enabled
            if self.dns_verifier:
                try:
                    # Use connection_ip for DNS verification (the IP we actually connected to)
                    dns_result = self.dns_verifier.verify_device_dns(hostname, connection_ip or device_ip)
                    
                    # Update DNS verification fields
                    inventory.dns_forward_status = dns_result.forward_lookup['status']
                    inventory.dns_reverse_status = dns_result.reverse_lookup['status']
                    inventory.dns_forward_error = dns_result.forward_lookup.get('error_message', '')
                    inventory.dns_reverse_error = dns_result.reverse_lookup.get('error_message', '')
                    
                    # Update detailed DNS results
                    inventory.dns_forward_resolved_ips = dns_result.forward_lookup.get('resolved_ips', [])
                    inventory.dns_forward_response_time_ms = dns_result.forward_lookup.get('response_time_ms', 0.0)
                    inventory.dns_reverse_resolved_hostname = dns_result.reverse_lookup.get('resolved_hostname', '')
                    inventory.dns_reverse_response_time_ms = dns_result.reverse_lookup.get('response_time_ms', 0.0)
                    
                    self.logger.debug(f"DNS verification completed for {hostname} using connection IP {connection_ip or device_ip}: "
                                    f"Forward={inventory.dns_forward_status}, Reverse={inventory.dns_reverse_status}")
                    
                except Exception as e:
                    self.logger.warning(f"DNS verification failed for {hostname}: {e}")
                    inventory.dns_forward_status = "FAIL"
                    inventory.dns_reverse_status = "FAIL"
                    inventory.dns_forward_error = f"DNS verification error: {str(e)}"
                    inventory.dns_reverse_error = f"DNS verification error: {str(e)}"
                    inventory.dns_forward_resolved_ips = []
                    inventory.dns_forward_response_time_ms = 0.0
                    inventory.dns_reverse_resolved_hostname = ""
                    inventory.dns_reverse_response_time_ms = 0.0
            
            # Try to get show version output for comprehensive device info
            try:
                # Use a more robust command execution for version info
                # Enable command verification and use a longer timeout for reliability
                version_output = connection.send_command(
                    "show version", 
                    read_timeout=30,
                    cmd_verify=True,  # Enable verification for critical commands
                    expect_string=r'#'  # Ensure we wait for the prompt
                )
                if version_output and version_output.strip():
                    # Store the raw version output for potential reuse
                    inventory._version_output = version_output
                    inventory = self._parse_version_info(inventory, version_output)
                    self.logger.debug(f"Successfully parsed version info for {hostname}")
                else:
                    self.logger.debug(f"No version output received for {hostname}")
            except Exception as e:
                self.logger.debug(f"Failed to get version info for {hostname}: {str(e)}")
                # Try alternative approach with direct SSH manager call
                try:
                    version_output = self.ssh_manager.execute_command(connection, "show version", timeout=30)
                    if version_output and version_output.strip():
                        inventory._version_output = version_output
                        inventory = self._parse_version_info(inventory, version_output)
                        self.logger.debug(f"Successfully parsed version info for {hostname} (retry)")
                    else:
                        self.logger.debug(f"No version output received for {hostname} (retry)")
                except Exception as e2:
                    self.logger.debug(f"Failed to get version info for {hostname} (retry): {str(e2)}")
            
            # Try to get uptime information (non-critical)
            try:
                # Try multiple approaches to get uptime
                uptime_output = None
                
                # First try: show version | include uptime
                try:
                    uptime_output = connection.send_command(
                        "show version | include uptime", 
                        read_timeout=15,
                        cmd_verify=True
                    )
                except:
                    pass
                
                # Second try: show version | include Uptime (capital U)
                if not uptime_output or not uptime_output.strip():
                    try:
                        uptime_output = connection.send_command(
                            "show version | include Uptime", 
                            read_timeout=15,
                            cmd_verify=True
                        )
                    except:
                        pass
                
                # Third try: extract from full show version if we have it
                if not uptime_output or not uptime_output.strip():
                    if hasattr(inventory, '_version_output') and inventory._version_output:
                        uptime_match = re.search(r'uptime is (.+)', inventory._version_output, re.IGNORECASE)
                        if uptime_match:
                            uptime_output = uptime_match.group(1)
                
                if uptime_output and uptime_output.strip():
                    inventory.uptime = uptime_output.strip()
                    self.logger.debug(f"Successfully collected uptime for {hostname}")
                    
            except Exception as e:
                self.logger.debug(f"Failed to get uptime for {hostname}: {str(e)}")
            
            # Try to get VTP version information (non-critical)
            try:
                vtp_output = None
                
                # First try: show vtp status
                try:
                    vtp_output = connection.send_command(
                        "show vtp status", 
                        read_timeout=15,
                        cmd_verify=True
                    )
                except:
                    pass
                
                # Second try: show vtp version (alternative command)
                if not vtp_output or not vtp_output.strip():
                    try:
                        vtp_output = connection.send_command(
                            "show vtp version", 
                            read_timeout=15,
                            cmd_verify=True
                        )
                    except:
                        pass
                
                if vtp_output and vtp_output.strip():
                    # Parse VTP version from output
                    vtp_version = self._parse_vtp_version(vtp_output)
                    if vtp_version:
                        inventory.vtp_version = vtp_version
                        self.logger.debug(f"Successfully collected VTP version for {hostname}: {vtp_version}")
                    else:
                        self.logger.debug(f"Could not parse VTP version from output for {hostname}")
                else:
                    self.logger.debug(f"No VTP output received for {hostname}")
                    
            except Exception as e:
                self.logger.debug(f"Failed to get VTP version for {hostname}: {str(e)}")
            
            self.logger.debug(f"Device inventory collection completed for {hostname} ({device_ip})")
            return inventory
            
        except Exception as e:
            self.logger.warning(f"Device inventory collection failed for {device_ip}: {str(e)}")
            # Return basic inventory with error status instead of None
            fallback_status = "TELNET" if connection_type == 'telnet' else "inventory_failed"
            return DeviceInventory(
                hostname=hostname,
                ip_address=device_ip,
                platform="unknown",
                collection_timestamp=datetime.now(),
                depth=depth,
                status=fallback_status,
                original_cdp_ip=original_ip or device_ip,
                resolved_connection_ip=connection_ip or device_ip,
                address_resolution_reason=address_resolution_result.resolution_reason if address_resolution_result else "No address resolution performed"
            )
    
    def _parse_version_info(self, inventory: DeviceInventory, version_output: str) -> DeviceInventory:
        """
        Parse show version output to extract device information.
        
        Args:
            inventory: DeviceInventory object to populate
            version_output: Output from show version command
            
        Returns:
            Updated DeviceInventory object
        """
        try:
            # Extract platform/hardware model
            platform_patterns = [
                r'cisco\s+(\S+)\s+\(',
                r'Model number\s*:\s*(\S+)',
                r'Hardware:\s*(\S+)',
                r'cisco\s+(\S+)\s+processor'
            ]
            
            for pattern in platform_patterns:
                match = re.search(pattern, version_output, re.IGNORECASE)
                if match:
                    inventory.platform = match.group(1)
                    break
            
            # Extract IOS version and software version (both fields)
            ios_patterns = [
                r'Cisco IOS Software.*Version\s+([^,\s]+)',
                r'IOS.*Version\s+([^,\s]+)',
                r'System version:\s*([^\s,]+)'
            ]
            
            for pattern in ios_patterns:
                match = re.search(pattern, version_output, re.IGNORECASE)
                if match:
                    version = match.group(1)
                    inventory.ios_version = version
                    inventory.software_version = version  # New field - same as ios_version
                    break
            
            # If no IOS version found, try broader software version patterns
            if not inventory.software_version:
                software_patterns = [
                    r'Software\s+Version\s+([^\s,]+)',
                    r'Version\s+([^\s,]+)',
                    r'SW Version\s+([^\s,]+)'
                ]
                
                for pattern in software_patterns:
                    match = re.search(pattern, version_output, re.IGNORECASE)
                    if match:
                        inventory.software_version = match.group(1)
                        break
            
            # Extract serial number
            serial_patterns = [
                r'Processor board ID\s+(\S+)',
                r'System serial number\s*:\s*(\S+)',
                r'Serial Number:\s*(\S+)'
            ]
            
            for pattern in serial_patterns:
                match = re.search(pattern, version_output, re.IGNORECASE)
                if match:
                    inventory.serial_number = match.group(1)
                    break
            
            # Extract hardware model
            model_patterns = [
                r'cisco\s+(\S+)\s+\([^)]+\)\s+processor',
                r'Model number\s*:\s*(\S+)',
                r'Hardware:\s*(\S+)'
            ]
            
            for pattern in model_patterns:
                match = re.search(pattern, version_output, re.IGNORECASE)
                if match:
                    inventory.hardware_model = match.group(1)
                    break
            
            # Extract last reboot/restart information (multiple fields)
            reboot_patterns = [
                r'System restarted at\s+([^,\n]+)',
                r'Last reload time:\s*([^\n]+)',
                r'System returned to ROM by\s+([^\n]+)'
            ]
            
            for pattern in reboot_patterns:
                match = re.search(pattern, version_output, re.IGNORECASE)
                if match:
                    restart_info = match.group(1).strip()
                    inventory.last_reboot_time = restart_info
                    inventory.system_restart_time = restart_info  # New field - same as last_reboot_time
                    break
            
            # Extract reboot/reload reason (multiple fields)
            reason_patterns = [
                r'System returned to ROM by\s+([^\n]+)',
                r'Last reload reason:\s*([^\n]+)',
                r'Reload reason:\s*([^\n]+)',
                r'System image file is\s+"([^"]+)".*\n.*Last reload reason:\s*([^\n]+)',
                r'Reload Reason:\s*([^\n]+)'
            ]
            
            for pattern in reason_patterns:
                match = re.search(pattern, version_output, re.IGNORECASE | re.MULTILINE)
                if match:
                    if match.lastindex == 2:  # Pattern with two groups
                        reason = match.group(2).strip()
                    else:
                        reason = match.group(1).strip()
                    inventory.reboot_reason = reason
                    inventory.last_reload_reason = reason  # New field - same as reboot_reason
                    break
            
            # If no specific reload reason found, try to extract from "returned to ROM by" lines
            if not inventory.last_reload_reason:
                rom_patterns = [
                    r'returned to ROM by\s+([^\n]+)',
                    r'ROM by\s+([^\n]+)'
                ]
                
                for pattern in rom_patterns:
                    match = re.search(pattern, version_output, re.IGNORECASE)
                    if match:
                        reason = match.group(1).strip()
                        inventory.last_reload_reason = reason
                        if not inventory.reboot_reason:
                            inventory.reboot_reason = reason
                        break
            
            return inventory
            
        except Exception as e:
            self.logger.debug(f"Error parsing version info: {str(e)}")
            return inventory
    
    def _parse_vtp_version(self, vtp_output: str) -> str:
        """
        Parse VTP version from show vtp status or show vtp version output.
        
        Args:
            vtp_output: Output from show vtp status or show vtp version command
            
        Returns:
            VTP version string if found, empty string otherwise
        """
        try:
            # First check if VTP is disabled or in special modes (higher priority)
            if re.search(r'VTP\s+Operating\s+Mode\s*:\s*Transparent', vtp_output, re.IGNORECASE):
                return "Transparent"
            elif re.search(r'VTP\s+Operating\s+Mode\s*:\s*Off', vtp_output, re.IGNORECASE):
                return "Off"
            elif re.search(r'VTP\s+is\s+disabled', vtp_output, re.IGNORECASE):
                return "Disabled"
            elif re.search(r'VTP\s+not\s+enabled', vtp_output, re.IGNORECASE):
                return "Not Enabled"
            
            # Then look for version numbers (only if not in special modes)
            vtp_patterns = [
                r'VTP Version\s*:\s*(\d+)',
                r'VTP version\s*:\s*(\d+)',
                r'VTP Version\s+(\d+)',
                r'Version\s*:\s*(\d+)',
                r'VTP\s+version\s+running\s*:\s*(\d+)',
                r'VTP\s+Version\s+Number\s*:\s*(\d+)'
            ]
            
            for pattern in vtp_patterns:
                match = re.search(pattern, vtp_output, re.IGNORECASE)
                if match:
                    vtp_version = match.group(1)
                    self.logger.debug(f"Found VTP version: {vtp_version}")
                    return vtp_version
            
            self.logger.debug("No VTP version found in output")
            return ""
            
        except Exception as e:
            self.logger.debug(f"Error parsing VTP version: {str(e)}")
            return ""
    
    def _create_failed_link(self, device: DeviceInfo, error_type: str) -> None:
        """
        Create a network link entry for a failed device connection.
        
        Args:
            device: DeviceInfo for the failed device
            error_type: Type of error that occurred
        """
        failed_link = NetworkLink(
            local_device=device.hostname,
            local_interface="",
            neighbor_device_id="",
            neighbor_ip_address="",
            neighbor_platform="",
            neighbor_interface="",
            capabilities="",
            holdtime=0,
            depth=device.depth,
            collection_timestamp=datetime.now(),
            status=error_type
        )
        self.discovered_links.append(failed_link)
    
    def _classify_error(self, exception: Exception) -> str:
        """
        Classify exception into standard error types for consistent error reporting.
        
        Provides detailed error classification to help with troubleshooting and
        to ensure consistent error status reporting in Excel output.
        
        Args:
            exception: Exception that occurred
            
        Returns:
            Standardized error type string
        """
        error_str = str(exception).lower()
        exception_type = type(exception).__name__.lower()
        
        # Authentication-related errors
        if ('authentication' in error_str or 'auth' in error_str or 
            'permission denied' in error_str or 'access denied' in error_str or
            'invalid credentials' in error_str or 'login failed' in error_str):
            return "auth_failed"
        
        # Timeout-related errors
        if ('timeout' in error_str or 'timed out' in error_str or 
            'connection timeout' in error_str or 'read timeout' in error_str or
            'netmikotimeout' in exception_type):
            return "timeout"
        
        # Network connectivity errors
        if ('unreachable' in error_str or 'no route' in error_str or 
            'network is unreachable' in error_str or 'host unreachable' in error_str or
            'connection refused' in error_str or 'connection reset' in error_str):
            return "unreachable"
        
        # General connection errors
        if ('connection' in error_str or 'connect' in error_str or
            'socket' in error_str or 'ssh' in error_str):
            return "connection_failed"
        
        # CDP-specific errors
        if ('cdp' in error_str or 'no neighbors' in error_str):
            return "cdp_failed"
        
        # Platform/command errors
        if ('command not found' in error_str or 'invalid command' in error_str or
            'unrecognized command' in error_str):
            return "command_failed"
        
        # Default for unclassified errors
        self.logger.debug(f"Unclassified error type: {exception_type}, message: {error_str}")
        return "unknown_error"
    
    def get_discovery_summary(self) -> Dict[str, any]:
        """
        Get a summary of the discovery process for reporting and diagnostics.
        
        Returns:
            Dictionary containing discovery statistics and error summary
        """
        total_devices = len(self.visited_devices) + len(self.failed_devices)
        
        # Count error types
        error_counts = {}
        for error_type in self.failed_devices.values():
            error_counts[error_type] = error_counts.get(error_type, 0) + 1
        
        # Count links by depth
        depth_counts = {}
        for link in self.discovered_links:
            if link.status == "success":
                depth = link.depth
                depth_counts[depth] = depth_counts.get(depth, 0) + 1
        
        return {
            'total_devices_processed': total_devices,
            'successful_devices': len(self.visited_devices),
            'failed_devices': len(self.failed_devices),
            'total_links_discovered': len([l for l in self.discovered_links if l.status == "success"]),
            'total_failed_links': len([l for l in self.discovered_links if l.status != "success"]),
            'max_depth_reached': max(depth_counts.keys()) if depth_counts else 0,
            'links_by_depth': depth_counts,
            'error_types': error_counts,
            'failed_device_details': dict(self.failed_devices)
        }
    
    def _resolve_device_name(self, device_name: str) -> Optional[str]:
        """
        Resolve device name to IP address using DNS lookup.
        
        Implements requirement 7.8: DNS lookup for device names to IP addresses.
        
        Args:
            device_name: Device hostname to resolve
            
        Returns:
            Resolved IP address or None if resolution fails
        """
        if not device_name or not isinstance(device_name, str):
            return None
        
        # Clean up device name (remove domain suffixes if present)
        clean_name = device_name.strip()
        
        # If it's already an IP address, return as-is
        if self._is_valid_ip_address(clean_name):
            self.logger.debug(f"Device name {clean_name} is already an IP address")
            return clean_name
        
        try:
            self.logger.debug(f"Attempting DNS resolution for device: {clean_name}")
            ip_address = socket.gethostbyname(clean_name)
            self.logger.debug(f"Successfully resolved {clean_name} to {ip_address}")
            return ip_address
            
        except socket.gaierror as e:
            self.logger.debug(f"DNS resolution failed for {clean_name}: {e}")
            return None
        except Exception as e:
            self.logger.debug(f"Unexpected error during DNS resolution for {clean_name}: {e}")
            return None
    
    # Memory optimization methods for Task 3.2.2
    
    def get_links_generator(self):
        """
        Generator for discovered links to reduce memory usage for large networks.
        
        Returns:
            Generator yielding NetworkLink objects
        """
        for link in self.discovered_links:
            yield link
    
    def get_inventory_generator(self):
        """
        Generator for device inventory to reduce memory usage for large networks.
        
        Returns:
            Generator yielding DeviceInventory objects
        """
        for inventory in self.device_inventory:
            yield inventory
    
    def get_successful_links_generator(self):
        """
        Generator for successful links only, filtering out failed connections.
        
        Returns:
            Generator yielding successful NetworkLink objects
        """
        for link in self.discovered_links:
            if link.status == "success":
                yield link
    
    def optimize_memory_usage(self):
        """
        Optimize memory usage by implementing lazy loading and garbage collection.
        
        This method should be called periodically during large network discoveries
        to prevent memory bloat.
        """
        import gc
        
        # Force garbage collection
        collected = gc.collect()
        self.logger.debug(f"Garbage collection freed {collected} objects")
        
        # Clear generator caches if they exist
        self._link_generator_cache = None
        self._inventory_generator_cache = None
        
        # Optimize data structures by removing duplicates and compacting
        self._compact_data_structures()
    
    def _compact_data_structures(self):
        """
        Compact internal data structures to reduce memory footprint.
        """
        # Remove duplicate links (can happen in complex topologies)
        seen_links = set()
        unique_links = []
        
        for link in self.discovered_links:
            link_key = (link.local_device, link.local_interface, 
                       link.neighbor_device_id, link.neighbor_ip_address)
            if link_key not in seen_links:
                seen_links.add(link_key)
                unique_links.append(link)
        
        if len(unique_links) < len(self.discovered_links):
            removed_count = len(self.discovered_links) - len(unique_links)
            self.discovered_links = unique_links
            self.logger.debug(f"Removed {removed_count} duplicate network links")
        
        # Remove duplicate inventory entries
        seen_inventory = set()
        unique_inventory = []
        
        for inventory in self.device_inventory:
            inventory_key = (inventory.hostname, inventory.ip_address)
            if inventory_key not in seen_inventory:
                seen_inventory.add(inventory_key)
                unique_inventory.append(inventory)
        
        if len(unique_inventory) < len(self.device_inventory):
            removed_count = len(self.device_inventory) - len(unique_inventory)
            self.device_inventory = unique_inventory
            self.logger.debug(f"Removed {removed_count} duplicate inventory entries")
    
    def get_memory_usage_stats(self):
        """
        Get current memory usage statistics for monitoring.
        
        Returns:
            Dictionary with memory usage information
        """
        import sys
        
        stats = {
            'visited_devices_count': len(self.visited_devices),
            'device_queue_size': len(self.device_queue),
            'discovered_links_count': len(self.discovered_links),
            'device_inventory_count': len(self.device_inventory),
            'failed_devices_count': len(self.failed_devices),
        }
        
        # Calculate approximate memory usage
        try:
            stats['visited_devices_memory'] = sys.getsizeof(self.visited_devices)
            stats['device_queue_memory'] = sys.getsizeof(self.device_queue)
            stats['discovered_links_memory'] = sys.getsizeof(self.discovered_links)
            stats['device_inventory_memory'] = sys.getsizeof(self.device_inventory)
            stats['failed_devices_memory'] = sys.getsizeof(self.failed_devices)
            
            stats['total_estimated_memory'] = (
                stats['visited_devices_memory'] +
                stats['device_queue_memory'] +
                stats['discovered_links_memory'] +
                stats['device_inventory_memory'] +
                stats['failed_devices_memory']
            )
        except Exception as e:
            self.logger.debug(f"Could not calculate memory usage: {e}")
            stats['memory_calculation_error'] = str(e)
        
        return stats