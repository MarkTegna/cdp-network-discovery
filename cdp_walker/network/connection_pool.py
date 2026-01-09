"""
SSH Connection Pool for CDP Network Discovery Tool.

This module provides connection pooling and management for SSH sessions
to optimize network discovery performance and resource utilization.

Author: Mark Oldham
"""

import threading
import time
import logging
from typing import Dict, Optional, Set, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
from netmiko import ConnectHandler
from queue import Queue, Empty

from ..utils.performance_profiler import profile_performance, PerformanceContext
from ..logging_config import log_error_with_context


@dataclass
class PooledConnection:
    """Represents a pooled SSH connection with metadata."""
    connection: ConnectHandler
    host: str
    created_at: datetime
    last_used: datetime
    use_count: int
    is_active: bool = True
    
    def is_expired(self, max_age: timedelta = timedelta(minutes=30)) -> bool:
        """Check if connection has expired based on age."""
        return datetime.now() - self.created_at > max_age
    
    def is_idle(self, max_idle: timedelta = timedelta(minutes=5)) -> bool:
        """Check if connection has been idle too long."""
        return datetime.now() - self.last_used > max_idle


class SSHConnectionPool:
    """Manages a pool of SSH connections for efficient reuse."""
    
    def __init__(self, max_connections: int = 50, max_idle_time: int = 300, 
                 max_connection_age: int = 1800):
        """Initialize SSH connection pool.
        
        Args:
            max_connections: Maximum number of pooled connections
            max_idle_time: Maximum idle time in seconds before connection cleanup
            max_connection_age: Maximum connection age in seconds
        """
        self.max_connections = max_connections
        self.max_idle_time = timedelta(seconds=max_idle_time)
        self.max_connection_age = timedelta(seconds=max_connection_age)
        
        self.pool: Dict[str, Queue] = {}  # host -> Queue of PooledConnection
        self.active_connections: Dict[str, PooledConnection] = {}  # connection_id -> PooledConnection
        self.connection_counts: Dict[str, int] = {}  # host -> count
        self.lock = threading.RLock()
        self.logger = logging.getLogger(__name__)
        
        # Start cleanup thread
        self.cleanup_thread = threading.Thread(target=self._cleanup_worker, daemon=True)
        self.cleanup_thread.start()
    
    @profile_performance(operation="connection_pool_get")
    def get_connection(self, host: str, auth_params: Dict) -> Optional[Tuple[str, ConnectHandler]]:
        """Get a connection from the pool or create a new one.
        
        Args:
            host: Target host for connection
            auth_params: Authentication parameters
            
        Returns:
            Tuple of (connection_id, connection) or None if failed
        """
        with self.lock:
            # Try to get existing connection from pool
            if host in self.pool and not self.pool[host].empty():
                try:
                    pooled_conn = self.pool[host].get_nowait()
                    
                    # Verify connection is still valid
                    if self._is_connection_valid(pooled_conn):
                        pooled_conn.last_used = datetime.now()
                        pooled_conn.use_count += 1
                        
                        connection_id = f"{host}_{id(pooled_conn.connection)}"
                        self.active_connections[connection_id] = pooled_conn
                        
                        self.logger.debug(f"Reused pooled connection for {host}")
                        return connection_id, pooled_conn.connection
                    else:
                        # Connection is invalid, close it
                        self._close_connection(pooled_conn)
                        
                except Empty:
                    pass
            
            # Create new connection if pool is empty or connections are invalid
            return self._create_new_connection(host, auth_params)
    
    @profile_performance(operation="connection_pool_return")
    def return_connection(self, connection_id: str) -> None:
        """Return a connection to the pool.
        
        Args:
            connection_id: ID of connection to return
        """
        with self.lock:
            if connection_id not in self.active_connections:
                return
            
            pooled_conn = self.active_connections.pop(connection_id)
            
            # Check if connection should be returned to pool or closed
            if (self._is_connection_valid(pooled_conn) and 
                not pooled_conn.is_expired(self.max_connection_age) and
                self.connection_counts.get(pooled_conn.host, 0) < self.max_connections):
                
                # Return to pool
                if pooled_conn.host not in self.pool:
                    self.pool[pooled_conn.host] = Queue()
                
                self.pool[pooled_conn.host].put(pooled_conn)
                self.logger.debug(f"Returned connection for {pooled_conn.host} to pool")
            else:
                # Close connection
                self._close_connection(pooled_conn)
                self.logger.debug(f"Closed expired/invalid connection for {pooled_conn.host}")
    
    def _create_new_connection(self, host: str, auth_params: Dict) -> Optional[Tuple[str, ConnectHandler]]:
        """Create a new SSH connection.
        
        Args:
            host: Target host
            auth_params: Authentication parameters
            
        Returns:
            Tuple of (connection_id, connection) or None if failed
        """
        try:
            # Prepare connection parameters
            conn_params = {
                'device_type': 'cisco_ios',  # Default, will be auto-detected
                'host': host,
                'username': auth_params.get('username'),
                'password': auth_params.get('password'),
                'timeout': auth_params.get('timeout', 30),
                'session_timeout': auth_params.get('session_timeout', 60),
                'keepalive': 30,
            }
            
            # Add SSH key if provided
            if 'key_file' in auth_params:
                conn_params['use_keys'] = True
                conn_params['key_file'] = auth_params['key_file']
            
            # Create connection
            with PerformanceContext("ssh_connection_create", {"host": host}):
                connection = ConnectHandler(**conn_params)
            
            # Create pooled connection object
            pooled_conn = PooledConnection(
                connection=connection,
                host=host,
                created_at=datetime.now(),
                last_used=datetime.now(),
                use_count=1
            )
            
            connection_id = f"{host}_{id(connection)}"
            self.active_connections[connection_id] = pooled_conn
            
            # Update connection count
            self.connection_counts[host] = self.connection_counts.get(host, 0) + 1
            
            self.logger.debug(f"Created new connection for {host}")
            return connection_id, connection
            
        except Exception as e:
            log_error_with_context(
                self.logger, "ssh_connection", 
                f"Failed to create connection to {host}",
                e, {"host": host}
            )
            return None
    
    def _is_connection_valid(self, pooled_conn: PooledConnection) -> bool:
        """Check if a pooled connection is still valid.
        
        Args:
            pooled_conn: Pooled connection to validate
            
        Returns:
            True if connection is valid
        """
        try:
            if not pooled_conn.is_active:
                return False
            
            # Check if connection is still alive
            if not pooled_conn.connection.is_alive():
                return False
            
            # Simple connectivity test
            pooled_conn.connection.send_command("", expect_string=r"[>#]", read_timeout=5)
            return True
            
        except Exception:
            return False
    
    def _close_connection(self, pooled_conn: PooledConnection) -> None:
        """Close a pooled connection and clean up resources.
        
        Args:
            pooled_conn: Connection to close
        """
        try:
            pooled_conn.is_active = False
            if pooled_conn.connection:
                pooled_conn.connection.disconnect()
            
            # Update connection count
            if pooled_conn.host in self.connection_counts:
                self.connection_counts[pooled_conn.host] -= 1
                if self.connection_counts[pooled_conn.host] <= 0:
                    del self.connection_counts[pooled_conn.host]
                    
        except Exception as e:
            self.logger.warning(f"Error closing connection: {e}")
    
    def _cleanup_worker(self) -> None:
        """Background worker to clean up expired connections."""
        while True:
            try:
                time.sleep(60)  # Run cleanup every minute
                self._cleanup_expired_connections()
            except Exception as e:
                self.logger.error(f"Connection pool cleanup error: {e}")
    
    def _cleanup_expired_connections(self) -> None:
        """Clean up expired and idle connections."""
        with self.lock:
            expired_hosts = []
            
            for host, queue in self.pool.items():
                expired_connections = []
                valid_connections = []
                
                # Check all connections in the queue
                while not queue.empty():
                    try:
                        pooled_conn = queue.get_nowait()
                        
                        if (pooled_conn.is_expired(self.max_connection_age) or
                            pooled_conn.is_idle(self.max_idle_time) or
                            not self._is_connection_valid(pooled_conn)):
                            expired_connections.append(pooled_conn)
                        else:
                            valid_connections.append(pooled_conn)
                            
                    except Empty:
                        break
                
                # Close expired connections
                for conn in expired_connections:
                    self._close_connection(conn)
                
                # Put valid connections back
                for conn in valid_connections:
                    queue.put(conn)
                
                # Mark empty pools for removal
                if queue.empty():
                    expired_hosts.append(host)
            
            # Remove empty pools
            for host in expired_hosts:
                del self.pool[host]
            
            if expired_hosts:
                self.logger.debug(f"Cleaned up connection pools for hosts: {expired_hosts}")
    
    def get_pool_stats(self) -> Dict:
        """Get connection pool statistics.
        
        Returns:
            Dictionary containing pool statistics
        """
        with self.lock:
            stats = {
                'total_pools': len(self.pool),
                'active_connections': len(self.active_connections),
                'pooled_connections': sum(queue.qsize() for queue in self.pool.values()),
                'connections_by_host': dict(self.connection_counts),
                'pool_sizes': {host: queue.qsize() for host, queue in self.pool.items()}
            }
            return stats
    
    def close_all_connections(self) -> None:
        """Close all connections and clean up the pool."""
        with self.lock:
            # Close active connections
            for pooled_conn in self.active_connections.values():
                self._close_connection(pooled_conn)
            self.active_connections.clear()
            
            # Close pooled connections
            for queue in self.pool.values():
                while not queue.empty():
                    try:
                        pooled_conn = queue.get_nowait()
                        self._close_connection(pooled_conn)
                    except Empty:
                        break
            
            self.pool.clear()
            self.connection_counts.clear()
            
            self.logger.info("All connections closed and pool cleaned up")


# Global connection pool instance
_global_connection_pool: Optional[SSHConnectionPool] = None


def get_connection_pool() -> SSHConnectionPool:
    """Get the global SSH connection pool instance."""
    global _global_connection_pool
    if _global_connection_pool is None:
        _global_connection_pool = SSHConnectionPool()
    return _global_connection_pool