"""
Demo Microservice - Application Under Test

A simple HTTP service that:
- Exposes multiple endpoints
- Emits Prometheus metrics (latency, error rate, throughput)
- Intentionally produces variable runtime behavior for testing
"""

import time
import random
import logging
from flask import Flask, jsonify, request
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from prometheus_client.exposition import make_wsgi_app
from werkzeug.middleware.dispatcher import DispatcherMiddleware

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Prometheus metrics
REQUEST_COUNT = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

REQUEST_LATENCY = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency in seconds',
    ['method', 'endpoint']
)

ERROR_COUNT = Counter(
    'http_errors_total',
    'Total HTTP errors',
    ['endpoint', 'error_type']
)


def simulate_variable_behavior():
    """
    Intentionally introduces variable behavior:
    - Random latency spikes
    - Occasional errors
    - Variable processing time
    """
    # Base latency with occasional spikes
    base_latency = random.uniform(0.01, 0.1)  # 10-100ms base
    if random.random() < 0.1:  # 10% chance of spike
        spike = random.uniform(0.2, 1.0)  # 200-1000ms spike
        time.sleep(base_latency + spike)
    else:
        time.sleep(base_latency)
    
    # Occasional errors (5% chance)
    if random.random() < 0.20:
        raise Exception("Simulated error for testing")


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    REQUEST_COUNT.labels(method='GET', endpoint='/health', status='200').inc()
    with REQUEST_LATENCY.labels(method='GET', endpoint='/health').time():
        return jsonify({"status": "healthy"}), 200


@app.route('/api/data', methods=['GET'])
def get_data():
    """Main data endpoint with variable behavior"""
    start_time = time.time()
    try:
        simulate_variable_behavior()
        
        data = {
            "id": random.randint(1, 1000),
            "value": random.uniform(0, 100),
            "timestamp": time.time()
        }
        
        REQUEST_COUNT.labels(method='GET', endpoint='/api/data', status='200').inc()
        return jsonify(data), 200
    except Exception as e:
        ERROR_COUNT.labels(endpoint='/api/data', error_type=type(e).__name__).inc()
        REQUEST_COUNT.labels(method='GET', endpoint='/api/data', status='500').inc()
        logger.error(f"Error in /api/data: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        duration = time.time() - start_time
        REQUEST_LATENCY.labels(method='GET', endpoint='/api/data').observe(duration)


@app.route('/api/process', methods=['POST'])
def process_data():
    """Processing endpoint with variable behavior"""
    start_time = time.time()
    try:
        simulate_variable_behavior()
        
        payload = request.get_json() or {}
        result = {
            "processed": True,
            "input": payload,
            "output": {"result": random.randint(1, 100)}
        }
        
        REQUEST_COUNT.labels(method='POST', endpoint='/api/process', status='200').inc()
        return jsonify(result), 200
    except Exception as e:
        ERROR_COUNT.labels(endpoint='/api/process', error_type=type(e).__name__).inc()
        REQUEST_COUNT.labels(method='POST', endpoint='/api/process', status='500').inc()
        logger.error(f"Error in /api/process: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        duration = time.time() - start_time
        REQUEST_LATENCY.labels(method='POST', endpoint='/api/process').observe(duration)


@app.route('/metrics', methods=['GET'])
def metrics():
    """Prometheus metrics endpoint"""
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)

