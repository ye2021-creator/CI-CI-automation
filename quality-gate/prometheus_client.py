"""
Prometheus client for fetching metrics
"""

import requests
import time
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class PrometheusClient:
    """Client for querying Prometheus metrics"""
    
    def __init__(self, prometheus_url: str = "http://prometheus:9090"):
        self.prometheus_url = prometheus_url
        self.api_url = f"{prometheus_url}/api/v1"
    
    def _query(self, query: str) -> Optional[Dict]:
        """Execute a Prometheus query"""
        try:
            response = requests.get(
                f"{self.api_url}/query",
                params={"query": query},
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            if data["status"] == "success" and data["data"]["result"]:
                return data["data"]["result"][0]["value"][1]  # Return the value
            return None
        except Exception as e:
            logger.error(f"Prometheus query failed: {e}")
            return None
    
    def _query_range(self, query: str, start: datetime, end: datetime, step: str = "30s") -> List[Dict]:
        """Execute a Prometheus range query"""
        try:
            response = requests.get(
                f"{self.api_url}/query_range",
                params={
                    "query": query,
                    "start": start.timestamp(),
                    "end": end.timestamp(),
                    "step": step
                },
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            
            if data["status"] == "success":
                return data["data"]["result"]
            return []
        except Exception as e:
            logger.error(f"Prometheus range query failed: {e}")
            return []
    
    def get_error_rate(self, service_name: str, start_time: datetime, end_time: datetime) -> float:
        """
        Calculate average error rate over time window
        Error rate = (total errors) / (total requests)
        """
        # Use range query to get values over time window
        step = "30s"
        errors_result = self._query_range(
            f'sum(rate(http_errors_total{{endpoint=~".+"}}[1m]))',
            start_time,
            end_time,
            step
        )
        requests_result = self._query_range(
            f'sum(rate(http_requests_total{{endpoint=~".+"}}[1m]))',
            start_time,
            end_time,
            step
        )
        
        if not errors_result or not requests_result:
            return 0.0
        
        # Aggregate over the time window
        total_errors = 0.0
        total_requests = 0.0
        
        # Sum up all values in the time series
        for series in errors_result:
            for value_pair in series.get("values", []):
                total_errors += float(value_pair[1])
        
        for series in requests_result:
            for value_pair in series.get("values", []):
                total_requests += float(value_pair[1])
        
        if total_requests == 0:
            return 0.0
        
        return total_errors / total_requests
    
    def get_p95_latency(self, service_name: str, start_time: datetime, end_time: datetime) -> float:
        """
        Get p95 latency in milliseconds over time window
        """
        # Query p95 latency
        query = f'histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{{endpoint=~".+"}}[1m])) by (le))'
        
        result = self._query_range(query, start_time, end_time, "30s")
        
        if not result:
            return 0.0
        
        # Get all latency values and calculate p95 of p95s (or average)
        latencies = []
        for series in result:
            for value_pair in series.get("values", []):
                latencies.append(float(value_pair[1]))
        
        if not latencies:
            return 0.0
        
        # Return average p95 latency (convert to ms)
        avg_latency = sum(latencies) / len(latencies)
        return avg_latency * 1000  # Convert to milliseconds
    
    def get_throughput(self, service_name: str, start_time: datetime, end_time: datetime) -> float:
        """
        Get average requests per second over time window
        """
        query = f'sum(rate(http_requests_total{{endpoint=~".+"}}[1m]))'
        
        result = self._query_range(query, start_time, end_time, "30s")
        
        if not result:
            return 0.0
        
        # Calculate average RPS
        rps_values = []
        for series in result:
            for value_pair in series.get("values", []):
                rps_values.append(float(value_pair[1]))
        
        if not rps_values:
            return 0.0
        
        return sum(rps_values) / len(rps_values)
    
    def get_metrics_snapshot(
        self,
        service_name: str,
        start_time: datetime,
        end_time: datetime
    ) -> Dict:
        """
        Get a complete metrics snapshot for a time window
        Returns aggregated metrics as a dictionary
        """
        error_rate = self.get_error_rate(service_name, start_time, end_time)
        p95_latency = self.get_p95_latency(service_name, start_time, end_time)
        throughput = self.get_throughput(service_name, start_time, end_time)
        
        # Get total counts
        total_requests_query = f'sum(increase(http_requests_total{{endpoint=~".+"}}[{int((end_time - start_time).total_seconds())}s]))'
        total_errors_query = f'sum(increase(http_errors_total{{endpoint=~".+"}}[{int((end_time - start_time).total_seconds())}s]))'
        
        total_requests = self._query(total_requests_query) or 0
        total_errors = self._query(total_errors_query) or 0
        
        return {
            "avg_error_rate": error_rate,
            "p95_latency_ms": p95_latency,
            "throughput_rps": throughput,
            "total_requests": int(float(total_requests)) if total_requests else 0,
            "total_errors": int(float(total_errors)) if total_errors else 0,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat()
        }

