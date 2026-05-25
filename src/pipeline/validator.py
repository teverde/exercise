from typing import List, Tuple, Dict, Any
from ..models.canonical import Order, OrderLine, OrderStatus
from ..utils.logging import setup_logging

logger = setup_logging()

class OrderValidator:
    @staticmethod
    def validate_orders(raw_orders: List[Dict[str, Any]]) -> Tuple[List[Order], List[Dict[str, Any]]]:
        """Validate and create canonical Order objects"""
        valid_orders = []
        exceptions = []
        
        for raw_order in raw_orders:
            try:
                # Determine order status
                status = OrderValidator._determine_status(raw_order)
                
                # Create OrderLine objects
                lines = []
                for line_data in raw_order["lines"]:
                    try:
                        line = OrderLine(**line_data)
                        lines.append(line)
                    except Exception as e:
                        exceptions.append({
                            "order_id": raw_order["order_id"],
                            "exception_type": "validation",
                            "severity": "error",
                            "message": f"Invalid line: {str(e)}",
                            "details": {"line_data": line_data}
                        })
                
                if not lines:
                    exceptions.append({
                        "order_id": raw_order["order_id"],
                        "exception_type": "validation",
                        "severity": "error",
                        "message": "Order has no valid lines",
                        "details": {}
                    })
                    continue
                
                # Create Order
                order_data = {
                    "order_id": raw_order["order_id"],
                    "customer_id": raw_order["customer_id"],
                    "employee_id": raw_order["employee_id"],
                    "order_date": raw_order["order_date"],
                    "required_date": raw_order["required_date"],
                    "shipped_date": raw_order["shipped_date"],
                    "status": status,
                    "freight": raw_order.get("freight", 0),
                    "ship_address": raw_order.get("ship_address"),
                    "ship_city": raw_order.get("ship_city"),
                    "ship_country": raw_order.get("ship_country"),
                    "lines": lines
                }
                
                order = Order(**order_data)
                valid_orders.append(order)
                
            except Exception as e:
                exceptions.append({
                    "order_id": raw_order.get("order_id", "unknown"),
                    "exception_type": "validation",
                    "severity": "error",
                    "message": f"Invalid order: {str(e)}",
                    "details": {"raw_order": {k: str(v) for k, v in raw_order.items() if k != "lines"}}
                })
        
        logger.info(f"Validated {len(valid_orders)} orders, {len(exceptions)} exceptions")
        return valid_orders, exceptions
    
    @staticmethod
    def _determine_status(order: Dict[str, Any]) -> OrderStatus:
        """Determine order status based on dates"""
        if order.get("shipped_date"):
            return OrderStatus.SHIPPED
        elif order.get("required_date"):
            return OrderStatus.PROCESSING
        else:
            return OrderStatus.NEW