"""
Quality Gate Service - FastAPI application

Evaluates deployments using ML inference on Prometheus metrics
"""

import os
import json
from datetime import datetime, timedelta
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
import logging

from database import get_db, init_db, Deployment, MetricSnapshot, EvaluationResult, ModelMetadata
from prometheus_client import PrometheusClient
from ml_inference import MLInference

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Quality Gate Service", version="1.0.0")

# Initialize components
prometheus_client = PrometheusClient(
    prometheus_url=os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
)
ml_inference = MLInference(
    model_dir=os.getenv("MODEL_DIR", "/app/models")
)


# Request/Response models
class EvaluateRequest(BaseModel):
    deployment_name: str
    namespace: str = "default"
    image_tag: Optional[str] = None
    commit_sha: Optional[str] = None
    wait_minutes: int = 10  # Wait time after deployment before evaluation


class EvaluateResponse(BaseModel):
    deployment_id: int
    decision: str  # 'pass' or 'fail'
    confidence: float
    prediction: str  # 'good' or 'bad'
    metrics: dict
    evaluated_at: str


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    try:
        init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy"}


@app.post("/evaluate", response_model=EvaluateResponse)
async def evaluate_deployment(
    request: EvaluateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Evaluate a deployment using ML inference
    
    This endpoint:
    1. Creates a deployment record
    2. Waits for the specified time window
    3. Fetches metrics from Prometheus
    4. Runs ML inference
    5. Returns pass/fail decision
    """
    try:
        # Create deployment record
        deployment = Deployment(
            deployment_name=request.deployment_name,
            namespace=request.namespace,
            image_tag=request.image_tag,
            commit_sha=request.commit_sha,
            created_at=datetime.utcnow()
        )
        db.add(deployment)
        db.commit()
        db.refresh(deployment)
        
        logger.info(f"Evaluating deployment {deployment.id}: {request.deployment_name}")
        
        # Calculate time window (wait_minutes after now)
        end_time = datetime.utcnow() + timedelta(minutes=request.wait_minutes)
        start_time = datetime.utcnow() - timedelta(minutes=1)  # Start from 1 minute ago
        
        # For synchronous evaluation, we wait here
        # In production, this might be async with webhooks
        import time
        wait_seconds = request.wait_minutes * 60
        logger.info(f"Waiting {wait_seconds} seconds for metrics collection...")
        time.sleep(min(wait_seconds, 60))  # Wait up to 60 seconds for demo
        
        # Fetch metrics from Prometheus
        metrics = prometheus_client.get_metrics_snapshot(
            service_name=request.deployment_name,
            start_time=start_time,
            end_time=datetime.utcnow()
        )
        
        # Save metric snapshot
        metric_snapshot = MetricSnapshot(
            deployment_id=deployment.id,
            timestamp=datetime.utcnow(),
            avg_error_rate=metrics["avg_error_rate"],
            p95_latency_ms=metrics["p95_latency_ms"],
            throughput_rps=metrics["throughput_rps"],
            total_requests=metrics["total_requests"],
            total_errors=metrics["total_errors"],
            feature_vector=json.dumps(metrics)
        )
        db.add(metric_snapshot)
        
        # Run ML inference
        prediction, confidence, features = ml_inference.predict(metrics)
        
        # Determine pass/fail (fail if prediction is 'bad')
        decision = "fail" if prediction == "bad" else "pass"
        
        # Save evaluation result
        evaluation = EvaluationResult(
            deployment_id=deployment.id,
            model_version=ml_inference.model_version or "rule-based",
            prediction=prediction,
            probability=confidence,
            features_used=json.dumps(features),
            evaluated_at=datetime.utcnow()
        )
        db.add(evaluation)
        
        # Update deployment record
        deployment.evaluated_at = datetime.utcnow()
        deployment.decision = decision
        deployment.confidence = confidence
        
        db.commit()
        
        logger.info(f"Deployment {deployment.id} evaluation: {decision} (confidence: {confidence:.2f})")
        
        return EvaluateResponse(
            deployment_id=deployment.id,
            decision=decision,
            confidence=confidence,
            prediction=prediction,
            metrics=metrics,
            evaluated_at=deployment.evaluated_at.isoformat()
        )
        
    except Exception as e:
        logger.error(f"Evaluation failed: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/deployments/{deployment_id}")
async def get_deployment(deployment_id: int, db: Session = Depends(get_db)):
    """Get deployment evaluation details"""
    deployment = db.query(Deployment).filter(Deployment.id == deployment_id).first()
    if not deployment:
        raise HTTPException(status_code=404, detail="Deployment not found")
    
    # Get related data
    metric_snapshot = db.query(MetricSnapshot).filter(
        MetricSnapshot.deployment_id == deployment_id
    ).first()
    
    evaluation = db.query(EvaluationResult).filter(
        EvaluationResult.deployment_id == deployment_id
    ).first()
    
    return {
        "deployment": {
            "id": deployment.id,
            "deployment_name": deployment.deployment_name,
            "namespace": deployment.namespace,
            "image_tag": deployment.image_tag,
            "commit_sha": deployment.commit_sha,
            "created_at": deployment.created_at.isoformat(),
            "evaluated_at": deployment.evaluated_at.isoformat() if deployment.evaluated_at else None,
            "decision": deployment.decision,
            "confidence": deployment.confidence,
            "rolled_back": deployment.rolled_back
        },
        "metrics": {
            "avg_error_rate": metric_snapshot.avg_error_rate if metric_snapshot else None,
            "p95_latency_ms": metric_snapshot.p95_latency_ms if metric_snapshot else None,
            "throughput_rps": metric_snapshot.throughput_rps if metric_snapshot else None,
            "total_requests": metric_snapshot.total_requests if metric_snapshot else None,
            "total_errors": metric_snapshot.total_errors if metric_snapshot else None
        } if metric_snapshot else None,
        "evaluation": {
            "model_version": evaluation.model_version if evaluation else None,
            "prediction": evaluation.prediction if evaluation else None,
            "probability": evaluation.probability if evaluation else None,
            "features_used": json.loads(evaluation.features_used) if evaluation and evaluation.features_used else None
        } if evaluation else None
    }


@app.get("/deployments")
async def list_deployments(limit: int = 10, db: Session = Depends(get_db)):
    """List recent deployments"""
    deployments = db.query(Deployment).order_by(
        Deployment.created_at.desc()
    ).limit(limit).all()
    
    return [
        {
            "id": d.id,
            "deployment_name": d.deployment_name,
            "namespace": d.namespace,
            "decision": d.decision,
            "confidence": d.confidence,
            "created_at": d.created_at.isoformat(),
            "evaluated_at": d.evaluated_at.isoformat() if d.evaluated_at else None
        }
        for d in deployments
    ]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

