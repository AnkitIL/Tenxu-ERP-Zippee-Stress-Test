"""
ERP user simulation for stress testing.
Handles order processing, DN number retrieval, and additional ERP operations.
"""
import time
import random
import json
from typing import Optional
from locust import HttpUser, task, between
import logging
from utils.order_coordinator import order_coordinator
from utils.constants import CONTENT_TYPE_JSON, AUTHORIZATION_HEADER, BEARER_TOKEN_PREFIX
from config.settings import settings

logger = logging.getLogger("locust")

class ERPUser(HttpUser):
    """Simulates ERP system behavior"""
    
    wait_time = between(settings.timing.MIN_SLEEP, settings.timing.MAX_SLEEP)
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.auth_token = None
        self.processed_orders = 0
    
    def on_start(self):
        """Initialize ERP session"""
        self.authenticate_erp()
    
    @task(weight=10)
    def process_orders(self):
        """Process pending orders from Saleor"""
        if not self.auth_token:
            logger.warning("ERP not authenticated, skipping order processing")
            return
        
        # Get pending orders
        pending_orders = order_coordinator.get_pending_orders()
        
        if not pending_orders:
            logger.info("No pending orders to process")
            time.sleep(random.uniform(1, 2))
            return
        
        # Process each pending order
        for order_id in pending_orders[:5]:  # Process up to 5 orders at a time
            self.process_single_order(order_id)
            time.sleep(random.uniform(0.5, 1))
    
    def authenticate_erp(self):
        """Authenticate with ERP system"""
        credentials = {
            "username": "erp_user",
            "password": "erp_password"
        }
        
        response = self.client.post(
            f"{settings.api.ERP_BASE_URL}/auth/login",
            json=credentials,
            headers={"Content-Type": CONTENT_TYPE_JSON}
        )
        
        if response.ok:
            data = response.json()
            self.auth_token = data.get("token")
            logger.info("ERP authenticated successfully")
        else:
            logger.error(f"ERP authentication failed: {response.status_code}")
    
    def process_single_order(self, order_id: str):
        """Process a single order through ERP"""
        try:
            # Get order data
            order_data = order_coordinator.get_order_data(order_id)
            if not order_data:
                logger.warning(f"Order data not found for {order_id}")
                return
            
            logger.info(f"Processing order {order_id} in ERP")
            
            # Step 1: Create order in ERP
            erp_order_id = self.create_erp_order(order_data)
            if not erp_order_id:
                logger.error(f"Failed to create ERP order for {order_id}")
                return
            
            # Step 2: Get DN number
            dn_number = self.get_dn_number(erp_order_id)
            if not dn_number:
                logger.error(f"Failed to get DN number for order {order_id}")
                return
            
            # Step 3: Additional ERP operations
            self.perform_additional_erp_operations(erp_order_id, dn_number)
            
            # Mark order as processed
            order_coordinator.mark_order_processed(
                order_id, 
                dn_number=dn_number,
                additional_data={
                    "erp_order_id": erp_order_id,
                    "processed_at": str(int(time.time()))
                }
            )
            
            self.processed_orders += 1
            logger.info(f"Successfully processed order {order_id} with DN: {dn_number}")
            
        except Exception as e:
            logger.error(f"Error processing order {order_id}: {str(e)}")
    
    def create_erp_order(self, order_data: dict) -> Optional[str]:
        """Create order in ERP system"""
        erp_order_payload = {
            "external_order_id": order_data.get("order_number"),
            "customer_email": order_data.get("user_email"),
            "customer_id": order_data.get("user_id"),
            "order_data": order_data,
            "source": "saleor"
        }
        
        response = self.client.post(
            f"{settings.api.ERP_BASE_URL}/orders/create",
            json=erp_order_payload,
            headers={
                "Content-Type": CONTENT_TYPE_JSON,
                "Authorization": f"Bearer {self.auth_token}"
            }
        )
        
        if response.ok:
            data = response.json()
            erp_order_id = data.get("order_id")
            logger.info(f"Created ERP order: {erp_order_id}")
            return erp_order_id
        else:
            logger.error(f"Failed to create ERP order: {response.status_code}")
            return None
    
    def get_dn_number(self, erp_order_id: str) -> Optional[str]:
        """Get DN (Delivery Note) number for the order"""
        response = self.client.get(
            f"{settings.api.ERP_BASE_URL}/orders/{erp_order_id}/dn-number",
            headers={AUTHORIZATION_HEADER: f"{BEARER_TOKEN_PREFIX} {self.auth_token}"}
        )
        
        if response.ok:
            data = response.json()
            dn_number = data.get("dn_number")
            logger.info(f"Retrieved DN number: {dn_number} for ERP order {erp_order_id}")
            return dn_number
        else:
            logger.error(f"Failed to get DN number: {response.status_code}")
            return None
    
    def perform_additional_erp_operations(self, erp_order_id: str, dn_number: str):
        """Perform additional ERP operations"""
        try:
            # Operation 1: Update order status
            self.update_order_status(erp_order_id, "processing")
            
            # Operation 2: Generate shipping label
            self.generate_shipping_label(erp_order_id, dn_number)
            
            # Operation 3: Update inventory
            self.update_inventory(erp_order_id)
            
            # Operation 4: Send notifications
            self.send_order_notifications(erp_order_id)
            
            # Operation 5: Final status update
            self.update_order_status(erp_order_id, "ready_for_shipment")
            
        except Exception as e:
            logger.error(f"Error in additional ERP operations for {erp_order_id}: {str(e)}")
    
    def update_order_status(self, erp_order_id: str, status: str):
        """Update order status in ERP"""
        response = self.client.patch(
            f"{settings.api.ERP_BASE_URL}/orders/{erp_order_id}/status",
            json={"status": status},
            headers={
                "Content-Type": CONTENT_TYPE_JSON,
                "Authorization": f"Bearer {self.auth_token}"
            }
        )
        
        if response.ok:
            logger.info(f"Updated order {erp_order_id} status to {status}")
        else:
            logger.error(f"Failed to update order status: {response.status_code}")
    
    def generate_shipping_label(self, erp_order_id: str, dn_number: str):
        """Generate shipping label"""
        response = self.client.post(
            f"{settings.api.ERP_BASE_URL}/orders/{erp_order_id}/shipping-label",
            json={"dn_number": dn_number},
            headers={
                "Content-Type": CONTENT_TYPE_JSON,
                "Authorization": f"Bearer {self.auth_token}"
            }
        )
        
        if response.ok:
            logger.info(f"Generated shipping label for order {erp_order_id}")
        else:
            logger.error(f"Failed to generate shipping label: {response.status_code}")
    
    def update_inventory(self, erp_order_id: str):
        """Update inventory levels"""
        response = self.client.post(
            f"{settings.api.ERP_BASE_URL}/inventory/update",
            json={"order_id": erp_order_id},
            headers={
                "Content-Type": CONTENT_TYPE_JSON,
                "Authorization": f"Bearer {self.auth_token}"
            }
        )
        
        if response.ok:
            logger.info(f"Updated inventory for order {erp_order_id}")
        else:
            logger.error(f"Failed to update inventory: {response.status_code}")
    
    def send_order_notifications(self, erp_order_id: str):
        """Send order notifications"""
        response = self.client.post(
            f"{settings.api.ERP_BASE_URL}/notifications/order-processed",
            json={"order_id": erp_order_id},
            headers={
                "Content-Type": CONTENT_TYPE_JSON,
                "Authorization": f"Bearer {self.auth_token}"
            }
        )
        
        if response.ok:
            logger.info(f"Sent notifications for order {erp_order_id}")
        else:
            logger.error(f"Failed to send notifications: {response.status_code}")
    
    @task(weight=1)
    def get_order_statistics(self):
        """Get order processing statistics"""
        stats = order_coordinator.get_order_statistics()
        logger.info(f"Order statistics: {stats}")
        
        # Simulate ERP dashboard access
        response = self.client.get(
            f"{settings.api.ERP_BASE_URL}/dashboard/statistics",
            headers={AUTHORIZATION_HEADER: f"{BEARER_TOKEN_PREFIX} {self.auth_token}"}
        )
        
        if response.ok:
            logger.info("Retrieved ERP dashboard statistics")
        else:
            logger.error(f"Failed to get dashboard statistics: {response.status_code}")
