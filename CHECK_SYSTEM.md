# How to Check the System

## Quick Health Check Commands

### 1. Check All Pods Status
```bash
kubectl get pods -A
```
**Expected**: All pods should be in `Running` state with `1/1` or `2/2` ready.

### 2. Check Services
```bash
kubectl get svc -A | grep -E "demo-microservice|quality-gate|postgres|prometheus|grafana"
```
**Expected**: All services should be listed with ClusterIPs.

### 3. Check Quality Gate Service
```bash
# Check if pod is running
kubectl get pods -l app=quality-gate-service

# Check logs
kubectl logs deployment/quality-gate-service --tail=20

# Test health endpoint (from inside cluster)
kubectl exec deployment/quality-gate-service -- curl -s http://localhost:8000/health
```
**Expected**: Should return `{"status": "healthy"}`

### 4. Check Demo Microservice
```bash
# Check if pods are running
kubectl get pods -l app=demo-microservice

# Check logs
kubectl logs deployment/demo-microservice --tail=20

# Test health endpoint
kubectl exec deployment/demo-microservice -- curl -s http://localhost:8080/health
```
**Expected**: Should return JSON with `{"status": "healthy"}`

### 5. Check Prometheus
```bash
# Check Prometheus pod
kubectl get pods -n monitoring -l app=prometheus

# Check if Prometheus is scraping targets
kubectl port-forward svc/prometheus 9090:9090 -n monitoring &
# Then open http://localhost:9090/targets in browser
```
**Expected**: Should see demo-microservice as a target (may take a few minutes to appear).

### 6. Check PostgreSQL
```bash
# Check PostgreSQL pod
kubectl get pods -l app=postgres

# Test database connection
kubectl exec deployment/postgres -- psql -U qualitygate -d qualitygate -c "SELECT COUNT(*) FROM information_schema.tables;"
```
**Expected**: Should return a count of tables (should be 4: deployments, metric_snapshots, evaluation_results, model_metadata).

### 7. Check ML Model
```bash
# Check if model files exist in Quality Gate pod
kubectl exec deployment/quality-gate-service -- ls -la /app/models/
```
**Expected**: Should see `.pkl` model files.

## End-to-End Test

### Step 1: Generate Load
```bash
# Port forward demo microservice
kubectl port-forward svc/demo-microservice 8080:8080 &

# Generate load (in another terminal)
for i in {1..100}; do 
  curl -s http://localhost:8080/api/data > /dev/null
  sleep 0.1
done
```

### Step 2: Wait for Metrics
```bash
# Wait 1-2 minutes for Prometheus to collect metrics
sleep 60
```

### Step 3: Test Quality Gate API
```bash
# Port forward Quality Gate Service
kubectl port-forward svc/quality-gate-service 8000:8000 &

# Evaluate deployment
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "deployment_name": "demo-microservice",
    "namespace": "default",
    "wait_minutes": 1
  }' | jq .
```

**Expected Response**:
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
    "total_requests": 100,
    "total_errors": 2
  },
  "evaluated_at": "2024-12-12T15:57:16"
}
```

### Step 4: Check Deployment History
```bash
curl http://localhost:8000/deployments | jq .
```

## Troubleshooting

### If pods are not running:
```bash
# Check pod events
kubectl describe pod <pod-name>

# Check pod logs
kubectl logs <pod-name>
```

### If services are not accessible:
```bash
# Check service endpoints
kubectl get endpoints

# Check service details
kubectl describe svc <service-name>
```

### If Prometheus has no targets:
```bash
# Check Prometheus config
kubectl get configmap prometheus-config -n monitoring -o yaml

# Check if demo-microservice pods have correct labels
kubectl get pods -l app=demo-microservice --show-labels
```

### If Quality Gate returns errors:
```bash
# Check Quality Gate logs
kubectl logs deployment/quality-gate-service --tail=50

# Check database connection
kubectl exec deployment/postgres -- psql -U qualitygate -d qualitygate -c "\dt"
```

## Quick Status Summary

Run this to get a quick overview:
```bash
echo "=== Pods ===" && kubectl get pods -A
echo "" && echo "=== Services ===" && kubectl get svc -A | grep -E "demo-microservice|quality-gate|postgres|prometheus|grafana"
echo "" && echo "=== Quality Gate Health ===" && kubectl exec deployment/quality-gate-service -- curl -s http://localhost:8000/health 2>/dev/null || echo "Not accessible"
echo "" && echo "=== Demo Microservice Health ===" && kubectl exec deployment/demo-microservice -- curl -s http://localhost:8080/health 2>/dev/null || echo "Not accessible"
```

## Automated Check Script

Use the provided script:
```bash
./scripts/check-system.sh
```

This will check all components and provide a comprehensive health report.

