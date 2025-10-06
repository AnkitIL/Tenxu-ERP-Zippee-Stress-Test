"""
Order coordination between Saleor and ERP flows.
Manages order ID storage and retrieval for cross-system communication.
"""
import threading
from typing import Dict, List, Optional
from collections import defaultdict
import logging
import time

logger = logging.getLogger("locust")

class OrderCoordinator:
    """Coordinates order data between Saleor and ERP systems"""
    
    def __init__(self, min_age_seconds: float = 2.0):
        self.lock = threading.Lock()
        self.orders: Dict[str, Dict] = {}  # order_id -> order_data
        self.pending_orders: List[str] = []  # Orders waiting for ERP processing
        self.processed_orders: List[str] = []  # Orders processed by ERP
        self.min_age_seconds = min_age_seconds  # Minimum age before order can be processed
    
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
    
    def get_pending_orders(self, min_age_seconds: Optional[float] = None) -> List[str]:
        """Get list of orders pending ERP processing that are at least min_age_seconds old and not being processed"""
        if min_age_seconds is None:
            min_age_seconds = self.min_age_seconds
            
        current_time = time.time()
        eligible_orders = []
        
        with self.lock:
            for order_id in self.pending_orders:
                order_data = self.orders.get(order_id)
                if order_data and order_data.get("created_at"):
                    # Check if order is not being processed
                    order_status = order_data.get("status", "created")
                    if order_status == "processing":
                        logger.debug(f"Order {order_id} is being processed, skipping")
                        continue
                    
                    try:
                        created_timestamp = float(order_data["created_at"])
                        age_seconds = current_time - created_timestamp
                        
                        if age_seconds >= min_age_seconds:
                            eligible_orders.append(order_id)
                        else:
                            logger.debug(f"Order {order_id} too young: {age_seconds:.2f}s < {min_age_seconds}s")
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Invalid timestamp for order {order_id}: {e}")
                        # Include orders with invalid timestamps (fallback)
                        eligible_orders.append(order_id)
        
        if eligible_orders:
            logger.info(f"Found {len(eligible_orders)} eligible orders (age >= {min_age_seconds}s, not processing) out of {len(self.pending_orders)} pending")
        
        return eligible_orders
    
    def get_orders_by_age(self, min_age_seconds: float) -> List[str]:
        """Get orders that are at least min_age_seconds old (bypasses default min_age)"""
        return self.get_pending_orders(min_age_seconds)
    
    def get_order_age(self, order_id: str) -> Optional[float]:
        """Get the age of an order in seconds"""
        with self.lock:
            order_data = self.orders.get(order_id)
            if order_data and order_data.get("created_at"):
                try:
                    created_timestamp = float(order_data["created_at"])
                    return time.time() - created_timestamp
                except (ValueError, TypeError):
                    return None
            return None
    
    def get_order_data(self, order_id: str) -> Optional[Dict]:
        """Get order data by ID"""
        with self.lock:
            return self.orders.get(order_id)
    
    def mark_order_processing(self, order_id: str):
        """Mark order as being processed to prevent reprocessing"""
        with self.lock:
            if order_id in self.orders:
                self.orders[order_id]["status"] = "processing"
                self.orders[order_id]["processing_at"] = self._get_timestamp()
                
                # Remove from pending orders to prevent other ERP users from picking it up
                if order_id in self.pending_orders:
                    self.pending_orders.remove(order_id)
                
                logger.info(f"Order {order_id} marked as processing")
    
    def mark_order_failed(self, order_id: str, error_message: str = None):
        """Mark order as failed and return it to pending for retry"""
        with self.lock:
            if order_id in self.orders:
                self.orders[order_id]["status"] = "failed"
                self.orders[order_id]["failed_at"] = self._get_timestamp()
                
                if error_message:
                    self.orders[order_id]["error_message"] = error_message
                
                # Return to pending orders for retry (but with delay)
                if order_id not in self.pending_orders:
                    self.pending_orders.append(order_id)
                
                logger.warning(f"Order {order_id} marked as failed: {error_message}")
    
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
                
                # Ensure it's removed from pending orders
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
            
            # Count orders by status
            status_counts = {"created": 0, "processing": 0, "processed": 0, "failed": 0}
            for order_data in self.orders.values():
                status = order_data.get("status", "created")
                status_counts[status] = status_counts.get(status, 0) + 1
            
            # Count eligible orders (age >= min_age_seconds)
            eligible_count = len(self.get_pending_orders())
            
            # Calculate average age of pending orders
            current_time = time.time()
            ages = []
            for order_id in self.pending_orders:
                order_data = self.orders.get(order_id)
                if order_data and order_data.get("created_at"):
                    try:
                        created_timestamp = float(order_data["created_at"])
                        age = current_time - created_timestamp
                        ages.append(age)
                    except (ValueError, TypeError):
                        pass
            
            avg_age = sum(ages) / len(ages) if ages else 0
            
            return {
                "total_orders": total_orders,
                "pending_orders": pending_count,
                "eligible_orders": eligible_count,
                "processed_orders": processed_count,
                "processing_orders": status_counts["processing"],
                "failed_orders": status_counts["failed"],
                "processing_rate": processed_count / total_orders if total_orders > 0 else 0,
                "avg_pending_age_seconds": round(avg_age, 2),
                "min_age_required": self.min_age_seconds,
                "status_breakdown": status_counts
            }
    
    def _get_timestamp(self) -> str:
        """Get current timestamp"""
        return str(time.time())
    
    def clear_orders(self):
        """Clear all order data (for testing)"""
        with self.lock:
            self.orders.clear()
            self.pending_orders.clear()
            self.processed_orders.clear()

# Global order coordinator instance
# Import settings here to avoid circular imports
def get_order_coordinator():
    """Get order coordinator instance with proper configuration"""
    from config.settings import settings
    return OrderCoordinator(min_age_seconds=settings.timing.ORDER_CREATION_DELAY)

order_coordinator = get_order_coordinator()
