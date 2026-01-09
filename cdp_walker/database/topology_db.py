"""
Network Topology Database Module

This module provides SQLite-based storage for network topology data,
enabling efficient storage and retrieval of large network discoveries.

Author: Mark Oldham
"""

import sqlite3
import logging
import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass, asdict
from contextlib import contextmanager

from ..utils.performance_profiler import profile_performance, PerformanceContext
from ..logging_config import log_error_with_context


@dataclass
class NetworkDevice:
    """Data class representing a network device in the database."""
    device_id: str
    hostname: str
    ip_address: str
    platform: str
    ios_version: str = ""
    hardware_model: str = ""
    serial_number: str = ""
    capabilities: str = ""
    uptime: str = ""
    last_seen: datetime = None
    discovery_depth: int = 0
    status: str = "active"
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.last_seen is None:
            self.last_seen = datetime.now()
        if self.metadata is None:
            self.metadata = {}


@dataclass
class NetworkConnection:
    """Data class representing a network connection between devices."""
    connection_id: str
    source_device_id: str
    target_device_id: str
    source_interface: str
    target_interface: str
    connection_type: str = "cdp"
    discovered_at: datetime = None
    last_verified: datetime = None
    status: str = "active"
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.discovered_at is None:
            self.discovered_at = datetime.now()
        if self.last_verified is None:
            self.last_verified = datetime.now()
        if self.metadata is None:
            self.metadata = {}


class TopologyDatabase:
    """SQLite-based network topology database for large network storage."""
    
    def __init__(self, db_path: str = "network_topology.db"):
        """Initialize topology database.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.logger = logging.getLogger(__name__)
        
        # Ensure database directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize database schema
        self._initialize_database()
    
    @profile_performance(operation="database_initialization")
    def _initialize_database(self) -> None:
        """Initialize database schema and indexes."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Create devices table
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS devices (
                        device_id TEXT PRIMARY KEY,
                        hostname TEXT NOT NULL,
                        ip_address TEXT NOT NULL,
                        platform TEXT,
                        ios_version TEXT,
                        hardware_model TEXT,
                        serial_number TEXT,
                        capabilities TEXT,
                        uptime TEXT,
                        last_seen TIMESTAMP NOT NULL,
                        discovery_depth INTEGER DEFAULT 0,
                        status TEXT DEFAULT 'active',
                        metadata TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # Create connections table
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS connections (
                        connection_id TEXT PRIMARY KEY,
                        source_device_id TEXT NOT NULL,
                        target_device_id TEXT NOT NULL,
                        source_interface TEXT NOT NULL,
                        target_interface TEXT NOT NULL,
                        connection_type TEXT DEFAULT 'cdp',
                        discovered_at TIMESTAMP NOT NULL,
                        last_verified TIMESTAMP NOT NULL,
                        status TEXT DEFAULT 'active',
                        metadata TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (source_device_id) REFERENCES devices (device_id),
                        FOREIGN KEY (target_device_id) REFERENCES devices (device_id)
                    )
                ''')
                
                # Create discovery sessions table for tracking discovery runs
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS discovery_sessions (
                        session_id TEXT PRIMARY KEY,
                        seed_device TEXT NOT NULL,
                        start_time TIMESTAMP NOT NULL,
                        end_time TIMESTAMP,
                        max_depth INTEGER,
                        devices_discovered INTEGER DEFAULT 0,
                        connections_discovered INTEGER DEFAULT 0,
                        status TEXT DEFAULT 'running',
                        metadata TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # Create indexes for performance
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_devices_ip ON devices (ip_address)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_devices_hostname ON devices (hostname)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_devices_last_seen ON devices (last_seen)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_connections_source ON connections (source_device_id)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_connections_target ON connections (target_device_id)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_connections_discovered ON connections (discovered_at)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_start_time ON discovery_sessions (start_time)')
                
                conn.commit()
                self.logger.info(f"Database initialized successfully at {self.db_path}")
                
        except Exception as e:
            log_error_with_context(
                self.logger, "database_init",
                "Failed to initialize database schema",
                e, {"db_path": str(self.db_path)}
            )
            raise
    
    @contextmanager
    def _get_connection(self):
        """Get database connection with automatic cleanup."""
        conn = None
        try:
            conn = sqlite3.connect(
                self.db_path,
                timeout=30.0,  # 30 second timeout
                check_same_thread=False
            )
            conn.row_factory = sqlite3.Row  # Enable dict-like access
            # Enable WAL mode for better concurrency
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=NORMAL')
            conn.execute('PRAGMA cache_size=10000')
            yield conn
        except Exception as e:
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:
                conn.close()
    
    @profile_performance(operation="device_upsert", include_context=True)
    def upsert_device(self, device: NetworkDevice) -> bool:
        """Insert or update a network device.
        
        Args:
            device: NetworkDevice object to store
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Convert metadata to JSON
                metadata_json = json.dumps(device.metadata) if device.metadata else None
                
                cursor.execute('''
                    INSERT OR REPLACE INTO devices (
                        device_id, hostname, ip_address, platform, ios_version,
                        hardware_model, serial_number, capabilities, uptime,
                        last_seen, discovery_depth, status, metadata, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (
                    device.device_id, device.hostname, device.ip_address,
                    device.platform, device.ios_version, device.hardware_model,
                    device.serial_number, device.capabilities, device.uptime,
                    device.last_seen, device.discovery_depth, device.status,
                    metadata_json
                ))
                
                conn.commit()
                self.logger.debug(f"Upserted device {device.device_id}")
                return True
                
        except Exception as e:
            log_error_with_context(
                self.logger, "device_upsert",
                f"Failed to upsert device {device.device_id}",
                e, {"device_id": device.device_id}
            )
            return False
    
    @profile_performance(operation="connection_upsert", include_context=True)
    def upsert_connection(self, connection: NetworkConnection) -> bool:
        """Insert or update a network connection.
        
        Args:
            connection: NetworkConnection object to store
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Convert metadata to JSON
                metadata_json = json.dumps(connection.metadata) if connection.metadata else None
                
                cursor.execute('''
                    INSERT OR REPLACE INTO connections (
                        connection_id, source_device_id, target_device_id,
                        source_interface, target_interface, connection_type,
                        discovered_at, last_verified, status, metadata, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (
                    connection.connection_id, connection.source_device_id,
                    connection.target_device_id, connection.source_interface,
                    connection.target_interface, connection.connection_type,
                    connection.discovered_at, connection.last_verified,
                    connection.status, metadata_json
                ))
                
                conn.commit()
                self.logger.debug(f"Upserted connection {connection.connection_id}")
                return True
                
        except Exception as e:
            log_error_with_context(
                self.logger, "connection_upsert",
                f"Failed to upsert connection {connection.connection_id}",
                e, {"connection_id": connection.connection_id}
            )
            return False
    
    @profile_performance(operation="device_query")
    def get_device(self, device_id: str) -> Optional[NetworkDevice]:
        """Get a device by ID.
        
        Args:
            device_id: Device identifier
            
        Returns:
            NetworkDevice object or None if not found
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM devices WHERE device_id = ?', (device_id,))
                row = cursor.fetchone()
                
                if row:
                    return self._row_to_device(row)
                return None
                
        except Exception as e:
            log_error_with_context(
                self.logger, "device_query",
                f"Failed to get device {device_id}",
                e, {"device_id": device_id}
            )
            return None
    
    @profile_performance(operation="devices_query")
    def get_devices(self, status: str = None, limit: int = None) -> List[NetworkDevice]:
        """Get devices with optional filtering.
        
        Args:
            status: Filter by device status
            limit: Maximum number of devices to return
            
        Returns:
            List of NetworkDevice objects
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                query = 'SELECT * FROM devices'
                params = []
                
                if status:
                    query += ' WHERE status = ?'
                    params.append(status)
                
                query += ' ORDER BY last_seen DESC'
                
                if limit:
                    query += ' LIMIT ?'
                    params.append(limit)
                
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                return [self._row_to_device(row) for row in rows]
                
        except Exception as e:
            log_error_with_context(
                self.logger, "devices_query",
                "Failed to get devices",
                e, {"status": status, "limit": limit}
            )
            return []
    
    @profile_performance(operation="connections_query")
    def get_connections(self, device_id: str = None, status: str = None) -> List[NetworkConnection]:
        """Get connections with optional filtering.
        
        Args:
            device_id: Filter by source or target device ID
            status: Filter by connection status
            
        Returns:
            List of NetworkConnection objects
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                query = 'SELECT * FROM connections'
                params = []
                conditions = []
                
                if device_id:
                    conditions.append('(source_device_id = ? OR target_device_id = ?)')
                    params.extend([device_id, device_id])
                
                if status:
                    conditions.append('status = ?')
                    params.append(status)
                
                if conditions:
                    query += ' WHERE ' + ' AND '.join(conditions)
                
                query += ' ORDER BY discovered_at DESC'
                
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                return [self._row_to_connection(row) for row in rows]
                
        except Exception as e:
            log_error_with_context(
                self.logger, "connections_query",
                "Failed to get connections",
                e, {"device_id": device_id, "status": status}
            )
            return []
    
    def _row_to_device(self, row: sqlite3.Row) -> NetworkDevice:
        """Convert database row to NetworkDevice object."""
        metadata = json.loads(row['metadata']) if row['metadata'] else {}
        
        return NetworkDevice(
            device_id=row['device_id'],
            hostname=row['hostname'],
            ip_address=row['ip_address'],
            platform=row['platform'] or "",
            ios_version=row['ios_version'] or "",
            hardware_model=row['hardware_model'] or "",
            serial_number=row['serial_number'] or "",
            capabilities=row['capabilities'] or "",
            uptime=row['uptime'] or "",
            last_seen=datetime.fromisoformat(row['last_seen']) if row['last_seen'] else datetime.now(),
            discovery_depth=row['discovery_depth'] or 0,
            status=row['status'] or "active",
            metadata=metadata
        )
    
    def _row_to_connection(self, row: sqlite3.Row) -> NetworkConnection:
        """Convert database row to NetworkConnection object."""
        metadata = json.loads(row['metadata']) if row['metadata'] else {}
        
        return NetworkConnection(
            connection_id=row['connection_id'],
            source_device_id=row['source_device_id'],
            target_device_id=row['target_device_id'],
            source_interface=row['source_interface'],
            target_interface=row['target_interface'],
            connection_type=row['connection_type'] or "cdp",
            discovered_at=datetime.fromisoformat(row['discovered_at']) if row['discovered_at'] else datetime.now(),
            last_verified=datetime.fromisoformat(row['last_verified']) if row['last_verified'] else datetime.now(),
            status=row['status'] or "active",
            metadata=metadata
        )
    
    @profile_performance(operation="database_stats")
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics.
        
        Returns:
            Dictionary containing database statistics
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Get device counts
                cursor.execute('SELECT COUNT(*) FROM devices')
                total_devices = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM devices WHERE status = "active"')
                active_devices = cursor.fetchone()[0]
                
                # Get connection counts
                cursor.execute('SELECT COUNT(*) FROM connections')
                total_connections = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM connections WHERE status = "active"')
                active_connections = cursor.fetchone()[0]
                
                # Get discovery session count
                cursor.execute('SELECT COUNT(*) FROM discovery_sessions')
                total_sessions = cursor.fetchone()[0]
                
                # Get database file size
                db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
                
                return {
                    'total_devices': total_devices,
                    'active_devices': active_devices,
                    'total_connections': total_connections,
                    'active_connections': active_connections,
                    'total_sessions': total_sessions,
                    'database_size_bytes': db_size,
                    'database_path': str(self.db_path)
                }
                
        except Exception as e:
            log_error_with_context(
                self.logger, "database_stats",
                "Failed to get database statistics",
                e, {}
            )
            return {}
    
    @profile_performance(operation="database_cleanup")
    def cleanup_old_data(self, days_to_keep: int = 30) -> int:
        """Clean up old discovery data.
        
        Args:
            days_to_keep: Number of days of data to retain
            
        Returns:
            Number of records cleaned up
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Calculate cutoff date
                cutoff_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                cutoff_date = cutoff_date.replace(day=cutoff_date.day - days_to_keep)
                
                # Clean up old inactive devices
                cursor.execute('''
                    DELETE FROM devices 
                    WHERE status = 'inactive' AND last_seen < ?
                ''', (cutoff_date,))
                
                devices_cleaned = cursor.rowcount
                
                # Clean up old inactive connections
                cursor.execute('''
                    DELETE FROM connections 
                    WHERE status = 'inactive' AND last_verified < ?
                ''', (cutoff_date,))
                
                connections_cleaned = cursor.rowcount
                
                # Clean up old discovery sessions
                cursor.execute('''
                    DELETE FROM discovery_sessions 
                    WHERE status = 'completed' AND start_time < ?
                ''', (cutoff_date,))
                
                sessions_cleaned = cursor.rowcount
                
                conn.commit()
                
                total_cleaned = devices_cleaned + connections_cleaned + sessions_cleaned
                self.logger.info(f"Cleaned up {total_cleaned} old records (devices: {devices_cleaned}, "
                               f"connections: {connections_cleaned}, sessions: {sessions_cleaned})")
                
                return total_cleaned
                
        except Exception as e:
            log_error_with_context(
                self.logger, "database_cleanup",
                "Failed to clean up old data",
                e, {"days_to_keep": days_to_keep}
            )
            return 0