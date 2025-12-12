#!/bin/bash
set -e

echo "Setting up kind cluster for Quality Gate CI/CD..."

# Check if kind is installed
if ! command -v kind &> /dev/null; then
    echo "kind is not installed. Installing..."
    curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.20.0/kind-linux-amd64
    chmod +x ./kind
    sudo mv ./kind /usr/local/bin/kind
fi

# Check if kubectl is installed
if ! command -v kubectl &> /dev/null; then
    echo "kubectl is not installed. Please install it first."
    exit 1
fi

# Delete existing cluster if it exists
if kind get clusters | grep -q "quality-gate-cluster"; then
    echo "Deleting existing cluster..."
    kind delete cluster --name quality-gate-cluster
fi

# Create new cluster
echo "Creating kind cluster..."
kind create cluster --name quality-gate-cluster --wait 5m

# Set kubectl context
kubectl cluster-info --context kind-quality-gate-cluster

echo "Kind cluster setup complete!"

