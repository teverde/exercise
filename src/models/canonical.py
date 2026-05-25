from pydantic import BaseModel, Field, validator
from datetime import datetime, date
from decimal import Decimal
from typing import List, Optional
from enum import Enum
import hashlib
import json

class OrderStatus(str, Enum):
    NEW = "new"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    RETURNED = "returned"

class Currency(str, Enum):
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    MXN = "MXN"

class OrderLine(BaseModel):
    product_id: int
    product_name: str
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    discount: Decimal = Field(ge=0, le=1, default=0)
    line_total: Decimal
    
    @validator("line_total")
    def validate_line_total(cls, v, values):
        if "quantity" in values and "unit_price" in values and "discount" in values:
            expected = values["quantity"] * values["unit_price"] * (1 - values["discount"])
            if abs(v - expected) > Decimal("0.01"):
                raise ValueError(f"Line total mismatch: {v} vs expected {expected}")
        return v

class Order(BaseModel):
    order_id: int
    customer_id: str
    employee_id: Optional[int]
    order_date: datetime
    required_date: Optional[datetime]
    shipped_date: Optional[datetime]
    status: OrderStatus
    freight: Optional[Decimal] = Decimal("0")
    currency: Currency = Currency.USD
    ship_address: Optional[str]
    ship_city: Optional[str]
    ship_country: Optional[str]
    lines: List[OrderLine]
    
    @validator("status")
    def validate_status_consistency(cls, v, values):
        if "shipped_date" in values and v == OrderStatus.SHIPPED and not values["shipped_date"]:
            raise ValueError("Shipped orders must have shipped_date")
        if v == OrderStatus.CANCELLED and "lines" in values and values["lines"]:
            # Warning, not error - might want to track these
            pass
        return v
    
    @property
    def total_amount(self) -> Decimal:
        return sum(line.line_total for line in self.lines)
    
    @property
    def content_hash(self) -> str:
        """Generate hash for deduplication"""
        content = {
            "order_id": self.order_id,
            "customer_id": self.customer_id,
            "order_date": self.order_date.isoformat(),
            "lines": sorted([(l.product_id, l.quantity, l.unit_price, l.discount) 
                            for l in self.lines])
        }
        return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()