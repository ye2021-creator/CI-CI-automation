.PHONY: help build-demo build-quality-gate deploy-infrastructure deploy-quality-gate train-model setup clean

help:
	@echo "Quality Gate CI/CD - Makefile"
	@echo ""
	@echo "Available targets:"
	@echo "  setup              - Complete setup (cluster + infrastructure + quality gate)"
	@echo "  build-demo         - Build demo microservice Docker image"
	@echo "  build-quality-gate - Build Quality Gate Service Docker image"
	@echo "  deploy-infrastructure - Deploy Prometheus, Grafana, PostgreSQL"
	@echo "  deploy-quality-gate - Deploy Quality Gate Service"
	@echo "  train-model        - Train initial ML model"
	@echo "  clean              - Clean up kind cluster"

setup:
	@./scripts/setup.sh

build-demo:
	@docker build -t demo-microservice:latest -f demo-microservice/Dockerfile demo-microservice/
	@kind load docker-image demo-microservice:latest --name quality-gate-cluster || echo "Kind cluster not found. Create it first with: ./scripts/setup-kind-cluster.sh"

build-quality-gate:
	@docker build -t quality-gate-service:latest -f quality-gate/Dockerfile quality-gate/
	@kind load docker-image quality-gate-service:latest --name quality-gate-cluster || echo "Kind cluster not found. Create it first with: ./scripts/setup-kind-cluster.sh"

deploy-infrastructure:
	@./scripts/deploy-infrastructure.sh

deploy-quality-gate:
	@./scripts/build-and-deploy-quality-gate.sh

train-model:
	@./scripts/train-initial-model.sh

clean:
	@kind delete cluster --name quality-gate-cluster || echo "Cluster not found"

