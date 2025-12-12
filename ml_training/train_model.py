"""
ML Training Pipeline

Trains a binary classification model on historical deployment metrics
using the deterministic labeling rule.
"""

import os
import sys
import json
from datetime import datetime
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
import lightgbm as lgb
import joblib
import logging

# Add parent directory to path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

try:
    from quality_gate.database import engine, Deployment, MetricSnapshot, ModelMetadata
except ImportError:
    # If running from within quality-gate container, adjust path
    sys.path.insert(0, '/app')
    from database import engine, Deployment, MetricSnapshot, ModelMetadata

from sqlalchemy.orm import sessionmaker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SessionLocal = sessionmaker(bind=engine)


def apply_labeling_rule(metrics: dict) -> str:
    """
    Apply the deterministic labeling rule:
    - Bad if: avg_error_rate > 0.05 OR p95_latency_ms > 500
    - Good otherwise
    """
    error_rate = metrics.get("avg_error_rate", 0.0)
    p95_latency = metrics.get("p95_latency_ms", 0.0)
    
    if error_rate > 0.05 or p95_latency > 500.0:
        return "bad"
    return "good"


def load_training_data(db_session):
    """
    Load historical metric snapshots and apply labeling rule
    """
    logger.info("Loading historical metric snapshots...")
    
    # Get all metric snapshots (we don't actually need to join with Deployment for training)
    snapshots = db_session.query(MetricSnapshot).all()
    
    if len(snapshots) == 0:
        logger.warning("No historical data found. Creating synthetic training data...")
        return create_synthetic_data()
    
    data = []
    for snapshot in snapshots:
        try:
            # Parse feature vector if it's JSON
            if snapshot.feature_vector:
                features = json.loads(snapshot.feature_vector)
            else:
                features = {
                    "avg_error_rate": snapshot.avg_error_rate,
                    "p95_latency_ms": snapshot.p95_latency_ms,
                    "throughput_rps": snapshot.throughput_rps,
                    "total_requests": snapshot.total_requests,
                    "total_errors": snapshot.total_errors
                }
            
            # Apply labeling rule
            label = apply_labeling_rule(features)
            
            data.append({
                "avg_error_rate": features.get("avg_error_rate", snapshot.avg_error_rate),
                "p95_latency_ms": features.get("p95_latency_ms", snapshot.p95_latency_ms),
                "throughput_rps": features.get("throughput_rps", snapshot.throughput_rps),
                "total_requests": features.get("total_requests", snapshot.total_requests),
                "total_errors": features.get("total_errors", snapshot.total_errors),
                "label": label
            })
        except Exception as e:
            logger.error(f"Error processing snapshot {snapshot.id}: {e}")
            continue
    
    logger.info(f"Loaded {len(data)} training examples")
    return pd.DataFrame(data)


def create_synthetic_data(n_samples: int = 1000):
    """
    Create synthetic training data for bootstrapping
    """
    logger.info(f"Creating {n_samples} synthetic training examples...")
    
    np.random.seed(42)
    data = []
    
    for _ in range(n_samples):
        # Generate realistic metrics
        error_rate = np.random.exponential(0.02)  # Most deployments have low error rates
        p95_latency = np.random.normal(200, 100)  # Mean 200ms, std 100ms
        throughput = np.random.uniform(1, 100)  # 1-100 RPS
        total_requests = np.random.randint(10, 1000)
        total_errors = int(total_requests * error_rate)
        
        # Ensure non-negative
        error_rate = max(0, min(error_rate, 1))
        p95_latency = max(0, p95_latency)
        
        # Apply labeling rule
        label = "bad" if (error_rate > 0.05 or p95_latency > 500) else "good"
        
        data.append({
            "avg_error_rate": error_rate,
            "p95_latency_ms": p95_latency,
            "throughput_rps": throughput,
            "total_requests": total_requests,
            "total_errors": total_errors,
            "label": label
        })
    
    return pd.DataFrame(data)


def train_model(df: pd.DataFrame, model_type: str = "random_forest"):
    """
    Train a binary classification model
    """
    logger.info(f"Training {model_type} model...")
    
    # Prepare features and labels
    feature_cols = ["avg_error_rate", "p95_latency_ms", "throughput_rps", "total_requests", "total_errors"]
    X = df[feature_cols].values
    y = (df["label"] == "bad").astype(int)  # 1 for bad, 0 for good
    
    # Split data
    if len(df) > 10:
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
    else:
        # Use all data for training if too few samples
        X_train, X_test, y_train, y_test = X, X, y, y
    
    # Train model
    if model_type == "random_forest":
        model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            class_weight="balanced"
        )
    elif model_type == "lightgbm":
        model = lgb.LGBMClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            class_weight="balanced",
            verbose=-1
        )
    else:
        raise ValueError(f"Unknown model type: {model_type}")
    
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    
    logger.info(f"Model accuracy: {accuracy:.3f}")
    logger.info("\nClassification Report:")
    logger.info(classification_report(y_test, y_pred, target_names=["good", "bad"]))
    
    return model, accuracy, len(df)


def save_model(model, model_type: str, accuracy: float, n_samples: int, model_dir: str = "/app/models"):
    """
    Save model with versioning
    """
    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    
    # Create version string
    version = f"{model_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    model_path = model_dir / f"{version}.pkl"
    
    # Save model
    joblib.dump(model, model_path)
    logger.info(f"Model saved to {model_path}")
    
    # Save metadata to database
    try:
        db = SessionLocal()
        
        # Deactivate previous models
        db.query(ModelMetadata).update({"is_active": False})
        
        # Create new metadata record
        metadata = ModelMetadata(
            version=version,
            model_type=model_type,
            model_path=str(model_path),
            trained_at=datetime.utcnow(),
            training_samples=n_samples,
            accuracy=accuracy,
            is_active=True
        )
        db.add(metadata)
        db.commit()
        logger.info(f"Model metadata saved: {version}")
    except Exception as e:
        logger.error(f"Failed to save model metadata: {e}")
    finally:
        db.close()
    
    return version, str(model_path)


def main():
    """Main training pipeline"""
    logger.info("Starting ML training pipeline...")
    
    # Configuration
    model_type = os.getenv("MODEL_TYPE", "random_forest")  # or "lightgbm"
    model_dir = os.getenv("MODEL_DIR", "/app/models")
    
    try:
        # Load training data
        db = SessionLocal()
        df = load_training_data(db)
        db.close()
        
        if len(df) == 0:
            logger.error("No training data available")
            return 1
        
        # Train model
        model, accuracy, n_samples = train_model(df, model_type)
        
        # Save model
        version, model_path = save_model(model, model_type, accuracy, n_samples, model_dir)
        
        logger.info(f"Training completed successfully!")
        logger.info(f"Model version: {version}")
        logger.info(f"Accuracy: {accuracy:.3f}")
        logger.info(f"Training samples: {n_samples}")
        
        return 0
        
    except Exception as e:
        logger.error(f"Training failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

