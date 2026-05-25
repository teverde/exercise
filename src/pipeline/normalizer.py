from typing import List, Dict, Any
from ..models.canonical import Order, Currency
from ..utils.logging import setup_logging
from decimal import Decimal

logger = setup_logging()

class CurrencyNormalizer:
    """Mock currency converter with documented exchange rates"""
    
    # Mock exchange rates (simulated - 2024-01-01 rates)
    RATES = {
        "USD": Decimal("1.0"),
        "EUR": Decimal("0.85"),
        "GBP": Decimal("0.73"),
        "MXN": Decimal("17.1")
    }
    
    @staticmethod
    def normalize_to_usd(order: Order) -> Order:
        """Normalize order to USD if needed"""
        if order.currency != Currency.USD:
            rate = CurrencyNormalizer.RATES.get(order.currency.value, Decimal("1.0"))
            # Convert line totals
            for line in order.lines:
                line.line_total = line.line_total * rate
                line.unit_price = line.unit_price * rate
            
            # Convert freight
            if order.freight:
                order.freight = order.freight * rate
            
            order.currency = Currency.USD
        
        return order

class OrderNormalizer:
    @staticmethod
    def normalize_orders(orders: List[Order]) -> List[Order]:
        """Apply normalization rules"""
        normalized = []
        
        for order in orders:
            try:
                # Normalize currency to USD
                order = CurrencyNormalizer.normalize_to_usd(order)
                
                # Round all monetary values to 2 decimal places
                for line in order.lines:
                    line.line_total = round(line.line_total, 2)
                    line.unit_price = round(line.unit_price, 2)
                
                if order.freight:
                    order.freight = round(order.freight, 2)
                
                # Normalize status
                order.status = OrderNormalizer._normalize_status(order)
                
                normalized.append(order)
                
            except Exception as e:
                logger.error(f"Normalization error for order {order.order_id}: {e}")
                continue
        
        logger.info(f"Normalized {len(normalized)} orders")
        return normalized
    
    @staticmethod
    def _normalize_status(order: Order) -> str:
        """Normalize and validate order status"""
        if order.status == "shipped" and order.shipped_date is None:
            logger.warning(f"Order {order.order_id} marked as shipped but no shipped date")
        return order.status