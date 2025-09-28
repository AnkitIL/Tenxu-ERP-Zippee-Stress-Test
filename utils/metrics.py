"""
Custom metrics collection and reporting utilities.
"""
from typing import Dict, Any
from locust import events
import time

class MetricsCollector:
    """Collects and aggregates custom metrics"""
    
    def __init__(self):
        self.metrics: Dict[str, Dict[str, Any]] = {}
        self._register_listeners()
    
    def _register_listeners(self):
        """Register event listeners for metrics collection"""
        events.request.add_listener(self._on_request)
        events.request_failure.add_listener(self._on_failure)
    
    def _on_request(self, request_type, name, response_time, response_length, **kwargs):
        """Handle successful request"""
        self._update_metric(name, {
            'count': 1,
            'total_time': response_time,
            'success': True
        })
    
    def _on_failure(self, request_type, name, response_time, exception, **kwargs):
        """Handle failed request"""
        self._update_metric(name, {
            'count': 1,
            'total_time': response_time,
            'failures': 1
        })
    
    def _update_metric(self, name: str, data: Dict[str, Any]):
        """Update metrics for an endpoint"""
        if name not in self.metrics:
            self.metrics[name] = {
                'count': 0,
                'total_time': 0,
                'failures': 0,
                'last_update': time.time()
            }
        
        metric = self.metrics[name]
        metric['count'] += data.get('count', 0)
        metric['total_time'] += data.get('total_time', 0)
        metric['failures'] += data.get('failures', 0)
        metric['last_update'] = time.time()
    
    def get_metrics(self) -> Dict[str, Dict[str, Any]]:
        """Get current metrics"""
        return self.metrics
    
    def reset_metrics(self):
        """Reset all metrics"""
        self.metrics.clear()

# Global metrics collector instance
metrics_collector = MetricsCollector()

