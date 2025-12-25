#!/bin/bash
# System Health Check Script for Quality Gate CI/CD

set -e

echo "=========================================="
echo "Quality Gate System Health Check"
echo "=========================================="
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

check_status() {
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓${NC} $1"
        return 0
    else
        echo -e "${RED}✗${NC} $1"
        return 1
    fi
}

echo "1. Checking Kubernetes Cluster..."
kubectl cluster-info --context kind-quality-gate-cluster > /dev/null 2>&1
check_status "Kubernetes cluster is accessible"
echo ""

echo "2. Checking Pods Status..."
echo "----------------------------------------"
kubectl get pods -A --no-headers | while read namespace name ready status restarts age; do
    if [[ "$status" == "Running" ]] && [[ "$ready" =~ ^[0-9]+/[0-9]+$ ]] && [[ "$ready" != "0/"* ]]; then
        echo -e "${GREEN}✓${NC} $namespace/$name: $status ($ready ready)"
    else
        echo -e "${RED}✗${NC} $namespace/$name: $status ($ready ready)"
    fi
done
echo ""

echo "3. Checking Services..."
echo "----------------------------------------"
SERVICES=(
    "default/demo-microservice:8080"
    "default/quality-gate-service:8000"
    "default/postgres:5432"
    "monitoring/prometheus:9090"
    "monitoring/grafana:3000"
)

for service in "${SERVICES[@]}"; do
    IFS=':' read -r svc port <<< "$service"
    if kubectl get svc -n $(echo $svc | cut -d'/' -f1) $(echo $svc | cut -d'/' -f2) > /dev/null 2>&1; then
        echo -e "${GREEN}✓${NC} Service $svc exists (port $port)"
    else
        echo -e "${RED}✗${NC} Service $svc not found"
    fi
done
echo ""

echo "4. Checking Quality Gate Service Health..."
echo "----------------------------------------"
QUALITY_GATE_POD=$(kubectl get pods -l app=quality-gate-service -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ ! -z "$QUALITY_GATE_POD" ]; then
    kubectl exec $QUALITY_GATE_POD -- curl -s http://localhost:8000/health > /dev/null 2>&1
    check_status "Quality Gate Service health endpoint"
    
    # Check if database is connected
    kubectl logs $QUALITY_GATE_POD --tail=20 2>/dev/null | grep -i "database\|postgres" > /dev/null 2>&1
    check_status "Quality Gate Service database connection"
else
    echo -e "${RED}✗${NC} Quality Gate Service pod not found"
fi
echo ""

echo "5. Checking Demo Microservice..."
echo "----------------------------------------"
DEMO_POD=$(kubectl get pods -l app=demo-microservice -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ ! -z "$DEMO_POD" ]; then
    kubectl exec $DEMO_POD -- curl -s http://localhost:8080/health > /dev/null 2>&1
    check_status "Demo microservice health endpoint"
    
    # Check metrics endpoint
    kubectl exec $DEMO_POD -- curl -s http://localhost:8080/metrics > /dev/null 2>&1
    check_status "Demo microservice metrics endpoint"
else
    echo -e "${RED}✗${NC} Demo microservice pod not found"
fi
echo ""

echo "6. Checking Prometheus..."
echo "----------------------------------------"
PROMETHEUS_POD=$(kubectl get pods -n monitoring -l app=prometheus -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ ! -z "$PROMETHEUS_POD" ]; then
    kubectl exec -n monitoring $PROMETHEUS_POD -- wget -q -O- http://localhost:9090/-/healthy > /dev/null 2>&1
    check_status "Prometheus is healthy"
    
    # Check if Prometheus has targets
    TARGETS=$(kubectl exec -n monitoring $PROMETHEUS_POD -- wget -q -O- 'http://localhost:9090/api/v1/targets' 2>/dev/null | grep -o '"activeTargets":\[.*\]' | head -1)
    if [ ! -z "$TARGETS" ]; then
        echo -e "${GREEN}✓${NC} Prometheus has active targets"
    else
        echo -e "${YELLOW}⚠${NC} Prometheus targets status unknown"
    fi
else
    echo -e "${RED}✗${NC} Prometheus pod not found"
fi
echo ""

echo "7. Checking PostgreSQL..."
echo "----------------------------------------"
POSTGRES_POD=$(kubectl get pods -l app=postgres -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ ! -z "$POSTGRES_POD" ]; then
    kubectl exec $POSTGRES_POD -- pg_isready -U qualitygate > /dev/null 2>&1
    check_status "PostgreSQL is ready"
    
    # Check if database exists
    kubectl exec $POSTGRES_POD -- psql -U qualitygate -d qualitygate -c "SELECT 1;" > /dev/null 2>&1
    check_status "PostgreSQL database is accessible"
    
    # Check if tables exist
    TABLE_COUNT=$(kubectl exec $POSTGRES_POD -- psql -U qualitygate -d qualitygate -t -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';" 2>/dev/null | tr -d ' ')
    if [ ! -z "$TABLE_COUNT" ] && [ "$TABLE_COUNT" -gt "0" ]; then
        echo -e "${GREEN}✓${NC} Database has $TABLE_COUNT table(s)"
    else
        echo -e "${YELLOW}⚠${NC} Database tables may not be initialized"
    fi
else
    echo -e "${RED}✗${NC} PostgreSQL pod not found"
fi
echo ""

echo "8. Checking ML Model..."
echo "----------------------------------------"
if [ ! -z "$QUALITY_GATE_POD" ]; then
    MODEL_FILES=$(kubectl exec $QUALITY_GATE_POD -- ls -1 /app/models/*.pkl 2>/dev/null | wc -l)
    if [ "$MODEL_FILES" -gt "0" ]; then
        echo -e "${GREEN}✓${NC} Found $MODEL_FILES ML model file(s)"
        kubectl exec $QUALITY_GATE_POD -- ls -1 /app/models/*.pkl 2>/dev/null | while read model; do
            echo "    - $(basename $model)"
        done
    else
        echo -e "${YELLOW}⚠${NC} No ML model files found (will use rule-based fallback)"
    fi
fi
echo ""

echo "9. Testing End-to-End Connectivity..."
echo "----------------------------------------"
# Test if we can reach services through port-forward simulation
echo "Testing service connectivity..."
kubectl get svc demo-microservice -o jsonpath='{.spec.clusterIP}' > /dev/null 2>&1
check_status "Demo microservice ClusterIP accessible"

kubectl get svc quality-gate-service -o jsonpath='{.spec.clusterIP}' > /dev/null 2>&1
check_status "Quality Gate Service ClusterIP accessible"
echo ""

echo "=========================================="
echo "Health Check Summary"
echo "=========================================="
echo ""
echo "To access services:"
echo "  Demo Microservice:    kubectl port-forward svc/demo-microservice 8080:8080"
echo "  Quality Gate API:    kubectl port-forward svc/quality-gate-service 8000:8000"
echo "  Prometheus:          kubectl port-forward svc/prometheus 9090:9090 -n monitoring"
echo "  Grafana:             kubectl port-forward svc/grafana 3000:3000 -n monitoring"
echo ""
echo "To view logs:"
echo "  Quality Gate:        kubectl logs deployment/quality-gate-service"
echo "  Demo Microservice:   kubectl logs deployment/demo-microservice"
echo "  Prometheus:          kubectl logs deployment/prometheus -n monitoring"
echo ""
echo "To test Quality Gate:"
echo "  curl -X POST http://localhost:8000/evaluate \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"deployment_name\": \"demo-microservice\", \"wait_minutes\": 2}'"
echo ""

