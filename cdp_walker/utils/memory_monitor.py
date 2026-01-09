"""
Memory Monitoring and Management Module

This module provides real-time memory usage tracking, leak detection,
and memory optimization utilities for the CDP Network Discovery Tool.

Author: Mark Oldham
"""

import gc
import logging
import threading
import time
import psutil
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import deque
import weakref

from .performance_profiler import profile_performance, get_profiler
from ..logging_config import log_performance_metric


@dataclass
class MemorySnapshot:
    """Data class for storing memory usage snapshots."""
    timestamp: datetime
    rss_mb: float  # Resident Set Size in MB
    vms_mb: float  # Virtual Memory Size in MB
    percent: float  # Memory percentage
    available_mb: float  # Available system memory in MB
    gc_objects: int  # Number of objects tracked by GC
    gc_collections: Dict[int, int] = field(default_factory=dict)  # GC collections by generation
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'timestamp': self.timestamp.isoformat(),
            'rss_mb': self.rss_mb,
            'vms_mb': self.vms_mb,
            'percent': self.percent,
            'available_mb': self.available_mb,
            'gc_objects': self.gc_objects,
            'gc_collections': self.gc_collections
        }


@dataclass
class MemoryAlert:
    """Data class for memory usage alerts."""
    alert_type: str
    severity: str  # 'warning', 'critical'
    message: str
    timestamp: datetime
    memory_usage_mb: float
    threshold_mb: float = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'alert_type': self.alert_type,
            'severity': self.severity,
            'message': self.message,
            'timestamp': self.timestamp.isoformat(),
            'memory_usage_mb': self.memory_usage_mb,
            'threshold_mb': self.threshold_mb
        }


class MemoryMonitor:
    """Real-time memory monitoring and leak detection system."""
    
    def __init__(self, 
                 warning_threshold_mb: float = 1024,  # 1GB warning
                 critical_threshold_mb: float = 2048,  # 2GB critical
                 monitoring_interval: float = 30.0,   # 30 seconds
                 history_size: int = 1000):           # Keep 1000 snapshots
        """Initialize memory monitor.
        
        Args:
            warning_threshold_mb: Memory usage threshold for warnings (MB)
            critical_threshold_mb: Memory usage threshold for critical alerts (MB)
            monitoring_interval: Monitoring interval in seconds
            history_size: Number of snapshots to keep in history
        """
        self.warning_threshold_mb = warning_threshold_mb
        self.critical_threshold_mb = critical_threshold_mb
        self.monitoring_interval = monitoring_interval
        self.history_size = history_size
        
        self.logger = logging.getLogger(__name__)
        self.process = psutil.Process()
        
        # Memory history and alerts
        self.memory_history: deque = deque(maxlen=history_size)
        self.alerts: List[MemoryAlert] = []
        self.alert_callbacks: List[Callable[[MemoryAlert], None]] = []
        
        # Monitoring state
        self.monitoring_active = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        
        # Leak detection
        self.baseline_snapshot: Optional[MemorySnapshot] = None
        self.leak_detection_enabled = True
        self.leak_threshold_mb = 100  # 100MB growth threshold
        
        # Object tracking for leak detection
        self.tracked_objects: Dict[str, weakref.WeakSet] = {}
        
    def start_monitoring(self) -> None:
        """Start continuous memory monitoring."""
        if self.monitoring_active:
            self.logger.warning("Memory monitoring is already active")
            return
        
        self.monitoring_active = True
        self.stop_event.clear()
        
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            name="MemoryMonitor",
            daemon=True
        )
        self.monitor_thread.start()
        
        self.logger.info(f"Memory monitoring started (interval: {self.monitoring_interval}s, "
                        f"warning: {self.warning_threshold_mb}MB, "
                        f"critical: {self.critical_threshold_mb}MB)")
    
    def stop_monitoring(self) -> None:
        """Stop continuous memory monitoring."""
        if not self.monitoring_active:
            return
        
        self.monitoring_active = False
        self.stop_event.set()
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5.0)
        
        self.logger.info("Memory monitoring stopped")
    
    def _monitoring_loop(self) -> None:
        """Main monitoring loop running in background thread."""
        try:
            while not self.stop_event.wait(self.monitoring_interval):
                try:
                    snapshot = self.take_snapshot()
                    self._check_thresholds(snapshot)
                    self._check_for_leaks(snapshot)
                    
                except Exception as e:
                    self.logger.error(f"Error in memory monitoring loop: {e}")
                    
        except Exception as e:
            self.logger.error(f"Memory monitoring loop failed: {e}")
        finally:
            self.monitoring_active = False
    
    @profile_performance(operation="memory_snapshot")
    def take_snapshot(self) -> MemorySnapshot:
        """Take a memory usage snapshot.
        
        Returns:
            MemorySnapshot object with current memory state
        """
        try:
            # Get process memory info
            memory_info = self.process.memory_info()
            memory_percent = self.process.memory_percent()
            
            # Get system memory info
            system_memory = psutil.virtual_memory()
            
            # Get garbage collection info
            gc_stats = gc.get_stats()
            gc_collections = {i: stats['collections'] for i, stats in enumerate(gc_stats)}
            gc_objects = len(gc.get_objects())
            
            snapshot = MemorySnapshot(
                timestamp=datetime.now(),
                rss_mb=memory_info.rss / 1024 / 1024,
                vms_mb=memory_info.vms / 1024 / 1024,
                percent=memory_percent,
                available_mb=system_memory.available / 1024 / 1024,
                gc_objects=gc_objects,
                gc_collections=gc_collections
            )
            
            # Add to history
            self.memory_history.append(snapshot)
            
            # Set baseline if not set
            if self.baseline_snapshot is None:
                self.baseline_snapshot = snapshot
                self.logger.debug(f"Memory baseline set: {snapshot.rss_mb:.1f} MB")
            
            return snapshot
            
        except Exception as e:
            self.logger.error(f"Failed to take memory snapshot: {e}")
            # Return minimal snapshot
            return MemorySnapshot(
                timestamp=datetime.now(),
                rss_mb=0.0,
                vms_mb=0.0,
                percent=0.0,
                available_mb=0.0,
                gc_objects=0
            )
    
    def _check_thresholds(self, snapshot: MemorySnapshot) -> None:
        """Check memory usage against thresholds and generate alerts."""
        memory_mb = snapshot.rss_mb
        
        # Check critical threshold
        if memory_mb > self.critical_threshold_mb:
            alert = MemoryAlert(
                alert_type="high_memory_usage",
                severity="critical",
                message=f"Critical memory usage: {memory_mb:.1f} MB (threshold: {self.critical_threshold_mb} MB)",
                timestamp=snapshot.timestamp,
                memory_usage_mb=memory_mb,
                threshold_mb=self.critical_threshold_mb
            )
            self._trigger_alert(alert)
            
        # Check warning threshold
        elif memory_mb > self.warning_threshold_mb:
            alert = MemoryAlert(
                alert_type="high_memory_usage",
                severity="warning",
                message=f"High memory usage: {memory_mb:.1f} MB (threshold: {self.warning_threshold_mb} MB)",
                timestamp=snapshot.timestamp,
                memory_usage_mb=memory_mb,
                threshold_mb=self.warning_threshold_mb
            )
            self._trigger_alert(alert)
        
        # Check available system memory
        if snapshot.available_mb < 512:  # Less than 512MB available
            alert = MemoryAlert(
                alert_type="low_system_memory",
                severity="warning" if snapshot.available_mb > 256 else "critical",
                message=f"Low system memory available: {snapshot.available_mb:.1f} MB",
                timestamp=snapshot.timestamp,
                memory_usage_mb=memory_mb
            )
            self._trigger_alert(alert)
    
    def _check_for_leaks(self, snapshot: MemorySnapshot) -> None:
        """Check for potential memory leaks."""
        if not self.leak_detection_enabled or not self.baseline_snapshot:
            return
        
        # Check for significant memory growth
        memory_growth = snapshot.rss_mb - self.baseline_snapshot.rss_mb
        
        if memory_growth > self.leak_threshold_mb:
            # Check if growth is sustained (not just a temporary spike)
            if len(self.memory_history) >= 5:
                recent_snapshots = list(self.memory_history)[-5:]
                avg_recent_memory = sum(s.rss_mb for s in recent_snapshots) / len(recent_snapshots)
                
                if avg_recent_memory > self.baseline_snapshot.rss_mb + self.leak_threshold_mb:
                    alert = MemoryAlert(
                        alert_type="potential_memory_leak",
                        severity="warning",
                        message=f"Potential memory leak detected: {memory_growth:.1f} MB growth from baseline",
                        timestamp=snapshot.timestamp,
                        memory_usage_mb=snapshot.rss_mb
                    )
                    self._trigger_alert(alert)
                    
                    # Update baseline to prevent repeated alerts
                    self.baseline_snapshot = snapshot
    
    def _trigger_alert(self, alert: MemoryAlert) -> None:
        """Trigger a memory alert."""
        # Avoid duplicate alerts within short time window
        recent_alerts = [a for a in self.alerts[-10:] 
                        if a.alert_type == alert.alert_type and 
                        (alert.timestamp - a.timestamp).total_seconds() < 300]  # 5 minutes
        
        if recent_alerts:
            return  # Skip duplicate alert
        
        self.alerts.append(alert)
        
        # Log the alert
        if alert.severity == "critical":
            self.logger.critical(alert.message)
        else:
            self.logger.warning(alert.message)
        
        # Call registered callbacks
        for callback in self.alert_callbacks:
            try:
                callback(alert)
            except Exception as e:
                self.logger.error(f"Error in memory alert callback: {e}")
    
    def add_alert_callback(self, callback: Callable[[MemoryAlert], None]) -> None:
        """Add a callback function for memory alerts.
        
        Args:
            callback: Function to call when alerts are triggered
        """
        self.alert_callbacks.append(callback)
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get comprehensive memory statistics.
        
        Returns:
            Dictionary containing memory statistics
        """
        if not self.memory_history:
            return {}
        
        current = self.memory_history[-1]
        
        # Calculate statistics over recent history
        recent_snapshots = list(self.memory_history)[-60:]  # Last 60 snapshots
        
        if len(recent_snapshots) > 1:
            memory_values = [s.rss_mb for s in recent_snapshots]
            avg_memory = sum(memory_values) / len(memory_values)
            min_memory = min(memory_values)
            max_memory = max(memory_values)
            
            # Calculate memory trend
            if len(recent_snapshots) >= 10:
                first_half = memory_values[:len(memory_values)//2]
                second_half = memory_values[len(memory_values)//2:]
                trend = (sum(second_half) / len(second_half)) - (sum(first_half) / len(first_half))
            else:
                trend = 0.0
        else:
            avg_memory = current.rss_mb
            min_memory = current.rss_mb
            max_memory = current.rss_mb
            trend = 0.0
        
        return {
            'current_memory_mb': current.rss_mb,
            'current_memory_percent': current.percent,
            'available_system_memory_mb': current.available_mb,
            'average_memory_mb': round(avg_memory, 2),
            'min_memory_mb': round(min_memory, 2),
            'max_memory_mb': round(max_memory, 2),
            'memory_trend_mb': round(trend, 2),
            'gc_objects': current.gc_objects,
            'baseline_memory_mb': self.baseline_snapshot.rss_mb if self.baseline_snapshot else 0,
            'memory_growth_mb': round(current.rss_mb - (self.baseline_snapshot.rss_mb if self.baseline_snapshot else 0), 2),
            'warning_threshold_mb': self.warning_threshold_mb,
            'critical_threshold_mb': self.critical_threshold_mb,
            'total_alerts': len(self.alerts),
            'recent_alerts': len([a for a in self.alerts if (datetime.now() - a.timestamp).total_seconds() < 3600])
        }
    
    @profile_performance(operation="memory_optimization")
    def optimize_memory(self) -> Dict[str, Any]:
        """Perform memory optimization operations.
        
        Returns:
            Dictionary with optimization results
        """
        before_snapshot = self.take_snapshot()
        
        optimization_results = {
            'memory_before_mb': before_snapshot.rss_mb,
            'memory_after_mb': 0,
            'memory_freed_mb': 0,
            'gc_collections_triggered': 0,
            'optimizations_performed': []
        }
        
        try:
            # Force garbage collection
            gc_collected = []
            for generation in range(3):
                collected = gc.collect(generation)
                gc_collected.append(collected)
                if collected > 0:
                    optimization_results['optimizations_performed'].append(
                        f"GC generation {generation}: {collected} objects collected"
                    )
            
            optimization_results['gc_collections_triggered'] = sum(gc_collected)
            
            # Clear performance profiler cache if it's getting large
            profiler = get_profiler()
            if len(profiler.metrics) > 5000:
                old_count = len(profiler.metrics)
                profiler.metrics = deque(list(profiler.metrics)[-1000:], maxlen=profiler.max_metrics)
                optimization_results['optimizations_performed'].append(
                    f"Profiler cache reduced from {old_count} to {len(profiler.metrics)} entries"
                )
            
            # Clear old memory history if it's at capacity
            if len(self.memory_history) >= self.history_size * 0.9:
                old_count = len(self.memory_history)
                # Keep only the most recent half
                recent_history = list(self.memory_history)[-(self.history_size // 2):]
                self.memory_history.clear()
                self.memory_history.extend(recent_history)
                optimization_results['optimizations_performed'].append(
                    f"Memory history reduced from {old_count} to {len(self.memory_history)} entries"
                )
            
            # Take after snapshot
            after_snapshot = self.take_snapshot()
            optimization_results['memory_after_mb'] = after_snapshot.rss_mb
            optimization_results['memory_freed_mb'] = before_snapshot.rss_mb - after_snapshot.rss_mb
            
            if optimization_results['memory_freed_mb'] > 0:
                self.logger.info(f"Memory optimization freed {optimization_results['memory_freed_mb']:.1f} MB")
            
            return optimization_results
            
        except Exception as e:
            self.logger.error(f"Memory optimization failed: {e}")
            optimization_results['error'] = str(e)
            return optimization_results
    
    def track_objects(self, object_type: str, objects: List[Any]) -> None:
        """Track objects for leak detection.
        
        Args:
            object_type: Type/category of objects to track
            objects: List of objects to track
        """
        if object_type not in self.tracked_objects:
            self.tracked_objects[object_type] = weakref.WeakSet()
        
        for obj in objects:
            try:
                self.tracked_objects[object_type].add(obj)
            except TypeError:
                # Object type doesn't support weak references
                pass
    
    def get_tracked_object_counts(self) -> Dict[str, int]:
        """Get counts of tracked objects by type.
        
        Returns:
            Dictionary mapping object types to counts
        """
        return {
            object_type: len(weak_set)
            for object_type, weak_set in self.tracked_objects.items()
        }
    
    def generate_memory_report(self, output_path: str = None) -> str:
        """Generate a comprehensive memory usage report.
        
        Args:
            output_path: Optional path to save report file
            
        Returns:
            Path to generated report file
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
            output_path = f"memory_report_{timestamp}.json"
        
        try:
            report_data = {
                'report_timestamp': datetime.now().isoformat(),
                'memory_statistics': self.get_memory_stats(),
                'recent_alerts': [alert.to_dict() for alert in self.alerts[-50:]],  # Last 50 alerts
                'memory_history': [snapshot.to_dict() for snapshot in list(self.memory_history)[-100:]],  # Last 100 snapshots
                'tracked_objects': self.get_tracked_object_counts(),
                'configuration': {
                    'warning_threshold_mb': self.warning_threshold_mb,
                    'critical_threshold_mb': self.critical_threshold_mb,
                    'monitoring_interval': self.monitoring_interval,
                    'leak_detection_enabled': self.leak_detection_enabled,
                    'leak_threshold_mb': self.leak_threshold_mb
                }
            }
            
            import json
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Memory report generated: {output_path}")
            return output_path
            
        except Exception as e:
            self.logger.error(f"Failed to generate memory report: {e}")
            return ""


# Global memory monitor instance
_global_memory_monitor: Optional[MemoryMonitor] = None


def get_memory_monitor() -> MemoryMonitor:
    """Get the global memory monitor instance."""
    global _global_memory_monitor
    if _global_memory_monitor is None:
        _global_memory_monitor = MemoryMonitor()
    return _global_memory_monitor


def memory_usage_alert_handler(alert: MemoryAlert) -> None:
    """Default alert handler that logs performance metrics."""
    logger = logging.getLogger("memory_monitor")
    
    # Log as performance metric for integration with existing logging
    log_performance_metric(
        logger=logger,
        operation="memory_alert",
        duration=0,  # Not applicable for alerts
        context={
            'alert_type': alert.alert_type,
            'severity': alert.severity,
            'memory_usage_mb': alert.memory_usage_mb,
            'threshold_mb': alert.threshold_mb,
            'message': alert.message
        }
    )


# Auto-configure default alert handler
def configure_default_monitoring():
    """Configure default memory monitoring with alert handler."""
    monitor = get_memory_monitor()
    monitor.add_alert_callback(memory_usage_alert_handler)
    return monitor