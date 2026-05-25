import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from src.models.canonical import Order, OrderLine, OrderStatus, Currency
from src.pipeline.deduplicator import OrderDeduplicator

@pytest.fixture
def sample_orders():
    """Create sample orders for testing"""
    line1 = OrderLine(
        product_id=1,
        product_name="Test Product",
        quantity=2,
        unit_price=Decimal("10.00"),
        discount=Decimal("0"),
        line_total=Decimal("20.00")
    )
    
    order1 = Order(
        order_id=1,
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        status=OrderStatus.NEW,
        currency=Currency.USD,
        lines=[line1]
    )
    
    order2 = Order(
        order_id=1,  # Same ID
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        status=OrderStatus.NEW,
        currency=Currency.USD,
        lines=[line1]
    )
    
    order3 = Order(
        order_id=2,  # Different ID, same content
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now() + timedelta(hours=1),
        status=OrderStatus.NEW,
        currency=Currency.USD,
        lines=[line1]
    )
    
    return [order1, order2, order3]

def test_deduplicate_identical_orders(sample_orders):
    """Test that identical orders are deduplicated"""
    dedup = OrderDeduplicator()
    unique, duplicates = dedup.deduplicate(sample_orders)
    
    # Should keep only first unique order
    assert len(unique) == 1
    assert len(duplicates) >= 1
    
def test_deduplicate_with_existing_hashes(sample_orders):
    """Test deduplication with pre-existing hashes"""
    existing_hash = sample_orders[0].content_hash
    dedup = OrderDeduplicator(existing_hashes={existing_hash})
    
    unique, duplicates = dedup.deduplicate(sample_orders)
    
    # All orders should be duplicates
    assert len(unique) == 0
    assert len(duplicates) == 3

def test_different_orders_not_deduped():
    """Test that different orders are not deduplicated"""
    line1 = OrderLine(
        product_id=1,
        product_name="Product A",
        quantity=1,
        unit_price=Decimal("10.00"),
        discount=Decimal("0"),
        line_total=Decimal("10.00")
    )
    
    line2 = OrderLine(
        product_id=2,
        product_name="Product B",
        quantity=1,
        unit_price=Decimal("20.00"),
        discount=Decimal("0"),
        line_total=Decimal("20.00")
    )
    
    order1 = Order(
        order_id=1,
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        status=OrderStatus.NEW,
        currency=Currency.USD,
        lines=[line1]
    )
    
    order2 = Order(
        order_id=2,
        customer_id="ALFKI",
        employee_id=1,
        order_date=datetime.now(),
        status=OrderStatus.NEW,
        currency=Currency.USD,
        lines=[line2]
    )
    
    dedup = OrderDeduplicator()
    unique, duplicates = dedup.deduplicate([order1, order2])
    
    assert len(unique) == 2
    assert len(duplicates) == 0