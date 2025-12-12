# Next Steps - Testing the Quality Gate System

## Current Status ✅

- ✅ Kind cluster running
- ✅ Infrastructure deployed (Prometheus, Grafana, PostgreSQL)
- ✅ Quality Gate Service running with trained ML model
- ✅ Demo Microservice deployed (2 replicas running)

## Step 1: Generate Load and Collect Metrics

Generate traffic to the demo microservice so Prometheus can collect metrics:

```bash
# Port forward to demo microservice
kubectl port-forward svc/demo-microservice 8080:8080 &

# Generate load (run this in another terminal)
for i in {1..200}; do 
  curl -s http://localhost:8080/api/data > /dev/null
  curl -s http://localhost:8080/health > /dev/null
  sleep 0.1
done
```

Wait 2-3 minutes for metrics to accumulate in Prometheus.

## Step 2: Verify Metrics in Prometheus

Check that Prometheus is collecting metrics:

```bash
# Port forward to Prometheus
kubectl port-forward svc/prometheus 9090:9090 -n monitoring &

# Open browser to http://localhost:9090
# Try these queries:
# - sum(rate(http_requests_total[1m]))
# - sum(rate(http_errors_total[1m]))
# - histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[1m])) by (le))
```

## Step 3: Test Quality Gate Evaluation

Evaluate the deployment using the Quality Gate API:

```bash
# Port forward to Quality Gate Service
kubectl port-forward svc/quality-gate-service 8000:8000 &

# Evaluate the deployment
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "deployment_name": "demo-microservice",
    "namespace": "default",
    "image_tag": "latest",
    "wait_minutes": 2
  }'
```

Expected response:
```json
{
  "deployment_id": 1,
  "decision": "pass" or "fail",
  "confidence": 0.95,
  "prediction": "good" or "bad",
  "metrics": {
    "avg_error_rate": 0.02,
    "p95_latency_ms": 150.5,
    "throughput_rps": 5.2,
    ...
  }
}
```

## Step 4: View Deployment History

Check all evaluated deployments:

```bash
# List deployments
curl http://localhost:8000/deployments

# Get specific deployment details
curl http://localhost:8000/deployments/1
```

## Step 5: Test Rollback Scenario (Optional)

To test the rollback functionality:

1. **Simulate a bad deployment** by modifying the demo microservice to have high error rates
2. **Deploy the bad version**
3. **Generate load** to trigger high error rates
4. **Evaluate with Quality Gate** - should return `"decision": "fail"`
5. **CI/CD pipeline would automatically rollback** (or manually: `kubectl rollout undo deployment/demo-microservice`)

## Step 6: View Metrics in Grafana (Optional)

```bash
# Port forward to Grafana
kubectl port-forward svc/grafana 3000:3000 -n monitoring &

# Open browser to http://localhost:3000
# Login: admin / admin
# Add Prometheus data source: http://prometheus.monitoring.svc.cluster.local:9090
# Create dashboards for:
#   - Request rate
#   - Error rate
#   - Latency (p95, p99)
```

## Step 7: Test CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/cicd.yml`) will:

1. Build Docker image on push to `main` branch
2. Deploy to kind cluster
3. Generate load
4. Call Quality Gate API
5. Rollback on failure

To test locally, you can simulate this:

```bash
# Build new version
docker build -t demo-microservice:v2 demo-microservice/
kind load docker-image demo-microservice:v2 --name quality-gate-cluster

# Update deployment
kubectl set image deployment/demo-microservice demo-microservice=demo-microservice:v2

# Wait for rollout
kubectl rollout status deployment/demo-microservice

# Generate load and evaluate
# (follow steps 1-3 above)
```

## Quick Test Script

Here's a complete test script:

```bash
#!/bin/bash
# Test Quality Gate System

echo "1. Generating load..."
kubectl port-forward svc/demo-microservice 8080:8080 > /dev/null 2>&1 &
PF_PID=$!

for i in {1..100}; do
  curl -s http://localhost:8080/api/data > /dev/null
  sleep 0.1
done

echo "2. Waiting for metrics to accumulate..."
sleep 30

echo "3. Evaluating deployment..."
kubectl port-forward svc/quality-gate-service 8000:8000 > /dev/null 2>&1 &
PF2_PID=$!
sleep 2

curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "deployment_name": "demo-microservice",
    "namespace": "default",
    "wait_minutes": 1
  }' | jq .

echo "4. Checking deployment history..."
curl http://localhost:8000/deployments | jq .

# Cleanup
kill $PF_PID $PF2_PID 2>/dev/null
```

## Troubleshooting

- **No metrics in Prometheus**: Check Prometheus targets at http://localhost:9090/targets
- **Quality Gate returns errors**: Check logs with `kubectl logs deployment/quality-gate-service`
- **Model not found**: The service falls back to rule-based decisions if no model is loaded
- **Database connection issues**: Verify PostgreSQL is running: `kubectl get pods -l app=postgres`

## Success Criteria

✅ Demo microservice is serving requests  
✅ Prometheus is collecting metrics  
✅ Quality Gate can evaluate deployments  
✅ ML model makes predictions (or rule-based fallback works)  
✅ Deployment decisions are persisted to PostgreSQL  

Your system is now fully operational! 🎉

