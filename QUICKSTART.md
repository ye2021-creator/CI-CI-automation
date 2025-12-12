# Quick Start Guide

## Prerequisites

Install the following tools:

```bash
# Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl

# kind
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.20.0/kind-linux-amd64
chmod +x ./kind
sudo mv ./kind /usr/local/bin/kind
```

## Complete Setup (Automated)

Run the setup script:

```bash
./scripts/setup.sh
```

This will:
1. Create a kind Kubernetes cluster
2. Deploy Prometheus, Grafana, and PostgreSQL
3. Build and deploy the Quality Gate Service
4. Train an initial ML model

## Manual Setup Steps

### 1. Create Kubernetes Cluster

```bash
./scripts/setup-kind-cluster.sh
```

### 2. Deploy Infrastructure

```bash
./scripts/deploy-infrastructure.sh
```

### 3. Build and Deploy Quality Gate

```bash
./scripts/build-and-deploy-quality-gate.sh
```

### 4. Train Initial Model

```bash
./scripts/train-initial-model.sh
```

### 5. Build and Deploy Demo Microservice

```bash
# Build image
docker build -t demo-microservice:latest -f demo-microservice/Dockerfile demo-microservice/

# Load into kind
kind load docker-image demo-microservice:latest --name quality-gate-cluster

# Deploy
kubectl apply -f k8s/demo-microservice/deployment.yaml
```

## Verify Deployment

### Check Services

```bash
# List all pods
kubectl get pods -A

# Check Quality Gate Service
kubectl get svc quality-gate-service

# Check Demo Microservice
kubectl get svc demo-microservice
```

### Access Services

```bash
# Prometheus (in another terminal)
kubectl port-forward svc/prometheus 9090:9090 -n monitoring
# Open http://localhost:9090

# Grafana (in another terminal)
kubectl port-forward svc/grafana 3000:3000 -n monitoring
# Open http://localhost:3000 (admin/admin)

# Quality Gate API (in another terminal)
kubectl port-forward svc/quality-gate-service 8000:8000
# Test: curl http://localhost:8000/health
```

### Test Quality Gate

```bash
# Generate some load
kubectl port-forward svc/demo-microservice 8080:8080 &
for i in {1..100}; do curl http://localhost:8080/api/data; sleep 0.1; done

# Evaluate deployment
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "deployment_name": "demo-microservice",
    "namespace": "default",
    "wait_minutes": 2
  }'
```

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/cicd.yml`) will:

1. Build Docker image on push to `main` branch
2. Deploy to kind cluster
3. Generate load for metrics
4. Call Quality Gate API
5. Rollback on failure

To test locally, you can simulate the workflow:

```bash
# Build and deploy
docker build -t demo-microservice:test -f demo-microservice/Dockerfile demo-microservice/
kind load docker-image demo-microservice:test --name quality-gate-cluster

# Update deployment
sed "s|IMAGE_PLACEHOLDER|demo-microservice:test|g" k8s/demo-microservice/deployment.yaml | kubectl apply -f -

# Wait and evaluate
sleep 60
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{"deployment_name": "demo-microservice", "wait_minutes": 2}'
```

## Troubleshooting

### Quality Gate Service Not Starting

```bash
# Check logs
kubectl logs deployment/quality-gate-service

# Check database connection
kubectl exec -it deployment/postgres -- psql -U qualitygate -d qualitygate -c "SELECT 1;"
```

### Prometheus Not Scraping

```bash
# Check Prometheus targets
kubectl port-forward svc/prometheus 9090:9090 -n monitoring
# Open http://localhost:9090/targets

# Check service discovery
kubectl get pods -l app=demo-microservice
```

### Model Not Found

```bash
# Check if model exists in pod
kubectl exec deployment/quality-gate-service -- ls -la /app/models

# Retrain model
./scripts/train-initial-model.sh
```

## Next Steps

1. Review `ARCHITECTURE.md` for system design
2. Read `README.md` for detailed documentation
3. Check `CONTRIBUTING.md` for development guidelines
4. Customize the labeling rule in `ml_training/train_model.py`
5. Adjust Quality Gate thresholds in `quality-gate/ml_inference.py`

