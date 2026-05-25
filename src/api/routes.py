from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime
import uuid

from ..pipeline.orchestrator import PipelineOrchestrator
from ..models.database import SessionLocal, ProcessedOrder, OrderException, PipelineRun
from ..config import settings
from ..utils.logging import setup_logging

logger = setup_logging()
app = FastAPI(title="Northwind Pipeline API", version="1.0.0")
security = HTTPBearer()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PipelineResponse(BaseModel):
    correlation_id: str
    status: str
    orders_processed: int
    exceptions_found: int
    summary: dict

class OrderResponse(BaseModel):
    order_id: int
    customer_id: str
    status: str
    total_amount: float
    freight: float
    currency: str
    processed_at: datetime
    exception_count: Optional[int] = 0

class ExceptionResponse(BaseModel):
    id: int
    run_id: str
    order_id: Optional[int]
    exception_type: str
    severity: str
    message: str
    created_at: datetime
    resolved: str

def verify_api_key(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.credentials != settings.API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return credentials.credentials

@app.post("/pipeline/run", response_model=PipelineResponse)
async def trigger_pipeline(
    force: bool = Query(False, description="Force re-ingest all orders"),
    api_key: str = Depends(verify_api_key)
):
    """Trigger a new pipeline run"""
    try:
        orchestrator = PipelineOrchestrator()
        result = orchestrator.run_pipeline(force_reingest=force)
        return PipelineResponse(**result)
    except Exception as e:
        logger.error(f"Pipeline run failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/pipeline/status")
async def get_pipeline_status(
    run_id: Optional[str] = None,
    api_key: str = Depends(verify_api_key)
):
    """Get pipeline run status"""
    return PipelineOrchestrator.get_pipeline_status(run_id)

@app.get("/orders", response_model=List[OrderResponse])
async def get_orders(
    status: Optional[str] = None,
    customer_id: Optional[str] = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
    api_key: str = Depends(verify_api_key)
):
    """Get processed orders with optional filters"""
    db = SessionLocal()
    try:
        query = db.query(ProcessedOrder)
        
        if status:
            query = query.filter(ProcessedOrder.status == status)
        if customer_id:
            query = query.filter(ProcessedOrder.customer_id == customer_id)
        
        orders = query.order_by(ProcessedOrder.order_date.desc()).offset(offset).limit(limit).all()
        
        # Get exception counts for each order
        result = []
        for order in orders:
            exc_count = db.query(OrderException).filter(
                OrderException.order_id == order.order_id,
                OrderException.resolved == "N"
            ).count()
            
            result.append(OrderResponse(
                order_id=order.order_id,
                customer_id=order.customer_id,
                status=order.status,
                total_amount=float(order.total_amount) if order.total_amount else 0,
                freight=float(order.freight) if order.freight else 0,
                currency=order.currency or "USD",
                processed_at=order.processed_at,
                exception_count=exc_count
            ))
        
        return result
    finally:
        db.close()

@app.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order_detail(
    order_id: int,
    api_key: str = Depends(verify_api_key)
):
    """Get detailed order information"""
    db = SessionLocal()
    try:
        order = db.query(ProcessedOrder).filter(ProcessedOrder.order_id == order_id).first()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        exc_count = db.query(OrderException).filter(
            OrderException.order_id == order_id,
            OrderException.resolved == "N"
        ).count()
        
        return OrderResponse(
            order_id=order.order_id,
            customer_id=order.customer_id,
            status=order.status,
            total_amount=float(order.total_amount) if order.total_amount else 0,
            freight=float(order.freight) if order.freight else 0,
            currency=order.currency or "USD",
            processed_at=order.processed_at,
            exception_count=exc_count
        )
    finally:
        db.close()

@app.get("/exceptions", response_model=List[ExceptionResponse])
async def get_exceptions(
    severity: Optional[str] = None,
    exception_type: Optional[str] = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
    api_key: str = Depends(verify_api_key)
):
    """Get pipeline exceptions"""
    db = SessionLocal()
    try:
        query = db.query(OrderException)
        
        if severity:
            query = query.filter(OrderException.severity == severity)
        if exception_type:
            query = query.filter(OrderException.exception_type == exception_type)
        
        exceptions = query.order_by(OrderException.created_at.desc()).offset(offset).limit(limit).all()
        
        return [
            ExceptionResponse(
                id=exc.id,
                run_id=str(exc.run_id),
                order_id=exc.order_id,
                exception_type=exc.exception_type,
                severity=exc.severity,
                message=exc.message,
                created_at=exc.created_at,
                resolved=exc.resolved
            ) for exc in exceptions
        ]
    finally:
        db.close()

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}