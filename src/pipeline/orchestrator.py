from typing import Dict, Any
from sqlalchemy.orm import Session
from uuid import uuid4
from datetime import datetime
import json

from .ingest import NorthwindIngestor
from .validator import OrderValidator
from .normalizer import OrderNormalizer
from .deduplicator import OrderDeduplicator
from .consistency import ConsistencyChecker
from .persister import OrderPersister
from ..models.database import PipelineRun, ProcessedOrder, SessionLocal
from ..config import settings
from ..utils.logging import setup_logging

logger = setup_logging()

class PipelineOrchestrator:
    def __init__(self):
        self.correlation_id = str(uuid4())
        logger.info(f"Starting pipeline run with correlation_id: {self.correlation_id}")
    
    def run_pipeline(self, force_reingest: bool = False) -> Dict[str, Any]:
        """Execute complete pipeline"""
        db = SessionLocal()
        
        try:
            # Create run record
            run = PipelineRun(
                correlation_id=self.correlation_id,
                status="running",
                started_at=datetime.utcnow()
            )
            db.add(run)
            db.commit()
            
            # Stage 1: Ingest
            logger.info("Stage 1: Ingesting data")
            ingestor = NorthwindIngestor(settings.NORTHWIND_SOURCE)
            try:
                ingestor.download_source()
                raw_orders = ingestor.extract_orders()
            finally:
                ingestor.cleanup()
            
            # Stage 2: Validate
            logger.info("Stage 2: Validating orders")
            valid_orders, validation_exceptions = OrderValidator.validate_orders(raw_orders)
            
            # Stage 3: Normalize
            logger.info("Stage 3: Normalizing orders")
            normalized_orders = OrderNormalizer.normalize_orders(valid_orders)
            
            # Stage 4: Deduplicate
            logger.info("Stage 4: Deduplicating orders")
            # Get existing hashes for idempotency
            existing_hashes = set()
            if not force_reingest:
                existing = db.query(ProcessedOrder.content_hash).all()
                existing_hashes = {h[0] for h in existing}
            
            deduplicator = OrderDeduplicator(existing_hashes)
            unique_orders, dedup_exceptions = deduplicator.deduplicate(normalized_orders)
            
            # Stage 5: Consistency checks
            logger.info("Stage 5: Running consistency checks")
            clean_orders, consistency_exceptions = ConsistencyChecker.check_orders(unique_orders)
            
            # Stage 6: Persist
            logger.info("Stage 6: Persisting results")
            persister = OrderPersister(db, run.run_id)
            orders_persisted = persister.persist_orders(clean_orders)
            
            # Collect all exceptions
            all_exceptions = validation_exceptions + dedup_exceptions + consistency_exceptions
            persister.persist_exceptions(all_exceptions)
            
            # Update run status
            persister.update_run_status(orders_persisted, len(all_exceptions), "completed")
            
            result = {
                "correlation_id": self.correlation_id,
                "status": "completed",
                "orders_processed": orders_persisted,
                "exceptions_found": len(all_exceptions),
                "summary": {
                    "raw_orders": len(raw_orders),
                    "validated": len(valid_orders),
                    "normalized": len(normalized_orders),
                    "unique": len(unique_orders),
                    "clean": len(clean_orders),
                    "persisted": orders_persisted
                }
            }
            
            logger.info(f"Pipeline completed: {json.dumps(result)}")
            return result
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            if 'run' in locals():
                run.status = "failed"
                run.completed_at = datetime.utcnow()
                db.commit()
            raise
        finally:
            db.close()
    
    @staticmethod
    def get_pipeline_status(run_id: str = None) -> Dict[str, Any]:
        """Get status of pipeline runs"""
        db = SessionLocal()
        try:
            if run_id:
                run = db.query(PipelineRun).filter(PipelineRun.run_id == run_id).first()
                if run:
                    return {
                        "run_id": str(run.run_id),
                        "correlation_id": run.correlation_id,
                        "status": run.status,
                        "started_at": run.started_at.isoformat(),
                        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                        "orders_processed": run.orders_processed,
                        "exceptions_found": run.exceptions_found
                    }
            else:
                # Return last 10 runs
                runs = db.query(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(10).all()
                return {
                    "runs": [
                        {
                            "run_id": str(r.run_id),
                            "correlation_id": r.correlation_id,
                            "status": r.status,
                            "started_at": r.started_at.isoformat(),
                            "orders_processed": r.orders_processed,
                            "exceptions_found": r.exceptions_found
                        } for r in runs
                    ]
                }
        finally:
            db.close()