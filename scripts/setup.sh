#!/bin/bash
set -e

echo "=========================================="
echo "Quality Gate CI/CD Setup Script"
echo "=========================================="
echo ""

# Check prerequisites
echo "Checking prerequisites..."
command -v docker >/dev/null 2>&1 || { echo "Docker is required but not installed. Aborting." >&2; exit 1; }
command -v kubectl >/dev/null 2>&1 || { echo "kubectl is required but not installed. Aborting." >&2; exit 1; }
command -v kind >/dev/null 2>&1 || { echo "kind is required but not installed. Run: ./scripts/setup-kind-cluster.sh" >&2; exit 1; }

# Setup kind cluster
echo ""
echo "Step 1: Setting up kind cluster..."
./scripts/setup-kind-cluster.sh

# Deploy infrastructure
echo ""
echo "Step 2: Deploying infrastructure..."
./scripts/deploy-infrastructure.sh

# Build and deploy Quality Gate
echo ""
echo "Step 3: Building and deploying Quality Gate Service..."
./scripts/build-and-deploy-quality-gate.sh

# Train initial model
echo ""
echo "Step 4: Training initial ML model..."
./scripts/train-initial-model.sh

echo ""
echo "=========================================="
echo "Setup complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "  1. Build and deploy demo microservice:"
echo "     docker build -t demo-microservice:latest demo-microservice/"
echo "     kind load docker-image demo-microservice:latest --name quality-gate-cluster"
echo "     kubectl apply -f k8s/demo-microservice/deployment.yaml"
echo ""
echo "  2. Access services:"
echo "     Prometheus: kubectl port-forward svc/prometheus 9090:9090 -n monitoring"
echo "     Grafana: kubectl port-forward svc/grafana 3000:3000 -n monitoring"
echo "     Quality Gate: kubectl port-forward svc/quality-gate-service 8000:8000"
echo ""
echo "  3. Trigger CI/CD pipeline by pushing to main branch"

