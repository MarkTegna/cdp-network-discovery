"""
Metrics Collection and Reporting System for CDP Network Discovery Tool.

This module provides comprehensive metrics collection, Prometheus export,
custom dashboards, performance trend analysis, and alerting capabilities.

Author: Mark Oldham
"""

import time
import threading
import json
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
from pathlib import Path
import statistics

try:
    from prometheus_client import Counter, Histogram, Gauge, Summary, CollectorRegistry, generate_latest
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


@dataclass
class MetricValue:
    """Individual metric value with timestamp."""
    value: float
    timestamp: datetime
    labels: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'value': self.value,
            'timestamp': self.timestamp.isoformat(),
            'labels': self.labels
        }


@dataclass
class MetricSeries:
    """Time series of metric values."""
    name: str
    description: str
    metric_type: str  # counter, gauge, histogram, summary
    values: deque = field(default_factory=lambda: deque(maxlen=1000))
    
    def add_value(self, value: float, labels: Dict[str, str] = None):
        """Add a new value to the series."""
        metric_value = MetricValue(
            value=value,
            timestamp=datetime.now(),
            labels=labels or {}
        )
        self.values.append(metric_value)
    
    def get_latest_value(self) -> Optional[MetricValue]:
        """Get the most recent value."""
        return self.values[-1] if self.values else None
    
    def get_values_in_range(self, start_time: datetime, end_time: datetime) -> List[MetricValue]:
        """Get values within a time range."""
        return [
            value for value in self.values
            if start_time <= value.timestamp <= end_time
        ]
    
    def calculate_statistics(self, duration_minutes: int = 60) -> Dict[str, float]:
        """Calculate statistics for recent values."""
        cutoff_time = datetime.now() - timedelta(minutes=duration_minutes)
        recent_values = [
            value.value for value in self.values
            if value.timestamp >= cutoff_time
        ]
        
        if not recent_values:
            return {}
        
        return {
            'count': len(recent_values),
            'min': min(recent_values),
            'max': max(recent_values),
            'mean': statistics.mean(recent_values),
            'median': statistics.median(recent_values),
            'stdev': statistics.stdev(recent_values) if len(recent_values) > 1 else 0.0,
            'sum': sum(recent_values)
        }


class AlertRule:
    """Alert rule for metric monitoring."""
    
    def __init__(self, name: str, metric_name: str, condition: str, 
                 threshold: float, duration_minutes: int = 5,
                 callback: Callable[[str, Dict], None] = None):
        """Initialize alert rule.
        
        Args:
            name: Alert rule name
            metric_name: Name of metric to monitor
            condition: Condition ('>', '<', '>=', '<=', '==', '!=')
            threshold: Threshold value
            duration_minutes: How long condition must persist
            callback: Function to call when alert fires
        """
        self.name = name
        self.metric_name = metric_name
        self.condition = condition
        self.threshold = threshold
        self.duration_minutes = duration_minutes
        self.callback = callback
        self.last_alert_time = None
        self.alert_active = False
    
    def evaluate(self, metric_series: MetricSeries) -> bool:
        """Evaluate if alert condition is met."""
        if not metric_series.values:
            return False
        
        # Check if condition has been met for the required duration
        cutoff_time = datetime.now() - timedelta(minutes=self.duration_minutes)
        recent_values = [
            value for value in metric_series.values
            if value.timestamp >= cutoff_time
        ]
        
        if not recent_values:
            return False
        
        # Check if all recent values meet the condition
        condition_met = True
        for value in recent_values:
            if not self._check_condition(value.value):
                condition_met = False
                break
        
        # Fire alert if condition is met and not already active
        if condition_met and not self.alert_active:
            self.alert_active = True
            self.last_alert_time = datetime.now()
            
            if self.callback:
                alert_data = {
                    'rule_name': self.name,
                    'metric_name': self.metric_name,
                    'condition': f"{self.condition} {self.threshold}",
                    'current_value': recent_values[-1].value,
                    'duration_minutes': self.duration_minutes,
                    'timestamp': datetime.now().isoformat()
                }
                self.callback(self.name, alert_data)
            
            return True
        
        # Clear alert if condition is no longer met
        elif not condition_met and self.alert_active:
            self.alert_active = False
        
        return False
    
    def _check_condition(self, value: float) -> bool:
        """Check if a single value meets the condition."""
        if self.condition == '>':
            return value > self.threshold
        elif self.condition == '<':
            return value < self.threshold
        elif self.condition == '>=':
            return value >= self.threshold
        elif self.condition == '<=':
            return value <= self.threshold
        elif self.condition == '==':
            return abs(value - self.threshold) < 1e-9
        elif self.condition == '!=':
            return abs(value - self.threshold) >= 1e-9
        else:
            return False


class MetricsCollector:
    """Central metrics collection and management system."""
    
    def __init__(self, enable_prometheus: bool = True, 
                 prometheus_port: int = 8000,
                 retention_hours: int = 24):
        """Initialize metrics collector.
        
        Args:
            enable_prometheus: Enable Prometheus metrics export
            prometheus_port: Port for Prometheus metrics server
            retention_hours: How long to retain metrics in memory
        """
        self.logger = logging.getLogger(__name__)
        self.enable_prometheus = enable_prometheus and PROMETHEUS_AVAILABLE
        self.prometheus_port = prometheus_port
        self.retention_hours = retention_hours
        
        # Metric storage
        self.metrics: Dict[str, MetricSeries] = {}
        self.alert_rules: List[AlertRule] = []
        
        # Prometheus metrics
        if self.enable_prometheus:
            self.prometheus_registry = CollectorRegistry()
            self.prometheus_metrics = {}
            self._setup_prometheus_metrics()
        
        # Background thread for cleanup and alerting
        self._running = False
        self._background_thread = None
        
        # Built-in metrics
        self._setup_builtin_metrics()
    
    def _setup_builtin_metrics(self):
        """Set up built-in system metrics."""
        # Discovery metrics
        self.register_metric("discovery_duration_seconds", "Discovery execution time", "histogram")
        self.register_metric("discovery_devices_total", "Total devices discovered", "counter")
        self.register_metric("discovery_links_total", "Total links discovered", "counter")
        self.register_metric("discovery_failures_total", "Total discovery failures", "counter")
        
        # Performance metrics
        self.register_metric("memory_usage_mb", "Memory usage in MB", "gauge")
        self.register_metric("cpu_usage_percent", "CPU usage percentage", "gauge")
        self.register_metric("connection_pool_size", "Active connections in pool", "gauge")
        self.register_metric("connection_pool_utilization", "Connection pool utilization", "gauge")
        
        # Export metrics
        self.register_metric("export_duration_seconds", "Export execution time", "histogram")
        self.register_metric("export_file_size_bytes", "Exported file size", "gauge")
        self.register_metric("export_success_total", "Successful exports", "counter")
        self.register_metric("export_failures_total", "Failed exports", "counter")
        
        # Health metrics
        self.register_metric("health_check_duration_seconds", "Health check duration", "histogram")
        self.register_metric("health_status", "Overall health status (1=healthy, 0=unhealthy)", "gauge")
        
        # Custom application metrics
        self.register_metric("cdp_parsing_duration_seconds", "CDP parsing time", "histogram")
        self.register_metric("ssh_connection_duration_seconds", "SSH connection time", "histogram")
        self.register_metric("device_inventory_collection_duration_seconds", "Device inventory collection time", "histogram")
    
    def _setup_prometheus_metrics(self):
        """Set up Prometheus metric objects."""
        if not self.enable_prometheus:
            return
        
        # Create Prometheus metric objects that will be populated dynamically
        self.prometheus_counters = {}
        self.prometheus_gauges = {}
        self.prometheus_histograms = {}
        self.prometheus_summaries = {}
    
    def register_metric(self, name: str, description: str, metric_type: str):
        """Register a new metric.
        
        Args:
            name: Metric name
            description: Metric description
            metric_type: Type (counter, gauge, histogram, summary)
        """
        if name in self.metrics:
            self.logger.warning(f"Metric {name} already registered")
            return
        
        self.metrics[name] = MetricSeries(
            name=name,
            description=description,
            metric_type=metric_type
        )
        
        # Create corresponding Prometheus metric
        if self.enable_prometheus:
            self._create_prometheus_metric(name, description, metric_type)
        
        self.logger.debug(f"Registered metric: {name} ({metric_type})")
    
    def _create_prometheus_metric(self, name: str, description: str, metric_type: str):
        """Create Prometheus metric object."""
        if metric_type == "counter":
            self.prometheus_counters[name] = Counter(
                name, description, registry=self.prometheus_registry
            )
        elif metric_type == "gauge":
            self.prometheus_gauges[name] = Gauge(
                name, description, registry=self.prometheus_registry
            )
        elif metric_type == "histogram":
            self.prometheus_histograms[name] = Histogram(
                name, description, registry=self.prometheus_registry
            )
        elif metric_type == "summary":
            self.prometheus_summaries[name] = Summary(
                name, description, registry=self.prometheus_registry
            )
    
    def record_metric(self, name: str, value: float, labels: Dict[str, str] = None):
        """Record a metric value.
        
        Args:
            name: Metric name
            value: Metric value
            labels: Optional labels for the metric
        """
        if name not in self.metrics:
            self.logger.warning(f"Metric {name} not registered")
            return
        
        # Add to internal storage
        self.metrics[name].add_value(value, labels)
        
        # Update Prometheus metric
        if self.enable_prometheus:
            self._update_prometheus_metric(name, value, labels)
        
        self.logger.debug(f"Recorded metric {name}: {value}")
    
    def _update_prometheus_metric(self, name: str, value: float, labels: Dict[str, str] = None):
        """Update Prometheus metric."""
        labels = labels or {}
        
        if name in self.prometheus_counters:
            if labels:
                self.prometheus_counters[name].labels(**labels).inc(value)
            else:
                self.prometheus_counters[name].inc(value)
        
        elif name in self.prometheus_gauges:
            if labels:
                self.prometheus_gauges[name].labels(**labels).set(value)
            else:
                self.prometheus_gauges[name].set(value)
        
        elif name in self.prometheus_histograms:
            if labels:
                self.prometheus_histograms[name].labels(**labels).observe(value)
            else:
                self.prometheus_histograms[name].observe(value)
        
        elif name in self.prometheus_summaries:
            if labels:
                self.prometheus_summaries[name].labels(**labels).observe(value)
            else:
                self.prometheus_summaries[name].observe(value)
    
    def increment_counter(self, name: str, value: float = 1.0, labels: Dict[str, str] = None):
        """Increment a counter metric."""
        if name in self.metrics and self.metrics[name].metric_type == "counter":
            current_value = 0.0
            latest = self.metrics[name].get_latest_value()
            if latest:
                current_value = latest.value
            
            self.record_metric(name, current_value + value, labels)
        else:
            self.logger.warning(f"Counter metric {name} not found or wrong type")
    
    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None):
        """Set a gauge metric value."""
        if name in self.metrics and self.metrics[name].metric_type == "gauge":
            self.record_metric(name, value, labels)
        else:
            self.logger.warning(f"Gauge metric {name} not found or wrong type")
    
    def observe_histogram(self, name: str, value: float, labels: Dict[str, str] = None):
        """Observe a value for histogram metric."""
        if name in self.metrics and self.metrics[name].metric_type == "histogram":
            self.record_metric(name, value, labels)
        else:
            self.logger.warning(f"Histogram metric {name} not found or wrong type")
    
    def add_alert_rule(self, rule: AlertRule):
        """Add an alert rule."""
        self.alert_rules.append(rule)
        self.logger.info(f"Added alert rule: {rule.name}")
    
    def remove_alert_rule(self, rule_name: str):
        """Remove an alert rule by name."""
        self.alert_rules = [rule for rule in self.alert_rules if rule.name != rule_name]
        self.logger.info(f"Removed alert rule: {rule_name}")
    
    def get_metric_statistics(self, name: str, duration_minutes: int = 60) -> Dict[str, float]:
        """Get statistics for a metric."""
        if name not in self.metrics:
            return {}
        
        return self.metrics[name].calculate_statistics(duration_minutes)
    
    def get_all_metrics_summary(self) -> Dict[str, Any]:
        """Get summary of all metrics."""
        summary = {}
        
        for name, metric_series in self.metrics.items():
            latest_value = metric_series.get_latest_value()
            stats = metric_series.calculate_statistics(60)  # Last hour
            
            summary[name] = {
                'description': metric_series.description,
                'type': metric_series.metric_type,
                'latest_value': latest_value.value if latest_value else None,
                'latest_timestamp': latest_value.timestamp.isoformat() if latest_value else None,
                'statistics': stats,
                'total_values': len(metric_series.values)
            }
        
        return summary
    
    def export_prometheus_metrics(self) -> str:
        """Export metrics in Prometheus format."""
        if not self.enable_prometheus:
            return "Prometheus export not enabled"
        
        return generate_latest(self.prometheus_registry).decode('utf-8')
    
    def start_background_tasks(self):
        """Start background tasks for cleanup and alerting."""
        if self._running:
            return
        
        self._running = True
        self._background_thread = threading.Thread(target=self._background_worker, daemon=True)
        self._background_thread.start()
        self.logger.info("Started metrics background tasks")
    
    def stop_background_tasks(self):
        """Stop background tasks."""
        self._running = False
        if self._background_thread:
            self._background_thread.join(timeout=5)
        self.logger.info("Stopped metrics background tasks")
    
    def _background_worker(self):
        """Background worker for cleanup and alerting."""
        while self._running:
            try:
                # Clean up old metrics
                self._cleanup_old_metrics()
                
                # Evaluate alert rules
                self._evaluate_alerts()
                
                # Sleep for 30 seconds
                time.sleep(30)
                
            except Exception as e:
                self.logger.error(f"Error in metrics background worker: {e}")
                time.sleep(60)  # Wait longer on error
    
    def _cleanup_old_metrics(self):
        """Remove old metric values to prevent memory bloat."""
        cutoff_time = datetime.now() - timedelta(hours=self.retention_hours)
        
        for metric_series in self.metrics.values():
            # Remove old values
            while (metric_series.values and 
                   metric_series.values[0].timestamp < cutoff_time):
                metric_series.values.popleft()
    
    def _evaluate_alerts(self):
        """Evaluate all alert rules."""
        for rule in self.alert_rules:
            if rule.metric_name in self.metrics:
                try:
                    rule.evaluate(self.metrics[rule.metric_name])
                except Exception as e:
                    self.logger.error(f"Error evaluating alert rule {rule.name}: {e}")
    
    def generate_dashboard_data(self) -> Dict[str, Any]:
        """Generate data for custom dashboard."""
        dashboard_data = {
            'timestamp': datetime.now().isoformat(),
            'metrics_summary': self.get_all_metrics_summary(),
            'active_alerts': [
                {
                    'name': rule.name,
                    'metric': rule.metric_name,
                    'condition': f"{rule.condition} {rule.threshold}",
                    'active': rule.alert_active,
                    'last_alert': rule.last_alert_time.isoformat() if rule.last_alert_time else None
                }
                for rule in self.alert_rules
            ],
            'system_health': self._calculate_system_health()
        }
        
        return dashboard_data
    
    def _calculate_system_health(self) -> Dict[str, Any]:
        """Calculate overall system health score."""
        health_score = 100.0
        health_issues = []
        
        # Check recent discovery success rate
        discovery_stats = self.get_metric_statistics("discovery_failures_total", 60)
        if discovery_stats and discovery_stats.get('sum', 0) > 0:
            health_score -= 20
            health_issues.append("Recent discovery failures detected")
        
        # Check memory usage
        memory_stats = self.get_metric_statistics("memory_usage_mb", 15)
        if memory_stats and memory_stats.get('max', 0) > 1000:  # 1GB
            health_score -= 15
            health_issues.append("High memory usage detected")
        
        # Check active alerts
        active_alerts = sum(1 for rule in self.alert_rules if rule.alert_active)
        if active_alerts > 0:
            health_score -= (active_alerts * 10)
            health_issues.append(f"{active_alerts} active alerts")
        
        # Ensure health score doesn't go below 0
        health_score = max(0.0, health_score)
        
        return {
            'score': health_score,
            'status': 'healthy' if health_score >= 80 else 'degraded' if health_score >= 50 else 'unhealthy',
            'issues': health_issues
        }
    
    def export_metrics_to_file(self, file_path: str, format: str = 'json'):
        """Export metrics to file.
        
        Args:
            file_path: Output file path
            format: Export format ('json', 'csv', 'prometheus')
        """
        file_path = Path(file_path)
        
        if format == 'json':
            data = {
                'export_timestamp': datetime.now().isoformat(),
                'metrics': {}
            }
            
            for name, metric_series in self.metrics.items():
                data['metrics'][name] = {
                    'description': metric_series.description,
                    'type': metric_series.metric_type,
                    'values': [value.to_dict() for value in metric_series.values]
                }
            
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2)
        
        elif format == 'prometheus':
            prometheus_data = self.export_prometheus_metrics()
            with open(file_path, 'w') as f:
                f.write(prometheus_data)
        
        elif format == 'csv':
            import csv
            with open(file_path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['metric_name', 'timestamp', 'value', 'labels'])
                
                for name, metric_series in self.metrics.items():
                    for value in metric_series.values:
                        labels_str = json.dumps(value.labels) if value.labels else ''
                        writer.writerow([name, value.timestamp.isoformat(), value.value, labels_str])
        
        self.logger.info(f"Exported metrics to {file_path} in {format} format")


# Global metrics collector instance
_metrics_collector = None


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector instance."""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
        _metrics_collector.start_background_tasks()
    return _metrics_collector


def setup_default_alerts(collector: MetricsCollector):
    """Set up default alert rules."""
    def alert_callback(rule_name: str, alert_data: Dict[str, Any]):
        """Default alert callback that logs alerts."""
        logger = logging.getLogger("metrics_alerts")
        logger.warning(f"ALERT: {rule_name} - {alert_data}")
    
    # High memory usage alert
    collector.add_alert_rule(AlertRule(
        name="high_memory_usage",
        metric_name="memory_usage_mb",
        condition=">",
        threshold=1500.0,  # 1.5GB
        duration_minutes=5,
        callback=alert_callback
    ))
    
    # Discovery failure rate alert
    collector.add_alert_rule(AlertRule(
        name="high_discovery_failure_rate",
        metric_name="discovery_failures_total",
        condition=">",
        threshold=5.0,  # More than 5 failures
        duration_minutes=10,
        callback=alert_callback
    ))
    
    # Long discovery duration alert
    collector.add_alert_rule(AlertRule(
        name="long_discovery_duration",
        metric_name="discovery_duration_seconds",
        condition=">",
        threshold=1800.0,  # 30 minutes
        duration_minutes=1,
        callback=alert_callback
    ))
    
    # Health status alert
    collector.add_alert_rule(AlertRule(
        name="unhealthy_status",
        metric_name="health_status",
        condition="<",
        threshold=1.0,  # Not healthy
        duration_minutes=3,
        callback=alert_callback
    ))


if __name__ == '__main__':
    # Example usage
    logging.basicConfig(level=logging.INFO)
    
    collector = get_metrics_collector()
    setup_default_alerts(collector)
    
    # Simulate some metrics
    collector.increment_counter("discovery_devices_total", 10)
    collector.set_gauge("memory_usage_mb", 512.0)
    collector.observe_histogram("discovery_duration_seconds", 45.2)
    
    # Generate dashboard data
    dashboard = collector.generate_dashboard_data()
    print(json.dumps(dashboard, indent=2))
    
    # Export metrics
    collector.export_metrics_to_file("metrics_export.json", "json")
    
    time.sleep(2)
    collector.stop_background_tasks()