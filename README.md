# ML-Driven Quality Gate for Kubernetes CI/CD

An intelligent CI/CD pipeline for Kubernetes-based microservices that uses machine learning to evaluate runtime behavior and automatically rollback unsafe deployments.

## Architecture Overview

The system consists of four core components:

1. **Demo Microservice** - Application under test that emits Prometheus metrics
2. **Quality Gate Service** - FastAPI service that evaluates deployments using ML
3. **CI/CD Pipeline** - GitHub Actions workflow that orchestrates deployment and rollback
4. **ML Training Pipeline** - Trains models on historical metric data

## Fixed Technical Decisions

- **CI/CD Platform**: GitHub Actions
- **Kubernetes**: kind (local, Docker-based)
- **Metrics Backend**: Prometheus
- **Visualization**: Grafana
- **Quality Gate**: Python + FastAPI
- **Database**: PostgreSQL
- **ML Model**: Random Forest or LightGBM (binary classification)

## Data Labeling Rule

A deployment is labeled **bad** if, within a 10-minute window after deployment:
- Average HTTP error rate > 0.05 (5%)
- OR p95 latency > 500 ms

Otherwise, the deployment is labeled **good**.

## Quick Start

### Prerequisites

- Docker and Docker Compose
- kind (Kubernetes in Docker)
- kubectl
- Python 3.9+

### Setup

1. **Start local infrastructure:**
   ```bash
   ./scripts/setup-kind-cluster.sh
   kubectl apply -f k8s/infrastructure/
   ```

2. **Deploy Quality Gate Service:**
   ```bash
   kubectl apply -f k8s/quality-gate/
   ```

3. **Run ML training (initial model):**
   ```bash
   python ml_training/train_model.py
   ```

4. **Trigger CI/CD pipeline:**
   - Push to main branch or create a pull request
   - GitHub Actions will build, deploy, and evaluate

## Project Structure

```
.
├── demo-microservice/      # Application under test
├── quality-gate/           # Quality Gate Service (FastAPI)
├── ml_training/            # ML training pipeline
├── k8s/                    # Kubernetes manifests
│   ├── infrastructure/     # Prometheus, Grafana, PostgreSQL
│   ├── demo-microservice/  # Demo app deployment
│   └── quality-gate/       # Quality Gate deployment
├── .github/workflows/      # GitHub Actions CI/CD
└── scripts/                # Setup and utility scripts
```

## Decision Flow

1. CI/CD pipeline builds and deploys microservice
2. Quality Gate Service pulls metrics from Prometheus
3. ML model evaluates deployment (pass/fail)
4. On failure, CI/CD automatically rolls back deployment
5. All decisions are persisted to PostgreSQL

## Success Criteria

✅ Deployment decisions are automated and ML-driven  
✅ ML is trained on real runtime metrics  
✅ Rollback is automatic and deterministic  
✅ Architecture is understandable without reading code  
✅ Design is academically defensible  
✅ System can be implemented by a single developer

