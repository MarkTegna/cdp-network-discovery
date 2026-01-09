"""
Performance profiling and monitoring utilities for CDP Network Discovery Tool.

This module provides decorators and utilities for measuring performance,
tracking resource usage, and collecting metrics for optimization analysis.

Author: Mark Oldham
"""

import time
import functools
import threading
import psutil
import logging
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict, deque
import json
from pathlib import Path

from ..logging_config import log_performance_metric


@dataclass
class PerformanceMetric:
    """Data class for storing performance measurement data."""
    operation: str
    start_time: float
    end_time: float
    duration: float
    memory_before: float
    memory_after: float
    memory_delta: float
    cpu_percent: float
    thread_id: int
    timestamp: datetime
    context: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert metric to dictionary for serialization."""
        return {
            'operation': self.operation,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'duration': self.duration,
            'memory_before': self.memory_before,
            'memory_after': self.memory_after,
            'memory_delta': self.memory_delta,
            'cpu_percent': self.cpu_percent,
            'thread_id': self.thread_id,
            'timestamp': self.timestamp.isoformat(),
            'context': self.context
        }


class PerformanceProfiler:
    """Performance profiling and metrics collection system."""
    
    def __init__(self, max_metrics: int = 10000):
        """Initialize performance profiler.
        
        Args:
            max_metrics: Maximum number of metrics to keep in memory
        """
        self.max_metrics = max_metrics
        self.metrics: deque = deque(maxlen=max_metrics)
        self.operation_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            'count': 0,
            'total_duration': 0.0,
            'min_duration': float('inf'),
            'max_duration': 0.0,
            'avg_duration': 0.0,
            'total_memory_delta': 0.0,
            'avg_memory_delta': 0.0
        })
        self.lock = threading.Lock()
        self.logger = logging.getLogger(__name__)
        self.process = psutil.Process()
        
    def record_metric(self, metric: PerformanceMetric) -> None:
        """Record a performance metric.
        
        Args:
            metric: Performance metric to record
        """
        with self.lock:
            self.metrics.append(metric)
            
            # Update operation statistics
            stats = self.operation_stats[metric.operation]
            stats['count'] += 1
            stats['total_duration'] += metric.duration
            stats['min_duration'] = min(stats['min_duration'], metric.duration)
            stats['max_duration'] = max(stats['max_duration'], metric.duration)
            stats['avg_duration'] = stats['total_duration'] / stats['count']
            stats['total_memory_delta'] += metric.memory_delta
            stats['avg_memory_delta'] = stats['total_memory_delta'] / stats['count']
    
    def get_operation_stats(self, operation: str = None) -> Dict[str, Any]:
        """Get performance statistics for operations.
        
        Args:
            operation: Specific operation to get stats for, or None for all
            
        Returns:
            Dictionary containing performance statistics
        """
        with self.lock:
            if operation:
                return dict(self.operation_stats.get(operation, {}))
            return {op: dict(stats) for op, stats in self.operation_stats.items()}
    
    def get_recent_metrics(self, count: int = 100, operation: str = None) -> List[PerformanceMetric]:
        """Get recent performance metrics.
        
        Args:
            count: Number of recent metrics to return
            operation: Filter by specific operation, or None for all
            
        Returns:
            List of recent performance metrics
        """
        with self.lock:
            recent = list(self.metrics)[-count:]
            if operation:
                recent = [m for m in recent if m.operation == operation]
            return recent
    
    def export_metrics(self, filepath: str, operation: str = None) -> None:
        """Export metrics to JSON file.
        
        Args:
            filepath: Path to export file
            operation: Filter by specific operation, or None for all
        """
        metrics_data = []
        stats_data = self.get_operation_stats(operation)
        
        with self.lock:
            for metric in self.metrics:
                if operation is None or metric.operation == operation:
                    metrics_data.append(metric.to_dict())
        
        export_data = {
            'export_timestamp': datetime.now().isoformat(),
            'operation_filter': operation,
            'metrics_count': len(metrics_data),
            'operation_stats': stats_data,
            'metrics': metrics_data
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Exported {len(metrics_data)} metrics to {filepath}")
    
    def clear_metrics(self) -> None:
        """Clear all stored metrics and statistics."""
        with self.lock:
            self.metrics.clear()
            self.operation_stats.clear()
        self.logger.info("Performance metrics cleared")
    
    def get_memory_usage(self) -> float:
        """Get current memory usage in MB.
        
        Returns:
            Current memory usage in megabytes
        """
        try:
            return self.process.memory_info().rss / 1024 / 1024
        except Exception:
            return 0.0
    
    def get_cpu_percent(self) -> float:
        """Get current CPU usage percentage.
        
        Returns:
            Current CPU usage percentage
        """
        try:
            return self.process.cpu_percent()
        except Exception:
            return 0.0


# Global profiler instance
_global_profiler: Optional[PerformanceProfiler] = None


def get_profiler() -> PerformanceProfiler:
    """Get the global performance profiler instance."""
    global _global_profiler
    if _global_profiler is None:
        _global_profiler = PerformanceProfiler()
    return _global_profiler


def profile_performance(operation: str = None, include_context: bool = True):
    """Decorator for profiling function performance.
    
    Args:
        operation: Name of the operation (defaults to function name)
        include_context: Whether to include function arguments in context
        
    Returns:
        Decorated function with performance profiling
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            profiler = get_profiler()
            op_name = operation or f"{func.__module__}.{func.__name__}"
            
            # Collect context information
            context = {}
            if include_context:
                try:
                    # Add function arguments (excluding sensitive data)
                    context['args_count'] = len(args)
                    context['kwargs_keys'] = list(kwargs.keys())
                    
                    # Add specific context for known operations
                    if 'device' in kwargs:
                        context['device'] = str(kwargs['device'])[:50]  # Truncate long values
                    if 'host' in kwargs:
                        context['host'] = str(kwargs['host'])
                    if 'concurrency' in kwargs:
                        context['concurrency'] = kwargs['concurrency']
                        
                except Exception:
                    pass  # Don't fail if context collection fails
            
            # Record performance metrics
            start_time = time.time()
            memory_before = profiler.get_memory_usage()
            cpu_percent = profiler.get_cpu_percent()
            
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                end_time = time.time()
                memory_after = profiler.get_memory_usage()
                duration = end_time - start_time
                
                # Create performance metric
                metric = PerformanceMetric(
                    operation=op_name,
                    start_time=start_time,
                    end_time=end_time,
                    duration=duration,
                    memory_before=memory_before,
                    memory_after=memory_after,
                    memory_delta=memory_after - memory_before,
                    cpu_percent=cpu_percent,
                    thread_id=threading.get_ident(),
                    timestamp=datetime.now(),
                    context=context
                )
                
                # Record the metric
                profiler.record_metric(metric)
                
                # Log performance if duration is significant
                if duration > 0.1:  # Log operations taking more than 100ms
                    logger = logging.getLogger(func.__module__)
                    log_performance_metric(
                        logger=logger,
                        operation=op_name,
                        duration=duration,
                        context={
                            'memory_delta_mb': round(metric.memory_delta, 2),
                            'cpu_percent': cpu_percent,
                            **context
                        }
                    )
        
        return wrapper
    return decorator


def profile_memory_usage(func: Callable) -> Callable:
    """Decorator specifically for monitoring memory usage of functions.
    
    Args:
        func: Function to monitor
        
    Returns:
        Decorated function with memory monitoring
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        profiler = get_profiler()
        memory_before = profiler.get_memory_usage()
        
        try:
            result = func(*args, **kwargs)
            return result
        finally:
            memory_after = profiler.get_memory_usage()
            memory_delta = memory_after - memory_before
            
            # Log significant memory changes
            if abs(memory_delta) > 10:  # Log changes > 10MB
                logger = logging.getLogger(func.__module__)
                logger.info(
                    f"Memory usage change in {func.__name__}: "
                    f"{memory_delta:+.1f} MB (before: {memory_before:.1f} MB, "
                    f"after: {memory_after:.1f} MB)"
                )
    
    return wrapper


class PerformanceContext:
    """Context manager for measuring performance of code blocks."""
    
    def __init__(self, operation: str, context: Dict[str, Any] = None):
        """Initialize performance context.
        
        Args:
            operation: Name of the operation being measured
            context: Additional context information
        """
        self.operation = operation
        self.context = context or {}
        self.profiler = get_profiler()
        self.start_time = None
        self.memory_before = None
        self.cpu_percent = None
    
    def __enter__(self):
        """Start performance measurement."""
        self.start_time = time.time()
        self.memory_before = self.profiler.get_memory_usage()
        self.cpu_percent = self.profiler.get_cpu_percent()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """End performance measurement and record metric."""
        end_time = time.time()
        memory_after = self.profiler.get_memory_usage()
        duration = end_time - self.start_time
        
        # Create and record metric
        metric = PerformanceMetric(
            operation=self.operation,
            start_time=self.start_time,
            end_time=end_time,
            duration=duration,
            memory_before=self.memory_before,
            memory_after=memory_after,
            memory_delta=memory_after - self.memory_before,
            cpu_percent=self.cpu_percent,
            thread_id=threading.get_ident(),
            timestamp=datetime.now(),
            context=self.context
        )
        
        self.profiler.record_metric(metric)


def create_performance_report(output_dir: str = "./reports") -> str:
    """Create a comprehensive performance report.
    
    Args:
        output_dir: Directory to save the report
        
    Returns:
        Path to the generated report file
    """
    profiler = get_profiler()
    timestamp = datetime.now().strftime("%Y%m%d-%H-%M")
    report_path = Path(output_dir) / f"performance_report_{timestamp}.json"
    
    # Ensure output directory exists
    report_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Export all metrics
    profiler.export_metrics(str(report_path))
    
    return str(report_path)