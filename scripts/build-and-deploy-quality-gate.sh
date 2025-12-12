#!/bin/bash
set -e

echo "Building and deploying Quality Gate Service..."

# Build Docker image
echo "Building Quality Gate Docker image..."
cd "$(dirname "$0")/.."
# Copy ml_training into quality-gate for build context
cp -r ml_training quality-gate/ 2>/dev/null || true
docker build -t quality-gate-service:latest -f quality-gate/Dockerfile quality-gate/
# Clean up copied directory
rm -rf quality-gate/ml_training 2>/dev/null || true

# Load image into kind
echo "Loading image into kind cluster..."
kind load docker-image quality-gate-service:latest --name quality-gate-cluster

# Deploy Quality Gate Service
echo "Deploying Quality Gate Service..."
kubectl apply -f k8s/quality-gate/deployment.yaml

# Wait for service to be ready
echo "Waiting for Quality Gate Service to be ready..."
kubectl wait --for=condition=available deployment/quality-gate-service -n default --timeout=300s

echo "Quality Gate Service deployed!"
echo ""
echo "Access: kubectl port-forward svc/quality-gate-service 8000:8000"

