#!/bin/bash
set -e

echo "Deploying infrastructure components..."

# Create monitoring namespace
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -

# Deploy infrastructure
echo "Deploying Prometheus..."
kubectl apply -f k8s/infrastructure/namespace.yaml
kubectl apply -f k8s/infrastructure/prometheus-config.yaml
kubectl apply -f k8s/infrastructure/prometheus-deployment.yaml

echo "Deploying Grafana..."
kubectl apply -f k8s/infrastructure/grafana-deployment.yaml

echo "Deploying PostgreSQL..."
kubectl apply -f k8s/infrastructure/postgres-deployment.yaml

# Wait for services to be ready
echo "Waiting for infrastructure to be ready..."
kubectl wait --for=condition=available deployment/prometheus -n monitoring --timeout=300s || true
kubectl wait --for=condition=available deployment/grafana -n monitoring --timeout=300s || true
kubectl wait --for=condition=available deployment/postgres -n default --timeout=300s || true

echo "Infrastructure deployment complete!"
echo ""
echo "Access points:"
echo "  Prometheus: kubectl port-forward svc/prometheus 9090:9090 -n monitoring"
echo "  Grafana: kubectl port-forward svc/grafana 3000:3000 -n monitoring (admin/admin)"

