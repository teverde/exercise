from typing import List, Dict, Any
from ..models.canonical import Order, OrderStatus
from ..utils.logging import setup_logging
from decimal import Decimal
import hashlib
import json

logger = setup_logging()

class ConsistencyChecker:
    """Business rules for order consistency"""
    
    @staticmethod
    def check_orders(orders: List[Order]) -> tuple[List[Order], List[Dict[str, Any]]]:
        """Run all consistency checks"""
        all_exceptions = []
        valid_orders = []
        
        for order in orders:
            exceptions = []
            
            # Rule 1: Order total must match sum of line totals
            exceptions.extend(ConsistencyChecker._check_total_coherence(order))
            
            # Rule 2: Cancelled orders should not have items or freight
            exceptions.extend(ConsistencyChecker._check_cancelled_state(order))
            
            # Rule 3: Shipped orders must have valid dates
            exceptions.extend(ConsistencyChecker._check_shipping_dates(order))
            
            if exceptions:
                all_exceptions.extend(exceptions)
            else:
                valid_orders.append(order)
        
        logger.info(f"Consistency: {len(valid_orders)} clean, {len(all_exceptions)} issues")
        return valid_orders, all_exceptions
    
    @staticmethod
    def _check_total_coherence(order: Order) -> List[Dict[str, Any]]:
        """Rule 1: Verify order freight + lines total coherence"""
        exceptions = []
        
        # Calculate expected total
        line_total = sum(line.line_total for line in order.lines)
        freight = order.freight or Decimal("0")
        expected_total = line_total + freight
        
        # Northwind doesn't have an explicit order total field,
        # so we check that freight doesn't exceed a reasonable threshold
        if freight > line_total * Decimal("0.5"):  # Freight > 50% of items
            exceptions.append({
                "order_id": order.order_id,
                "exception_type": "consistency_freight",
                "severity": "warning",
                "message": f"High freight relative to order: freight={freight}, items_total={line_total}",
                "details": {
                    "freight": str(freight),
                    "line_total": str(line_total),
                    "ratio": str(freight / line_total if line_total > 0 else 0)
                }
            })
        
        return exceptions
    
    @staticmethod
    def _check_cancelled_state(order: Order) -> List[Dict[str, Any]]:
        """Rule 2: Check order status consistency"""
        exceptions = []
        
        if order.status == OrderStatus.CANCELLED:
            # Cancelled orders shouldn't have shipped date
            if order.shipped_date:
                exceptions.append({
                    "order_id": order.order_id,
                    "exception_type": "consistency_cancelled_shipped",
                    "severity": "error",
                    "message": f"Cancelled order {order.order_id} has shipped date",
                    "details": {"shipped_date": str(order.shipped_date)}
                })
            
            # Warn if cancelled order has items (might be valid in some cases)
            if order.lines and len(order.lines) > 0:
                exceptions.append({
                    "order_id": order.order_id,
                    "exception_type": "consistency_cancelled_items",
                    "severity": "warning",
                    "message": f"Cancelled order {order.order_id} still has {len(order.lines)} items",
                    "details": {"item_count": len(order.lines)}
                })
        
        return exceptions
    
    @staticmethod
    def _check_shipping_dates(order: Order) -> List[Dict[str, Any]]:
        """Rule 3: Validate shipping date logic"""
        exceptions = []
        
        if order.status == OrderStatus.SHIPPED:
            # Must have shipped date
            if not order.shipped_date:
                exceptions.append({
                    "order_id": order.order_id,
                    "exception_type": "consistency_missing_ship_date",
                    "severity": "error",
                    "message": f"Shipped order {order.order_id} missing shipped date",
                    "details": {}
                })
            
            # Shipped date should be after order date
            if order.shipped_date and order.shipped_date < order.order_date:
                exceptions.append({
                    "order_id": order.order_id,
                    "exception_type": "consistency_ship_before_order",
                    "severity": "error",
                    "message": f"Shipped date before order date",
                    "details": {
                        "order_date": str(order.order_date),
                        "shipped_date": str(order.shipped_date)
                    }
                })
        
        return exceptions