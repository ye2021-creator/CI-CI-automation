"""
Database models and connection for Quality Gate Service
"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://qualitygate:qualitygate@postgres:5432/qualitygate"
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocreate=False, autoflush=False, bind=engine)
Base = declarative_base()


class Deployment(Base):
    """Deployment record"""
    __tablename__ = "deployments"
    
    id = Column(Integer, primary_key=True, index=True)
    deployment_name = Column(String, index=True)
    namespace = Column(String, default="default")
    image_tag = Column(String)
    commit_sha = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    evaluated_at = Column(DateTime, nullable=True)
    decision = Column(String)  # 'pass' or 'fail'
    confidence = Column(Float, nullable=True)
    rolled_back = Column(Boolean, default=False)


class MetricSnapshot(Base):
    """Metric snapshot for a deployment"""
    __tablename__ = "metric_snapshots"
    
    id = Column(Integer, primary_key=True, index=True)
    deployment_id = Column(Integer, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Aggregated metrics
    avg_error_rate = Column(Float)
    p95_latency_ms = Column(Float)
    throughput_rps = Column(Float)
    total_requests = Column(Integer)
    total_errors = Column(Integer)
    
    # Raw feature vector (JSON)
    feature_vector = Column(Text)


class EvaluationResult(Base):
    """ML evaluation result"""
    __tablename__ = "evaluation_results"
    
    id = Column(Integer, primary_key=True, index=True)
    deployment_id = Column(Integer, index=True)
    model_version = Column(String)
    prediction = Column(String)  # 'good' or 'bad'
    probability = Column(Float)
    features_used = Column(Text)  # JSON
    evaluated_at = Column(DateTime, default=datetime.utcnow)


class ModelMetadata(Base):
    """ML model metadata"""
    __tablename__ = "model_metadata"
    
    id = Column(Integer, primary_key=True, index=True)
    version = Column(String, unique=True, index=True)
    model_type = Column(String)  # 'random_forest' or 'lightgbm'
    model_path = Column(String)
    trained_at = Column(DateTime, default=datetime.utcnow)
    training_samples = Column(Integer)
    accuracy = Column(Float, nullable=True)
    is_active = Column(Boolean, default=False)


def init_db():
    """Initialize database tables"""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

