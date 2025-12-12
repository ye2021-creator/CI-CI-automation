#!/bin/bash
set -e

echo "Training initial ML model..."

# Check if Quality Gate Service is running
if ! kubectl get deployment quality-gate-service &> /dev/null; then
    echo "Quality Gate Service is not deployed. Please deploy it first."
    exit 1
fi

# Port forward to Quality Gate Service
echo "Setting up port forward to Quality Gate Service..."
kubectl port-forward svc/quality-gate-service 8000:8000 &
PORT_FORWARD_PID=$!
sleep 5

# Check if we can access the service
if ! curl -s http://localhost:8000/health > /dev/null; then
    echo "Cannot connect to Quality Gate Service"
    kill $PORT_FORWARD_PID 2>/dev/null || true
    exit 1
fi

# Run training in a pod or locally
echo "Running ML training..."
cd "$(dirname "$0")/.."

# Option 1: Run locally (requires database access)
# python ml_training/train_model.py

# Option 2: Run in a Kubernetes job
cat <<EOF | kubectl apply -f -
apiVersion: batch/v1
kind: Job
metadata:
  name: ml-training
  namespace: default
spec:
  template:
    spec:
      containers:
      - name: training
        image: quality-gate-service:latest
        imagePullPolicy: Never
        command: ["python", "-m", "ml_training.train_model"]
        env:
        - name: DATABASE_URL
          value: "postgresql://qualitygate:qualitygate@postgres:5432/qualitygate"
        - name: MODEL_DIR
          value: "/tmp/models"
        - name: MODEL_TYPE
          value: "random_forest"
        volumeMounts:
        - name: models
          mountPath: /tmp/models
      volumes:
      - name: models
        emptyDir: {}
      restartPolicy: Never
EOF

# Wait for job to complete
echo "Waiting for training job to complete..."
kubectl wait --for=condition=complete job/ml-training --timeout=600s

# Get logs
echo "Training logs:"
kubectl logs job/ml-training

# Copy model to Quality Gate Service pod before cleanup
echo "Copying model to Quality Gate Service..."
TRAINING_POD=$(kubectl get pods -l job-name=ml-training -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
if [ ! -z "$TRAINING_POD" ] && kubectl wait --for=condition=Ready pod/$TRAINING_POD --timeout=30s 2>/dev/null; then
    QUALITY_GATE_POD=$(kubectl get pods -l app=quality-gate-service -o jsonpath='{.items[0].metadata.name}')
    if [ ! -z "$QUALITY_GATE_POD" ]; then
        # Copy model files from training pod to quality gate pod
        echo "Copying models from training pod to Quality Gate Service..."
        kubectl exec $TRAINING_POD -- sh -c 'cd /tmp && tar czf - models/*' 2>/dev/null | \
        kubectl exec -i $QUALITY_GATE_POD -- sh -c 'cd /app && tar xzf -' 2>/dev/null && \
        echo "Model copied successfully!" || \
        echo "Warning: Could not copy model. Quality Gate will use rule-based fallback."
    fi
fi

# Clean up
kubectl delete job ml-training

# Kill port forward
kill $PORT_FORWARD_PID 2>/dev/null || true

echo "ML model training complete!"

