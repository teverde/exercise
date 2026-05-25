import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from src.models.canonical import Order, OrderLine, OrderStatus, Currency
from src.pipeline.consistency import ConsistencyChecker

@pytest.fixture
def valid_order():
    """Create a valid order"""
    lines = [
        OrderLine(
            product_id=1,
            product_name="Product 1",
            quantity=2,
            unit_price=Decimal("10.00"),
            discount=Decimal("0"),
            line_total=Decimal("20.00")
        )
    ]
    
    return Order(
        order_id=1,
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        shipped_date=datetime.now() + timedelta(days=1),
        status=OrderStatus.SHIPPED,
        freight=Decimal("5.00"),
        currency=Currency.USD,
        lines=lines
    )

def test_valid_order_passes_consistency(valid_order):
    """Test that valid order passes all checks"""
    orders, exceptions = ConsistencyChecker.check_orders([valid_order])
    assert len(orders) == 1
    assert len(exceptions) == 0

def test_high_freight_warning():
    """Test Rule 1: High freight generates warning"""
    lines = [
        OrderLine(
            product_id=1,
            product_name="Product 1",
            quantity=1,
            unit_price=Decimal("10.00"),
            discount=Decimal("0"),
            line_total=Decimal("10.00")
        )
    ]
    
    order = Order(
        order_id=1,
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        status=OrderStatus.NEW,
        freight=Decimal("100.00"),  # Much higher than items
        currency=Currency.USD,
        lines=lines
    )
    
    orders, exceptions = ConsistencyChecker.check_orders([order])
    assert len(exceptions) > 0
    assert any("freight" in ex["exception_type"] for ex in exceptions)

def test_cancelled_order_with_shipped_date():
    """Test Rule 2: Cancelled order with shipped date"""
    lines = [
        OrderLine(
            product_id=1,
            product_name="Product 1",
            quantity=1,
            unit_price=Decimal("10.00"),
            discount=Decimal("0"),
            line_total=Decimal("10.00")
        )
    ]
    
    order = Order(
        order_id=1,
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        shipped_date=datetime.now() + timedelta(days=1),
        status=OrderStatus.CANCELLED,  # Inconsistent
        currency=Currency.USD,
        lines=lines
    )
    
    orders, exceptions = ConsistencyChecker.check_orders([order])
    assert len(exceptions) > 0
    assert any("cancelled" in ex["exception_type"] for ex in exceptions)

def test_shipped_with_future_date():
    """Test Rule 3: Shipped date before order date"""
    lines = [
        OrderLine(
            product_id=1,
            product_name="Product 1",
            quantity=1,
            unit_price=Decimal("10.00"),
            discount=Decimal("0"),
            line_total=Decimal("10.00")
        )
    ]
    
    order = Order(
        order_id=1,
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        shipped_date=datetime.now() - timedelta(days=1),  # Before order date
        status=OrderStatus.SHIPPED,
        currency=Currency.USD,
        lines=lines
    )
    
    orders, exceptions = ConsistencyChecker.check_orders([order])
    assert len(exceptions) > 0
    assert any("ship" in ex["exception_type"] for ex in exceptions)