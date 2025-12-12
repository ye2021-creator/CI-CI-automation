# Contributing

## Development Setup

1. **Prerequisites**:
   - Docker and Docker Compose
   - kind (Kubernetes in Docker)
   - kubectl
   - Python 3.9+

2. **Initial Setup**:
   ```bash
   ./scripts/setup.sh
   ```

3. **Build Components**:
   ```bash
   make build-demo
   make build-quality-gate
   ```

4. **Deploy**:
   ```bash
   make deploy-infrastructure
   make deploy-quality-gate
   ```

5. **Train Model**:
   ```bash
   make train-model
   ```

## Testing

### Local Testing

1. **Start PostgreSQL locally**:
   ```bash
   docker-compose up -d postgres
   ```

2. **Run Quality Gate Service locally**:
   ```bash
   cd quality-gate
   pip install -r requirements.txt
   export DATABASE_URL="postgresql://qualitygate:qualitygate@localhost:5432/qualitygate"
   export PROMETHEUS_URL="http://localhost:9090"
   uvicorn main:app --reload
   ```

3. **Run Demo Microservice locally**:
   ```bash
   cd demo-microservice
   pip install -r requirements.txt
   python app.py
   ```

### Integration Testing

1. Deploy to kind cluster
2. Generate load:
   ```bash
   kubectl port-forward svc/demo-microservice 8080:8080
   # In another terminal:
   for i in {1..100}; do curl http://localhost:8080/api/data; done
   ```
3. Evaluate deployment:
   ```bash
   kubectl port-forward svc/quality-gate-service 8000:8000
   curl -X POST http://localhost:8000/evaluate \
     -H "Content-Type: application/json" \
     -d '{"deployment_name": "demo-microservice", "wait_minutes": 2}'
   ```

## Code Structure

- `demo-microservice/`: Flask application with Prometheus metrics
- `quality-gate/`: FastAPI service with ML inference
- `ml_training/`: ML model training pipeline
- `k8s/`: Kubernetes manifests
- `scripts/`: Setup and deployment scripts
- `.github/workflows/`: CI/CD pipeline definitions

## Adding Features

1. Follow the fixed technical decisions (see README.md)
2. Maintain separation of concerns:
   - Quality Gate: Decision authority
   - CI/CD: Execution authority
3. All decisions must be traceable (persisted to PostgreSQL)
4. Keep the system lightweight and single-developer implementable

