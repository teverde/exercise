import sqlite3
import tempfile
import os
import requests
from typing import List, Dict, Any
from ..utils.logging import setup_logging
from ..config import settings

logger = setup_logging()

class NorthwindIngestor:
    def __init__(self, source_url: str):
        self.source_url = source_url
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "northwind.db")
    
    def download_source(self) -> str:
        """Download Northwind SQLite database to temp location"""
        logger.info(f"Downloading Northwind from {self.source_url}")
        
        response = requests.get(self.source_url, stream=True)
        response.raise_for_status()
        
        with open(self.db_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        # Verify file size
        file_size = os.path.getsize(self.db_path)
        logger.info(f"Downloaded {file_size / 1024 / 1024:.2f} MB")
        
        return self.db_path
    
    def extract_orders(self) -> List[Dict[str, Any]]:
        """Extract orders with lines from SQLite"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        
        cursor = conn.cursor()
        
        # Get all orders with their details
        query = """
        SELECT 
            o.Id as order_id,
            o.CustomerId as customer_id,
            o.EmployeeId as employee_id,
            o.OrderDate as order_date,
            o.RequiredDate as required_date,
            o.ShippedDate as shipped_date,
            o.Freight as freight,
            o.ShipAddress as ship_address,
            o.ShipCity as ship_city,
            o.ShipCountry as ship_country,
            od.ProductId as product_id,
            p.ProductName as product_name,
            od.Quantity as quantity,
            od.UnitPrice as unit_price,
            od.Discount as discount
        FROM 'Order' o
        JOIN OrderDetail od ON o.Id = od.OrderId
        JOIN Product p ON od.ProductId = p.Id
        ORDER BY o.Id
        """
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        # Group by order
        orders = {}
        for row in rows:
            order_id = row["order_id"]
            if order_id not in orders:
                orders[order_id] = {
                    "order_id": order_id,
                    "customer_id": row["customer_id"],
                    "employee_id": row["employee_id"],
                    "order_date": row["order_date"],
                    "required_date": row["required_date"],
                    "shipped_date": row["shipped_date"],
                    "freight": row["freight"],
                    "ship_address": row["ship_address"],
                    "ship_city": row["ship_city"],
                    "ship_country": row["ship_country"],
                    "lines": []
                }
            
            # Calculate line total
            quantity = row["quantity"]
            unit_price = row["unit_price"]
            discount = row["discount"]
            line_total = quantity * unit_price * (1 - discount)
            
            orders[order_id]["lines"].append({
                "product_id": row["product_id"],
                "product_name": row["product_name"],
                "quantity": quantity,
                "unit_price": unit_price,
                "discount": discount,
                "line_total": round(line_total, 2)
            })
        
        conn.close()
        return list(orders.values())
    
    def cleanup(self):
        """Remove temporary files"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)