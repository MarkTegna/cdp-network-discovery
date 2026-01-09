"""
Database Manager Module

This module provides high-level database management functionality for
network topology data, including incremental updates and data synchronization.

Author: Mark Oldham
"""

import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Set
from pathlib import Path

from .topology_db import TopologyDatabase, NetworkDevice, NetworkConnection
from ..network.network_walker import NetworkLink, DeviceInventory
from ..utils.performance_profiler import profile_performance, PerformanceContext
from ..logging_config import log_error_with_context


class DatabaseManager:
    """High-level database manager for network topology data."""
    
    def __init__(self, db_path: str = "network_topology.db"):
        """Initialize database manager.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db = TopologyDatabase(db_path)
        self.logger = logging.getLogger(__name__)
        
    @profile_performance(operation="discovery_import", include_context=True)
    def import_discovery_results(self, links: List[NetworkLink], 
                               inventory: List[DeviceInventory],
                               session_id: str = None) -> Dict[str, int]:
        """Import discovery results into database.
        
        Args:
            links: List of discovered network links
            inventory: List of device inventory data
            session_id: Optional discovery session identifier
            
        Returns:
            Dictionary with import statistics
        """
        stats = {
            'devices_imported': 0,
            'connections_imported': 0,
            'devices_updated': 0,
            'connections_updated': 0,
            'errors': 0
        }
        
        try:
            # Import device inventory first
            device_map = {}
            for device_inv in inventory:
                try:
                    device = self._inventory_to_device(device_inv)
                    device_map[device.device_id] = device
                    
                    # Check if device exists
                    existing = self.db.get_device(device.device_id)
                    if existing:
                        stats['devices_updated'] += 1
                    else:
                        stats['devices_imported'] += 1
                    
                    if self.db.upsert_device(device):
                        self.logger.debug(f"Imported device: {device.device_id}")
                    else:
                        stats['errors'] += 1
                        
                except Exception as e:
                    self.logger.warning(f"Failed to import device inventory: {e}")
                    stats['errors'] += 1
            
            # Import network connections
            for link in links:
                try:
                    if link.status != "success":
                        continue  # Skip failed connections
                    
                    connection = self._link_to_connection(link)
                    
                    # Ensure both devices exist in database
                    if link.local_device not in device_map:
                        # Create minimal device entry for local device
                        local_device = NetworkDevice(
                            device_id=link.local_device,
                            hostname=link.local_device,
                            ip_address="unknown",
                            platform="unknown",
                            last_seen=link.collection_timestamp,
                            discovery_depth=link.depth
                        )
                        self.db.upsert_device(local_device)
                        device_map[link.local_device] = local_device
                    
                    if link.neighbor_device_id not in device_map:
                        # Create minimal device entry for neighbor
                        neighbor_device = NetworkDevice(
                            device_id=link.neighbor_device_id,
                            hostname=link.neighbor_device_id,
                            ip_address=link.neighbor_ip_address,
                            platform=link.neighbor_platform,
                            capabilities=link.capabilities,
                            last_seen=link.collection_timestamp,
                            discovery_depth=link.depth + 1
                        )
                        self.db.upsert_device(neighbor_device)
                        device_map[link.neighbor_device_id] = neighbor_device
                    
                    # Check if connection exists
                    existing_connections = self.db.get_connections(device_id=connection.source_device_id)
                    connection_exists = any(
                        c.connection_id == connection.connection_id for c in existing_connections
                    )
                    
                    if connection_exists:
                        stats['connections_updated'] += 1
                    else:
                        stats['connections_imported'] += 1
                    
                    if self.db.upsert_connection(connection):
                        self.logger.debug(f"Imported connection: {connection.connection_id}")
                    else:
                        stats['errors'] += 1
                        
                except Exception as e:
                    self.logger.warning(f"Failed to import network link: {e}")
                    stats['errors'] += 1
            
            self.logger.info(f"Discovery import completed: {stats}")
            return stats
            
        except Exception as e:
            log_error_with_context(
                self.logger, "discovery_import",
                "Failed to import discovery results",
                e, {"session_id": session_id}
            )
            stats['errors'] += 1
            return stats
    
    def _inventory_to_device(self, inventory: DeviceInventory) -> NetworkDevice:
        """Convert DeviceInventory to NetworkDevice."""
        return NetworkDevice(
            device_id=inventory.hostname,
            hostname=inventory.hostname,
            ip_address=inventory.ip_address,
            platform=inventory.platform,
            ios_version=inventory.ios_version,
            hardware_model=inventory.hardware_model,
            serial_number=inventory.serial_number,
            capabilities=inventory.capabilities,
            uptime=inventory.uptime,
            last_seen=inventory.collection_timestamp or datetime.now(),
            discovery_depth=inventory.depth,
            status="active" if inventory.status == "success" else "inactive",
            metadata={
                'last_reboot_time': inventory.last_reboot_time,
                'reboot_reason': inventory.reboot_reason,
                'last_reload_reason': inventory.last_reload_reason,
                'system_restart_time': inventory.system_restart_time,
                'software_version': inventory.software_version,
                'vtp_version': inventory.vtp_version,
                'original_status': inventory.status
            }
        )
    
    def _link_to_connection(self, link: NetworkLink) -> NetworkConnection:
        """Convert NetworkLink to NetworkConnection."""
        connection_id = f"{link.local_device}_{link.local_interface}_{link.neighbor_device_id}_{link.neighbor_interface}"
        
        return NetworkConnection(
            connection_id=connection_id,
            source_device_id=link.local_device,
            target_device_id=link.neighbor_device_id,
            source_interface=link.local_interface,
            target_interface=link.neighbor_interface,
            connection_type="cdp",
            discovered_at=link.collection_timestamp,
            last_verified=link.collection_timestamp,
            status="active",
            metadata={
                'neighbor_ip': link.neighbor_ip_address,
                'neighbor_platform': link.neighbor_platform,
                'capabilities': link.capabilities,
                'holdtime': link.holdtime,
                'discovery_depth': link.depth,
                'original_status': link.status
            }
        )
    
    @profile_performance(operation="incremental_update")
    def perform_incremental_update(self, new_links: List[NetworkLink],
                                 new_inventory: List[DeviceInventory]) -> Dict[str, Any]:
        """Perform incremental update of topology data.
        
        Args:
            new_links: New network links discovered
            new_inventory: New device inventory data
            
        Returns:
            Dictionary with update statistics and changes
        """
        update_stats = {
            'new_devices': 0,
            'updated_devices': 0,
            'new_connections': 0,
            'updated_connections': 0,
            'stale_connections': 0,
            'changes_detected': []
        }
        
        try:
            # Get current timestamp for this update
            update_time = datetime.now()
            
            # Track devices seen in this update
            devices_seen = set()
            connections_seen = set()
            
            # Process device inventory updates
            for device_inv in new_inventory:
                devices_seen.add(device_inv.hostname)
                
                existing_device = self.db.get_device(device_inv.hostname)
                new_device = self._inventory_to_device(device_inv)
                new_device.last_seen = update_time
                
                if existing_device:
                    # Check for changes
                    changes = self._detect_device_changes(existing_device, new_device)
                    if changes:
                        update_stats['changes_detected'].extend(changes)
                        update_stats['updated_devices'] += 1
                    else:
                        # Update last_seen even if no other changes
                        new_device = existing_device
                        new_device.last_seen = update_time
                else:
                    update_stats['new_devices'] += 1
                    update_stats['changes_detected'].append({
                        'type': 'new_device',
                        'device_id': new_device.device_id,
                        'timestamp': update_time
                    })
                
                self.db.upsert_device(new_device)
            
            # Process connection updates
            for link in new_links:
                if link.status != "success":
                    continue
                
                connection = self._link_to_connection(link)
                connection.last_verified = update_time
                connections_seen.add(connection.connection_id)
                
                existing_connections = self.db.get_connections(device_id=connection.source_device_id)
                existing_connection = next(
                    (c for c in existing_connections if c.connection_id == connection.connection_id),
                    None
                )
                
                if existing_connection:
                    # Check for changes
                    changes = self._detect_connection_changes(existing_connection, connection)
                    if changes:
                        update_stats['changes_detected'].extend(changes)
                        update_stats['updated_connections'] += 1
                else:
                    update_stats['new_connections'] += 1
                    update_stats['changes_detected'].append({
                        'type': 'new_connection',
                        'connection_id': connection.connection_id,
                        'source': connection.source_device_id,
                        'target': connection.target_device_id,
                        'timestamp': update_time
                    })
                
                self.db.upsert_connection(connection)
            
            # Mark stale connections (not seen in this update)
            stale_threshold = update_time.replace(hour=update_time.hour - 1)  # 1 hour threshold
            all_connections = self.db.get_connections(status="active")
            
            for conn in all_connections:
                if (conn.connection_id not in connections_seen and 
                    conn.last_verified < stale_threshold):
                    # Mark as stale but don't delete yet
                    conn.status = "stale"
                    conn.metadata = conn.metadata or {}
                    conn.metadata['marked_stale_at'] = update_time.isoformat()
                    
                    self.db.upsert_connection(conn)
                    update_stats['stale_connections'] += 1
                    update_stats['changes_detected'].append({
                        'type': 'stale_connection',
                        'connection_id': conn.connection_id,
                        'timestamp': update_time
                    })
            
            self.logger.info(f"Incremental update completed: {update_stats}")
            return update_stats
            
        except Exception as e:
            log_error_with_context(
                self.logger, "incremental_update",
                "Failed to perform incremental update",
                e, {}
            )
            return update_stats
    
    def _detect_device_changes(self, old_device: NetworkDevice, 
                             new_device: NetworkDevice) -> List[Dict[str, Any]]:
        """Detect changes between old and new device data."""
        changes = []
        
        # Check for significant field changes
        fields_to_check = [
            'ip_address', 'platform', 'ios_version', 'hardware_model',
            'serial_number', 'capabilities', 'status'
        ]
        
        for field in fields_to_check:
            old_value = getattr(old_device, field, "")
            new_value = getattr(new_device, field, "")
            
            if old_value != new_value:
                changes.append({
                    'type': 'device_field_change',
                    'device_id': old_device.device_id,
                    'field': field,
                    'old_value': old_value,
                    'new_value': new_value,
                    'timestamp': datetime.now()
                })
        
        return changes
    
    def _detect_connection_changes(self, old_conn: NetworkConnection,
                                 new_conn: NetworkConnection) -> List[Dict[str, Any]]:
        """Detect changes between old and new connection data."""
        changes = []
        
        # Check for interface changes (rare but possible)
        if (old_conn.source_interface != new_conn.source_interface or
            old_conn.target_interface != new_conn.target_interface):
            changes.append({
                'type': 'connection_interface_change',
                'connection_id': old_conn.connection_id,
                'old_source_interface': old_conn.source_interface,
                'new_source_interface': new_conn.source_interface,
                'old_target_interface': old_conn.target_interface,
                'new_target_interface': new_conn.target_interface,
                'timestamp': datetime.now()
            })
        
        # Check for status changes
        if old_conn.status != new_conn.status:
            changes.append({
                'type': 'connection_status_change',
                'connection_id': old_conn.connection_id,
                'old_status': old_conn.status,
                'new_status': new_conn.status,
                'timestamp': datetime.now()
            })
        
        return changes
    
    @profile_performance(operation="topology_analysis")
    def analyze_topology(self) -> Dict[str, Any]:
        """Analyze current network topology for insights.
        
        Returns:
            Dictionary containing topology analysis results
        """
        try:
            analysis = {
                'device_summary': {},
                'connection_summary': {},
                'topology_metrics': {},
                'potential_issues': []
            }
            
            # Get all active devices and connections
            devices = self.db.get_devices(status="active")
            connections = self.db.get_connections(status="active")
            
            # Device analysis
            platform_counts = {}
            depth_distribution = {}
            
            for device in devices:
                # Platform distribution
                platform = device.platform or "unknown"
                platform_counts[platform] = platform_counts.get(platform, 0) + 1
                
                # Depth distribution
                depth = device.discovery_depth
                depth_distribution[depth] = depth_distribution.get(depth, 0) + 1
            
            analysis['device_summary'] = {
                'total_devices': len(devices),
                'platform_distribution': platform_counts,
                'depth_distribution': depth_distribution
            }
            
            # Connection analysis
            device_connectivity = {}  # device_id -> connection_count
            
            for conn in connections:
                # Count connections per device
                source = conn.source_device_id
                target = conn.target_device_id
                
                device_connectivity[source] = device_connectivity.get(source, 0) + 1
                device_connectivity[target] = device_connectivity.get(target, 0) + 1
            
            # Find highly connected devices (potential core devices)
            highly_connected = [
                (device_id, count) for device_id, count in device_connectivity.items()
                if count > 10  # Threshold for "highly connected"
            ]
            highly_connected.sort(key=lambda x: x[1], reverse=True)
            
            # Find isolated devices (potential issues)
            isolated_devices = [
                device.device_id for device in devices
                if device_connectivity.get(device.device_id, 0) == 0
            ]
            
            analysis['connection_summary'] = {
                'total_connections': len(connections),
                'highly_connected_devices': highly_connected[:10],  # Top 10
                'isolated_devices': isolated_devices
            }
            
            # Topology metrics
            if devices:
                avg_connections = sum(device_connectivity.values()) / len(devices)
                max_connections = max(device_connectivity.values()) if device_connectivity else 0
            else:
                avg_connections = 0
                max_connections = 0
            
            analysis['topology_metrics'] = {
                'average_connections_per_device': round(avg_connections, 2),
                'max_connections_per_device': max_connections,
                'network_diameter': max(depth_distribution.keys()) if depth_distribution else 0
            }
            
            # Identify potential issues
            if isolated_devices:
                analysis['potential_issues'].append({
                    'type': 'isolated_devices',
                    'count': len(isolated_devices),
                    'description': f"{len(isolated_devices)} devices have no CDP connections"
                })
            
            if len(highly_connected) > 0:
                top_device = highly_connected[0]
                if top_device[1] > 50:  # Very high connection count
                    analysis['potential_issues'].append({
                        'type': 'potential_bottleneck',
                        'device': top_device[0],
                        'connections': top_device[1],
                        'description': f"Device {top_device[0]} has {top_device[1]} connections (potential bottleneck)"
                    })
            
            return analysis
            
        except Exception as e:
            log_error_with_context(
                self.logger, "topology_analysis",
                "Failed to analyze topology",
                e, {}
            )
            return {}
    
    def get_database_health(self) -> Dict[str, Any]:
        """Get database health and performance metrics.
        
        Returns:
            Dictionary containing database health information
        """
        try:
            health = {
                'status': 'healthy',
                'statistics': self.db.get_database_stats(),
                'performance_metrics': {},
                'recommendations': []
            }
            
            stats = health['statistics']
            
            # Check database size
            db_size_mb = stats.get('database_size_bytes', 0) / (1024 * 1024)
            health['performance_metrics']['database_size_mb'] = round(db_size_mb, 2)
            
            if db_size_mb > 1000:  # > 1GB
                health['recommendations'].append(
                    "Consider archiving old data - database size is over 1GB"
                )
            
            # Check data freshness
            devices = self.db.get_devices(limit=1)
            if devices:
                last_update = devices[0].last_seen
                hours_since_update = (datetime.now() - last_update).total_seconds() / 3600
                health['performance_metrics']['hours_since_last_update'] = round(hours_since_update, 1)
                
                if hours_since_update > 24:
                    health['status'] = 'warning'
                    health['recommendations'].append(
                        f"Data is {round(hours_since_update, 1)} hours old - consider running discovery"
                    )
            
            # Check for data consistency
            total_devices = stats.get('total_devices', 0)
            total_connections = stats.get('total_connections', 0)
            
            if total_connections > 0 and total_devices > 0:
                conn_to_device_ratio = total_connections / total_devices
                health['performance_metrics']['connections_per_device'] = round(conn_to_device_ratio, 2)
                
                if conn_to_device_ratio < 0.5:
                    health['recommendations'].append(
                        "Low connection-to-device ratio - topology may be incomplete"
                    )
            
            return health
            
        except Exception as e:
            return {
                'status': 'error',
                'error': str(e),
                'statistics': {},
                'performance_metrics': {},
                'recommendations': ['Database health check failed - investigate connectivity']
            }