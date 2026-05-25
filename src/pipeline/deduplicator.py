from typing import List, Set, Dict, Any
from datetime import datetime, timedelta
from ..models.canonical import Order
from ..utils.logging import setup_logging
from ..config import settings

logger = setup_logging()

class OrderDeduplicator:
    def __init__(self, existing_hashes: Set[str] = None):
        self.existing_hashes = existing_hashes or set()
        self.processed_hashes: Set[str] = set()
        self.window_hours = settings.DEDUP_WINDOW_HOURS
    
    def deduplicate(self, orders: List[Order]) -> tuple[List[Order], List[Dict[str, Any]]]:
        """Remove duplicate orders within time window"""
        unique_orders = []
        duplicates = []
        
        # Sort by date for time window dedup
        sorted_orders = sorted(orders, key=lambda x: x.order_date)
        
        for order in sorted_orders:
            order_hash = order.content_hash
            
            # Check against existing hashes (from previous runs)
            if order_hash in self.existing_hashes:
                duplicates.append({
                    "order_id": order.order_id,
                    "exception_type": "dedup",
                    "severity": "warning",
                    "message": f"Duplicate order {order.order_id} (hash: {order_hash[:8]}...)",
                    "details": {"hash": order_hash}
                })
                continue
            
            # Check within current batch with time window
            is_duplicate = False
            for processed in unique_orders:
                time_diff = abs((order.order_date - processed.order_date).total_seconds())
                if time_diff <= self.window_hours * 3600:
                    # Check if it's a duplicate within window
                    if self._is_similar_order(order, processed):
                        duplicates.append({
                            "order_id": order.order_id,
                            "exception_type": "dedup_time_window",
                            "severity": "warning", 
                            "message": f"Possible duplicate within {self.window_hours}h window",
                            "details": {"similar_to": processed.order_id}
                        })
                        is_duplicate = True
                        break
            
            if not is_duplicate:
                self.processed_hashes.add(order_hash)
                unique_orders.append(order)
        
        logger.info(f"Dedup: {len(unique_orders)} unique, {len(duplicates)} duplicates removed")
        return unique_orders, duplicates
    
    @staticmethod
    def _is_similar_order(order1: Order, order2: Order) -> bool:
        """Check if two orders are likely duplicates"""
        # Same customer, similar items
        if order1.customer_id != order2.customer_id:
            return False
        
        # Check if 80%+ of line items match
        items1 = {(l.product_id, l.quantity) for l in order1.lines}
        items2 = {(l.product_id, l.quantity) for l in order2.lines}
        
        if not items1 or not items2:
            return False
        
        intersection = items1 & items2
        union = items1 | items2
        
        similarity = len(intersection) / len(union)
        return similarity > 0.8