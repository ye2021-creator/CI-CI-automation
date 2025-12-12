"""
ML inference for deployment evaluation
"""

import os
import json
import joblib
import numpy as np
from typing import Dict, Optional, Tuple
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class MLInference:
    """ML model inference for deployment evaluation"""
    
    def __init__(self, model_dir: str = "/app/models"):
        self.model_dir = Path(model_dir)
        self.model = None
        self.model_version = None
        self.load_active_model()
    
    def load_active_model(self):
        """Load the active ML model"""
        try:
            # Look for active model file
            model_files = list(self.model_dir.glob("*.pkl"))
            if not model_files:
                logger.warning("No model files found, using default decision")
                return
            
            # Load the most recent model (or check metadata for active model)
            latest_model = max(model_files, key=lambda p: p.stat().st_mtime)
            self.model = joblib.load(latest_model)
            self.model_version = latest_model.stem
            logger.info(f"Loaded model: {self.model_version}")
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            self.model = None
    
    def create_feature_vector(self, metrics: Dict) -> np.ndarray:
        """
        Create feature vector from metrics snapshot
        Features:
        - avg_error_rate
        - p95_latency_ms
        - throughput_rps
        - total_requests
        - total_errors
        """
        features = np.array([
            metrics.get("avg_error_rate", 0.0),
            metrics.get("p95_latency_ms", 0.0),
            metrics.get("throughput_rps", 0.0),
            metrics.get("total_requests", 0),
            metrics.get("total_errors", 0)
        ]).reshape(1, -1)
        
        return features
    
    def predict(self, metrics: Dict) -> Tuple[str, float, Dict]:
        """
        Predict deployment quality
        
        Returns:
            (prediction, probability, features_dict)
            prediction: 'good' or 'bad'
            probability: confidence score
            features_dict: features used for prediction
        """
        if self.model is None:
            # Fallback to rule-based decision if no model
            logger.warning("No ML model available, using rule-based fallback")
            return self._rule_based_decision(metrics)
        
        try:
            features = self.create_feature_vector(metrics)
            features_dict = {
                "avg_error_rate": float(features[0][0]),
                "p95_latency_ms": float(features[0][1]),
                "throughput_rps": float(features[0][2]),
                "total_requests": int(features[0][3]),
                "total_errors": int(features[0][4])
            }
            
            # Get prediction and probability
            prediction_proba = self.model.predict_proba(features)[0]
            
            # Model classes: [0='bad', 1='good'] or ['bad', 'good']
            if hasattr(self.model, 'classes_'):
                classes = self.model.classes_
                if len(classes) == 2:
                    if classes[0] == 0 or classes[0] == 'bad':
                        bad_prob = prediction_proba[0]
                        good_prob = prediction_proba[1]
                    else:
                        bad_prob = prediction_proba[1]
                        good_prob = prediction_proba[0]
                else:
                    # Binary classification
                    bad_prob = prediction_proba[0]
                    good_prob = prediction_proba[1]
            else:
                # Assume standard binary classification
                bad_prob = prediction_proba[0]
                good_prob = prediction_proba[1]
            
            prediction = 'bad' if bad_prob > good_prob else 'good'
            confidence = max(bad_prob, good_prob)
            
            return prediction, confidence, features_dict
            
        except Exception as e:
            logger.error(f"ML prediction failed: {e}, falling back to rule-based")
            return self._rule_based_decision(metrics)
    
    def _rule_based_decision(self, metrics: Dict) -> Tuple[str, float, Dict]:
        """
        Rule-based fallback decision (same as labeling rule)
        """
        error_rate = metrics.get("avg_error_rate", 0.0)
        p95_latency = metrics.get("p95_latency_ms", 0.0)
        
        is_bad = (error_rate > 0.05) or (p95_latency > 500.0)
        prediction = 'bad' if is_bad else 'good'
        confidence = 1.0  # Rule-based has full confidence
        
        features_dict = {
            "avg_error_rate": error_rate,
            "p95_latency_ms": p95_latency,
            "throughput_rps": metrics.get("throughput_rps", 0.0),
            "total_requests": metrics.get("total_requests", 0),
            "total_errors": metrics.get("total_errors", 0)
        }
        
        return prediction, confidence, features_dict

