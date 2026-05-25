from typing import List, Dict, Any
from sqlalchemy.orm import Session
from datetime import datetime
from uuid import UUID
import json
from ..models.database import ProcessedOrder, OrderException, PipelineRun
from ..models.canonical import Order
from ..utils.logging import setup_logging

logger = setup_logging()

class OrderPersister:
    def __init__(self, db: Session, run_id: UUID):
        self.db = db
        self.run_id = run_id
    
    def persist_orders(self, orders: List[Order]) -> int:
        """Persist processed orders"""
        count = 0
        for order in orders:
            try:
                # Check if already exists by content hash (idempotency)
                existing = self.db.query(ProcessedOrder).filter(
                    ProcessedOrder.content_hash == order.content_hash
                ).first()
                
                if existing:
                    logger.info(f"Order {order.order_id} already exists, skipping")
                    continue
                
                # Create new processed order
                processed = ProcessedOrder(
                    order_id=order.order_id,
                    customer_id=order.customer_id,
                    content_hash=order.content_hash,
                    order_date=order.order_date,
                    status=order.status.value,
                    freight=order.freight,
                    currency=order.currency.value,
                    total_amount=order.total_amount,
                    lines_data=json.loads(order.json(exclude={'lines'})),
                    run_id=self.run_id,
                    version=1
                )
                
                self.db.add(processed)
                count += 1
                
            except Exception as e:
                logger.error(f"Failed to persist order {order.order_id}: {e}")
                self.db.rollback()
        
        self.db.commit()
        logger.info(f"Persisted {count} new orders")
        return count
    
    def persist_exceptions(self, exceptions: List[Dict[str, Any]]):
        """Persist pipeline exceptions"""
        for exc in exceptions:
            try:
                order_exc = OrderException(
                    run_id=self.run_id,
                    order_id=exc.get("order_id"),
                    exception_type=exc["exception_type"],
                    severity=exc["severity"],
                    message=exc["message"],
                    details=json.dumps(exc.get("details", {})),
                    resolved="N"
                )
                self.db.add(order_exc)
            except Exception as e:
                logger.error(f"Failed to persist exception: {e}")
        
        self.db.commit()
    
    def update_run_status(self, orders_count: int, exceptions_count: int, status: str):
        """Update pipeline run record"""
        run = self.db.query(PipelineRun).filter(PipelineRun.run_id == self.run_id).first()
        if run:
            run.completed_at = datetime.utcnow()
            run.orders_processed = orders_count
            run.exceptions_found = exceptions_count
            run.status = status
            self.db.commit()