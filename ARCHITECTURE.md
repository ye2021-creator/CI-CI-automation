# System Architecture

## Overview

This system implements an ML-driven Quality Gate for Kubernetes CI/CD pipelines. The architecture follows a clear separation of concerns with four core components.

## Component Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    GitHub Actions CI/CD                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │  Build   │→ │  Deploy  │→ │  Wait    │→ │ Evaluate │   │
│  │  Image   │  │  to K8s  │  │  Metrics │  │  Quality │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘   │
│                                    │                         │
│                                    ↓                         │
│                            ┌──────────────┐                 │
│                            │ Quality Gate │                 │
│                            │    Service   │                 │
│                            └──────────────┘                 │
│                                    │                         │
│                                    ↓                         │
│                            ┌──────────────┐                 │
│                            │   Rollback   │                 │
│                            │  (if failed) │                 │
│                            └──────────────┘                 │
└─────────────────────────────────────────────────────────────┘
                              │
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                    Kubernetes Cluster (kind)                │
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐                │
│  │ Demo Microservice│  │ Quality Gate     │                │
│  │  - HTTP endpoints│  │  - FastAPI       │                │
│  │  - Prometheus    │  │  - ML Inference  │                │
│  │    metrics       │  │  - PostgreSQL    │                │
│  └────────┬─────────┘  └────────┬─────────┘                │
│           │                      │                           │
│           ↓                      ↓                           │
│  ┌──────────────────┐  ┌──────────────────┐                │
│  │   Prometheus     │  │   PostgreSQL     │                │
│  │  (Metrics Store) │  │  (Decision Log)  │                │
│  └──────────────────┘  └──────────────────┘                │
│                                                              │
│  ┌──────────────────┐                                       │
│  │     Grafana      │                                       │
│  │  (Visualization) │                                       │
│  └──────────────────┘                                       │
└─────────────────────────────────────────────────────────────┘
```

## Data Flow

### Deployment Evaluation Flow

1. **CI/CD Pipeline** builds Docker image and deploys to Kubernetes
2. **Demo Microservice** starts serving requests and emitting metrics
3. **Prometheus** scrapes metrics from the microservice
4. **CI/CD Pipeline** waits for metrics collection window (10 minutes)
5. **Quality Gate Service** is called via HTTP API:
   - Fetches metrics from Prometheus
   - Aggregates into feature vector
   - Runs ML inference
   - Returns pass/fail decision
6. **CI/CD Pipeline** receives decision:
   - If `pass`: Deployment succeeds
   - If `fail`: Executes `kubectl rollout undo`

### ML Training Flow

1. **ML Training Pipeline** queries PostgreSQL for historical deployments
2. For each deployment, loads metric snapshots
3. Applies deterministic labeling rule:
   - Bad if: `error_rate > 0.05 OR p95_latency > 500ms`
   - Good otherwise
4. Trains Random Forest or LightGBM model
5. Saves model with versioning
6. Updates model metadata in PostgreSQL

## Component Details

### Demo Microservice

- **Technology**: Flask + Python
- **Purpose**: Application under test
- **Metrics Exposed**:
  - `http_requests_total`: Request counter
  - `http_request_duration_seconds`: Latency histogram
  - `http_errors_total`: Error counter
- **Behavior**: Intentionally variable (random latency spikes, occasional errors)

### Quality Gate Service

- **Technology**: FastAPI + Python
- **Responsibilities**:
  - Pull metrics from Prometheus
  - Aggregate metrics into features
  - Run ML inference
  - Persist decisions to PostgreSQL
- **API Endpoints**:
  - `POST /evaluate`: Evaluate a deployment
  - `GET /deployments/{id}`: Get deployment details
  - `GET /deployments`: List deployments
  - `GET /health`: Health check

### ML Training Pipeline

- **Technology**: Python + scikit-learn/LightGBM
- **Input**: Historical metric snapshots from PostgreSQL
- **Output**: Trained model file (`.pkl`)
- **Features**:
  - `avg_error_rate`
  - `p95_latency_ms`
  - `throughput_rps`
  - `total_requests`
  - `total_errors`
- **Label**: Binary classification (good/bad)

### CI/CD Pipeline

- **Platform**: GitHub Actions
- **Steps**:
  1. Build Docker image
  2. Deploy to kind cluster
  3. Generate load for metrics
  4. Call Quality Gate API
  5. Rollback on failure

## Decision Authority

- **Quality Gate Service**: Has **decision authority** (pass/fail)
- **CI/CD Pipeline**: Has **execution authority** (deploy/rollback)

This separation ensures:
- Decisions are traceable and reproducible
- Execution is automated and deterministic
- ML model can be updated without changing CI/CD logic

## Persistence

All decisions and metrics are persisted to PostgreSQL:

- **deployments**: Deployment records
- **metric_snapshots**: Aggregated metrics per deployment
- **evaluation_results**: ML predictions and confidence scores
- **model_metadata**: ML model versions and training info

## Constraints Respected

✅ No additional platforms (Kafka, Argo Rollouts, service mesh)  
✅ GitHub Actions for CI/CD  
✅ kind for local Kubernetes  
✅ Prometheus for metrics  
✅ PostgreSQL for persistence  
✅ Lightweight and original design  
✅ Single developer implementable

