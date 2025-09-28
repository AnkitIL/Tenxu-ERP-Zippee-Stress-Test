"""
Order coordination between Saleor and ERP flows.
Manages order ID storage and retrieval for cross-system communication.
"""
import threading
from typing import Dict, List, Optional
from collections import defaultdict
import logging

logger = logging.getLogger("locust")

class OrderCoordinator:
    """Coordinates order data between Saleor and ERP systems"""
    
    def __init__(self):
        self.lock = threading.Lock()
        self.orders: Dict[str, Dict] = {}  # order_id -> order_data
        self.pending_orders: List[str] = []  # Orders waiting for ERP processing
        self.processed_orders: List[str] = []  # Orders processed by ERP
    
    def store_order(self, order_id: str, order_data: Dict):
        """Store order data from Saleor"""
        with self.lock:
            self.orders[order_id] = {
                **order_data,
                "status": "created",
                "created_at": self._get_timestamp()
            }
            self.pending_orders.append(order_id)
            logger.info(f"Stored order {order_id} for ERP processing")
    
    def get_pending_orders(self) -> List[str]:
        """Get list of orders pending ERP processing"""
        with self.lock:
            return self.pending_orders.copy()
    
    def get_order_data(self, order_id: str) -> Optional[Dict]:
        """Get order data by ID"""
        with self.lock:
            return self.orders.get(order_id)
    
    def mark_order_processed(self, order_id: str, dn_number: str = None, additional_data: Dict = None):
        """Mark order as processed by ERP"""
        with self.lock:
            if order_id in self.orders:
                self.orders[order_id]["status"] = "processed"
                self.orders[order_id]["processed_at"] = self._get_timestamp()
                
                if dn_number:
                    self.orders[order_id]["dn_number"] = dn_number
                
                if additional_data:
                    self.orders[order_id]["erp_data"] = additional_data
                
                if order_id in self.pending_orders:
                    self.pending_orders.remove(order_id)
                
                self.processed_orders.append(order_id)
                logger.info(f"Order {order_id} marked as processed with DN: {dn_number}")
    
    def get_order_status(self, order_id: str) -> str:
        """Get status of an order"""
        with self.lock:
            order = self.orders.get(order_id)
            return order.get("status", "unknown") if order else "not_found"
    
    def get_processed_orders(self) -> List[str]:
        """Get list of processed orders"""
        with self.lock:
            return self.processed_orders.copy()
    
    def get_order_statistics(self) -> Dict:
        """Get order processing statistics"""
        with self.lock:
            total_orders = len(self.orders)
            pending_count = len(self.pending_orders)
            processed_count = len(self.processed_orders)
            
            return {
                "total_orders": total_orders,
                "pending_orders": pending_count,
                "processed_orders": processed_count,
                "processing_rate": processed_count / total_orders if total_orders > 0 else 0
            }
    
    def _get_timestamp(self) -> str:
        """Get current timestamp"""
        import time
        return str(int(time.time()))
    
    def clear_orders(self):
        """Clear all order data (for testing)"""
        with self.lock:
            self.orders.clear()
            self.pending_orders.clear()
            self.processed_orders.clear()

# Global order coordinator instance
order_coordinator = OrderCoordinator()
