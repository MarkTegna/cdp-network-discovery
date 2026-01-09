"""
Health Monitoring System for CDP Network Discovery Tool.

This module provides comprehensive health monitoring including startup validation,
runtime health checks, dependency monitoring, and health status reporting.

Author: Mark Oldham
"""

import logging
import threading
import time
import socket
import psutil
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
import json

from ..utils.performance_profiler import profile_performance, get_profiler
from ..utils.memory_monitor import get_memory_monitor
from ..logging_config import log_error_with_context


class HealthStatus(Enum):
    """Health status enumeration."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass
class HealthCheck:
    """Data class representing a health check."""
    name: str
    description: str
    check_function: Callable[[], Dict[str, Any]]
    interval_seconds: float = 60.0
    timeout_seconds: float = 30.0
    enabled: bool = True
    critical: bool = False  # If True, failure marks overall system as critical
    last_run: Optional[datetime] = None
    last_status: HealthStatus = HealthStatus.UNKNOWN
    last_result: Dict[str, Any] = field(default_factory=dict)
    failure_count: int = 0
    max_failures: int = 3
    
    def is_due(self) -> bool:
        """Check if health check is due to run."""
        if not self.enabled or not self.last_run:
            return True
        return (datetime.now() - self.last_run).total_seconds() >= self.interval_seconds
    
    def is_failing(self) -> bool:
        """Check if health check is currently failing."""
        return self.failure_count >= self.max_failures


class HealthMonitor:
    """Comprehensive health monitoring system."""
    
    def __init__(self, 
                 monitoring_interval: float = 30.0,
                 health_history_size: int = 1000):
        """Initialize health monitor.
        
        Args:
            monitoring_interval: Main monitoring loop interval in seconds
            health_history_size: Number of health check results to keep in history
        """
        self.monitoring_interval = monitoring_interval
        self.health_history_size = health_history_size
        
        self.logger = logging.getLogger(__name__)
        
        # Health checks registry
        self.health_checks: Dict[str, HealthCheck] = {}
        self.health_history: List[Dict[str, Any]] = []
        
        # Monitoring state
        self.monitoring_active = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        
        # Overall system health
        self.system_status = HealthStatus.UNKNOWN
        self.last_health_update = datetime.now()
        
        # Health check callbacks
        self.status_change_callbacks: List[Callable[[HealthStatus, HealthStatus], None]] = []
        
        # Register default health checks
        self._register_default_health_checks()
    
    def _register_default_health_checks(self) -> None:
        """Register default system health checks."""
        
        # System resource health checks
        self.register_health_check(HealthCheck(
            name="memory_usage",
            description="Monitor system memory usage",
            check_function=self._check_memory_usage,
            interval_seconds=60.0,
            critical=True
        ))
        
        self.register_health_check(HealthCheck(
            name="disk_space",
            description="Monitor available disk space",
            check_function=self._check_disk_space,
            interval_seconds=300.0,  # 5 minutes
            critical=True
        ))
        
        self.register_health_check(HealthCheck(
            name="cpu_usage",
            description="Monitor CPU usage",
            check_function=self._check_cpu_usage,
            interval_seconds=60.0,
            critical=False
        ))
        
        # Application-specific health checks
        self.register_health_check(HealthCheck(
            name="performance_profiler",
            description="Check performance profiler health",
            check_function=self._check_performance_profiler,
            interval_seconds=120.0,
            critical=False
        ))
        
        self.register_health_check(HealthCheck(
            name="database_connectivity",
            description="Check database connectivity and health",
            check_function=self._check_database_health,
            interval_seconds=180.0,  # 3 minutes
            critical=True
        ))
        
        self.register_health_check(HealthCheck(
            name="network_connectivity",
            description="Check basic network connectivity",
            check_function=self._check_network_connectivity,
            interval_seconds=300.0,  # 5 minutes
            critical=False
        ))
    
    def register_health_check(self, health_check: HealthCheck) -> None:
        """Register a new health check.
        
        Args:
            health_check: HealthCheck object to register
        """
        self.health_checks[health_check.name] = health_check
        self.logger.info(f"Registered health check: {health_check.name}")
    
    def unregister_health_check(self, name: str) -> bool:
        """Unregister a health check.
        
        Args:
            name: Name of health check to remove
            
        Returns:
            True if removed, False if not found
        """
        if name in self.health_checks:
            del self.health_checks[name]
            self.logger.info(f"Unregistered health check: {name}")
            return True
        return False
    
    def start_monitoring(self) -> None:
        """Start continuous health monitoring."""
        if self.monitoring_active:
            self.logger.warning("Health monitoring is already active")
            return
        
        self.monitoring_active = True
        self.stop_event.clear()
        
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            name="HealthMonitor",
            daemon=True
        )
        self.monitor_thread.start()
        
        self.logger.info(f"Health monitoring started (interval: {self.monitoring_interval}s)")
    
    def stop_monitoring(self) -> None:
        """Stop continuous health monitoring."""
        if not self.monitoring_active:
            return
        
        self.monitoring_active = False
        self.stop_event.set()
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5.0)
        
        self.logger.info("Health monitoring stopped")
    
    def _monitoring_loop(self) -> None:
        """Main health monitoring loop."""
        try:
            while not self.stop_event.wait(self.monitoring_interval):
                try:
                    self._run_health_checks()
                    self._update_system_health()
                    
                except Exception as e:
                    self.logger.error(f"Error in health monitoring loop: {e}")
                    
        except Exception as e:
            self.logger.error(f"Health monitoring loop failed: {e}")
        finally:
            self.monitoring_active = False
    
    @profile_performance(operation="health_checks_execution")
    def _run_health_checks(self) -> None:
        """Run all due health checks."""
        for name, health_check in self.health_checks.items():
            if not health_check.is_due():
                continue
            
            try:
                self._execute_health_check(health_check)
            except Exception as e:
                self.logger.error(f"Failed to execute health check {name}: {e}")
                health_check.last_status = HealthStatus.CRITICAL
                health_check.failure_count += 1
    
    def _execute_health_check(self, health_check: HealthCheck) -> None:
        """Execute a single health check."""
        start_time = time.time()
        
        try:
            # Execute the health check function with timeout
            result = health_check.check_function()
            
            execution_time = time.time() - start_time
            
            # Determine status from result
            if isinstance(result, dict):
                status = result.get('status', HealthStatus.UNKNOWN)
                if isinstance(status, str):
                    status = HealthStatus(status.lower())
            else:
                status = HealthStatus.HEALTHY if result else HealthStatus.CRITICAL
            
            # Update health check state
            previous_status = health_check.last_status
            health_check.last_run = datetime.now()
            health_check.last_status = status
            health_check.last_result = result if isinstance(result, dict) else {'status': status}
            health_check.last_result['execution_time'] = execution_time
            
            # Update failure count
            if status in [HealthStatus.CRITICAL, HealthStatus.WARNING]:
                health_check.failure_count += 1
            else:
                health_check.failure_count = 0  # Reset on success
            
            # Log status changes
            if previous_status != status:
                self.logger.info(f"Health check {health_check.name} status changed: "
                               f"{previous_status.value} -> {status.value}")
            
        except Exception as e:
            execution_time = time.time() - start_time
            health_check.last_run = datetime.now()
            health_check.last_status = HealthStatus.CRITICAL
            health_check.last_result = {
                'status': HealthStatus.CRITICAL,
                'error': str(e),
                'execution_time': execution_time
            }
            health_check.failure_count += 1
            
            log_error_with_context(
                self.logger, "health_check_execution",
                f"Health check {health_check.name} failed",
                e, {"health_check": health_check.name}
            )
    
    def _update_system_health(self) -> None:
        """Update overall system health status."""
        previous_status = self.system_status
        
        # Determine overall status based on individual health checks
        critical_checks = [hc for hc in self.health_checks.values() if hc.critical and hc.enabled]
        non_critical_checks = [hc for hc in self.health_checks.values() if not hc.critical and hc.enabled]
        
        # Check critical health checks first
        critical_failing = any(hc.is_failing() for hc in critical_checks)
        critical_warning = any(hc.last_status == HealthStatus.WARNING for hc in critical_checks)
        
        if critical_failing:
            self.system_status = HealthStatus.CRITICAL
        elif critical_warning:
            self.system_status = HealthStatus.WARNING
        else:
            # Check non-critical health checks
            non_critical_failing = any(hc.is_failing() for hc in non_critical_checks)
            non_critical_warning = any(hc.last_status == HealthStatus.WARNING for hc in non_critical_checks)
            
            if non_critical_failing:
                self.system_status = HealthStatus.WARNING
            elif non_critical_warning:
                self.system_status = HealthStatus.WARNING
            else:
                self.system_status = HealthStatus.HEALTHY
        
        self.last_health_update = datetime.now()
        
        # Record health status in history
        health_record = {
            'timestamp': self.last_health_update.isoformat(),
            'system_status': self.system_status.value,
            'health_checks': {
                name: {
                    'status': hc.last_status.value,
                    'failure_count': hc.failure_count,
                    'last_result': hc.last_result
                }
                for name, hc in self.health_checks.items()
            }
        }
        
        self.health_history.append(health_record)
        
        # Trim history if needed
        if len(self.health_history) > self.health_history_size:
            self.health_history = self.health_history[-self.health_history_size:]
        
        # Notify callbacks of status changes
        if previous_status != self.system_status:
            self.logger.info(f"System health status changed: {previous_status.value} -> {self.system_status.value}")
            
            for callback in self.status_change_callbacks:
                try:
                    callback(previous_status, self.system_status)
                except Exception as e:
                    self.logger.error(f"Error in health status callback: {e}")
    
    def add_status_change_callback(self, callback: Callable[[HealthStatus, HealthStatus], None]) -> None:
        """Add a callback for health status changes.
        
        Args:
            callback: Function to call when system health status changes
        """
        self.status_change_callbacks.append(callback)
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get current health status.
        
        Returns:
            Dictionary containing current health information
        """
        return {
            'system_status': self.system_status.value,
            'last_update': self.last_health_update.isoformat(),
            'monitoring_active': self.monitoring_active,
            'health_checks': {
                name: {
                    'status': hc.last_status.value,
                    'description': hc.description,
                    'last_run': hc.last_run.isoformat() if hc.last_run else None,
                    'failure_count': hc.failure_count,
                    'max_failures': hc.max_failures,
                    'is_failing': hc.is_failing(),
                    'critical': hc.critical,
                    'enabled': hc.enabled,
                    'last_result': hc.last_result
                }
                for name, hc in self.health_checks.items()
            }
        }
    
    def run_health_check_now(self, name: str) -> Dict[str, Any]:
        """Run a specific health check immediately.
        
        Args:
            name: Name of health check to run
            
        Returns:
            Health check result
        """
        if name not in self.health_checks:
            raise ValueError(f"Health check '{name}' not found")
        
        health_check = self.health_checks[name]
        self._execute_health_check(health_check)
        
        return {
            'name': name,
            'status': health_check.last_status.value,
            'result': health_check.last_result,
            'execution_time': health_check.last_result.get('execution_time', 0)
        }
    
    # Default health check implementations
    
    def _check_memory_usage(self) -> Dict[str, Any]:
        """Check system memory usage."""
        try:
            memory_monitor = get_memory_monitor()
            stats = memory_monitor.get_memory_stats()
            
            current_memory = stats.get('current_memory_mb', 0)
            memory_percent = stats.get('current_memory_percent', 0)
            
            # Determine status based on memory usage
            if memory_percent > 90 or current_memory > 4096:  # > 90% or > 4GB
                status = HealthStatus.CRITICAL
                message = f"Critical memory usage: {current_memory:.1f} MB ({memory_percent:.1f}%)"
            elif memory_percent > 75 or current_memory > 2048:  # > 75% or > 2GB
                status = HealthStatus.WARNING
                message = f"High memory usage: {current_memory:.1f} MB ({memory_percent:.1f}%)"
            else:
                status = HealthStatus.HEALTHY
                message = f"Memory usage normal: {current_memory:.1f} MB ({memory_percent:.1f}%)"
            
            return {
                'status': status,
                'message': message,
                'memory_mb': current_memory,
                'memory_percent': memory_percent,
                'available_mb': stats.get('available_system_memory_mb', 0)
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f"Memory check failed: {str(e)}",
                'error': str(e)
            }
    
    def _check_disk_space(self) -> Dict[str, Any]:
        """Check available disk space."""
        try:
            # Check current working directory disk space
            disk_usage = psutil.disk_usage('.')
            
            free_gb = disk_usage.free / (1024 ** 3)
            total_gb = disk_usage.total / (1024 ** 3)
            used_percent = (disk_usage.used / disk_usage.total) * 100
            
            # Determine status based on available space
            if free_gb < 1.0 or used_percent > 95:  # < 1GB free or > 95% used
                status = HealthStatus.CRITICAL
                message = f"Critical disk space: {free_gb:.1f} GB free ({used_percent:.1f}% used)"
            elif free_gb < 5.0 or used_percent > 85:  # < 5GB free or > 85% used
                status = HealthStatus.WARNING
                message = f"Low disk space: {free_gb:.1f} GB free ({used_percent:.1f}% used)"
            else:
                status = HealthStatus.HEALTHY
                message = f"Disk space adequate: {free_gb:.1f} GB free ({used_percent:.1f}% used)"
            
            return {
                'status': status,
                'message': message,
                'free_gb': free_gb,
                'total_gb': total_gb,
                'used_percent': used_percent
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f"Disk space check failed: {str(e)}",
                'error': str(e)
            }
    
    def _check_cpu_usage(self) -> Dict[str, Any]:
        """Check CPU usage."""
        try:
            # Get CPU usage over a short interval
            cpu_percent = psutil.cpu_percent(interval=1.0)
            cpu_count = psutil.cpu_count()
            load_avg = psutil.getloadavg() if hasattr(psutil, 'getloadavg') else (0, 0, 0)
            
            # Determine status based on CPU usage
            if cpu_percent > 90:
                status = HealthStatus.CRITICAL
                message = f"Critical CPU usage: {cpu_percent:.1f}%"
            elif cpu_percent > 75:
                status = HealthStatus.WARNING
                message = f"High CPU usage: {cpu_percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"CPU usage normal: {cpu_percent:.1f}%"
            
            return {
                'status': status,
                'message': message,
                'cpu_percent': cpu_percent,
                'cpu_count': cpu_count,
                'load_avg_1min': load_avg[0] if load_avg else 0
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f"CPU check failed: {str(e)}",
                'error': str(e)
            }
    
    def _check_performance_profiler(self) -> Dict[str, Any]:
        """Check performance profiler health."""
        try:
            profiler = get_profiler()
            stats = profiler.get_operation_stats()
            
            metrics_count = len(profiler.metrics)
            operations_count = len(stats)
            
            # Check if profiler is collecting data
            if metrics_count == 0:
                status = HealthStatus.WARNING
                message = "Performance profiler has no metrics"
            elif metrics_count > profiler.max_metrics * 0.9:
                status = HealthStatus.WARNING
                message = f"Performance profiler cache nearly full: {metrics_count}/{profiler.max_metrics}"
            else:
                status = HealthStatus.HEALTHY
                message = f"Performance profiler healthy: {metrics_count} metrics, {operations_count} operations"
            
            return {
                'status': status,
                'message': message,
                'metrics_count': metrics_count,
                'operations_count': operations_count,
                'max_metrics': profiler.max_metrics
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.WARNING,
                'message': f"Performance profiler check failed: {str(e)}",
                'error': str(e)
            }
    
    def _check_database_health(self) -> Dict[str, Any]:
        """Check database connectivity and health."""
        try:
            # Import here to avoid circular imports
            from ..database.db_manager import DatabaseManager
            
            db_manager = DatabaseManager()
            health_info = db_manager.get_database_health()
            
            db_status = health_info.get('status', 'unknown')
            
            if db_status == 'healthy':
                status = HealthStatus.HEALTHY
                message = "Database is healthy"
            elif db_status == 'warning':
                status = HealthStatus.WARNING
                message = "Database has warnings"
            else:
                status = HealthStatus.CRITICAL
                message = f"Database is unhealthy: {db_status}"
            
            return {
                'status': status,
                'message': message,
                'database_health': health_info
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.WARNING,
                'message': f"Database health check failed: {str(e)}",
                'error': str(e)
            }
    
    def _check_network_connectivity(self) -> Dict[str, Any]:
        """Check basic network connectivity."""
        try:
            # Test DNS resolution
            socket.gethostbyname('google.com')
            
            # Test basic connectivity (ping-like)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex(('8.8.8.8', 53))  # Google DNS
            sock.close()
            
            if result == 0:
                status = HealthStatus.HEALTHY
                message = "Network connectivity is healthy"
            else:
                status = HealthStatus.WARNING
                message = "Network connectivity issues detected"
            
            return {
                'status': status,
                'message': message,
                'dns_resolution': True,
                'external_connectivity': result == 0
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.WARNING,
                'message': f"Network connectivity check failed: {str(e)}",
                'error': str(e)
            }
    
    def generate_health_report(self, output_path: str = None) -> str:
        """Generate comprehensive health report.
        
        Args:
            output_path: Optional path to save report file
            
        Returns:
            Path to generated report file
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
            output_path = f"health_report_{timestamp}.json"
        
        try:
            report_data = {
                'report_timestamp': datetime.now().isoformat(),
                'system_health': self.get_health_status(),
                'health_history': self.health_history[-100:],  # Last 100 records
                'configuration': {
                    'monitoring_interval': self.monitoring_interval,
                    'health_history_size': self.health_history_size,
                    'registered_checks': list(self.health_checks.keys())
                }
            }
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Health report generated: {output_path}")
            return output_path
            
        except Exception as e:
            self.logger.error(f"Failed to generate health report: {e}")
            return ""


# Global health monitor instance
_global_health_monitor: Optional[HealthMonitor] = None


def get_health_monitor() -> HealthMonitor:
    """Get the global health monitor instance."""
    global _global_health_monitor
    if _global_health_monitor is None:
        _global_health_monitor = HealthMonitor()
    return _global_health_monitor