from sqlalchemy import create_engine, Column, Integer, String, Numeric, DateTime, Date, JSON, ForeignKey, Enum, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.schema import MetaData
import uuid
from datetime import datetime
from decimal import Decimal
from ..config import settings

# Versioned schema metadata
metadata = MetaData(schema=f"pipeline_v1")
Base = declarative_base(metadata=metadata)

class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    
    run_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    correlation_id = Column(String(36), nullable=False, index=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    status = Column(String(20))  # running, completed, failed
    orders_processed = Column(Integer, default=0)
    exceptions_found = Column(Integer, default=0)

class ProcessedOrder(Base):
    __tablename__ = "processed_orders"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, nullable=False)
    customer_id = Column(String(10), nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)
    order_date = Column(DateTime, nullable=False)
    status = Column(String(20), nullable=False)
    freight = Column(Numeric(10, 2))
    currency = Column(String(3), default="USD")
    total_amount = Column(Numeric(10, 2))
    lines_data = Column(JSONB)
    processed_at = Column(DateTime, default=datetime.utcnow)
    run_id = Column(UUID(as_uuid=True), ForeignKey(f"{metadata.schema}.pipeline_runs.run_id"))
    version = Column(Integer, default=1)

class OrderException(Base):
    __tablename__ = "order_exceptions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(UUID(as_uuid=True), ForeignKey(f"{metadata.schema}.pipeline_runs.run_id"))
    order_id = Column(Integer)
    exception_type = Column(String(50))  # validation, consistency, dedup
    severity = Column(String(20))  # error, warning
    message = Column(String(500))
    details = Column(JSONB)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved = Column(String(1), default="N")  # Y/N

# Engine and session
engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Create schema if not exists"""
    with engine.connect() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {metadata.schema}"))
        conn.commit()
    Base.metadata.create_all(bind=engine)