"""
ERP User class for handling delivery note processing in the stress test.
This class processes orders created by Saleor users through the ERP system.
"""
import json
import logging
import random
import time
import urllib.parse
from typing import Dict, Any, Optional, List
from locust import HttpUser, task, between
from config.settings import settings
from utils.order_coordinator import order_coordinator

# Configure logging
logger = logging.getLogger("locust")

class ERPUser(HttpUser):
    """ERP User that processes delivery notes for orders created by Saleor users"""
    
    wait_time = between(1, 3)
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.erp_orders_processed = 0
        self.api_key = "25986cf749b33ec"
        self.api_secret = "919eafb7765ddd8"
        self.base_url = "https://txy-erp.infinitelocus.com"
        self.session_cookies = None
        self.csrf_token = None
        
    def on_start(self):
        """Initialize ERP user session"""
        logger.info(f"🏭 ERP User started - will process delivery notes for Saleor orders")
        self.authenticate_erp()
    
    def authenticate_erp(self):
        """Authenticate with ERP system and get session cookies"""
        try:
            # Get authentication token
            auth_response = self.client.get(
                f"{self.base_url}/api/method/frappe.auth.get_logged_user",
                headers={
                    "Authorization": f"token {self.api_key}:{self.api_secret}",
                    "Content-Type": "application/json"
                }
            )
            
            if auth_response.ok:
                logger.info("✅ ERP authentication successful")
                # Store session cookies for subsequent requests
                self.session_cookies = auth_response.cookies
                return True
            else:
                logger.error(f"❌ ERP authentication failed: {auth_response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"❌ ERP authentication error: {e}")
            return False
    
    def get_csrf_token(self):
        """Get CSRF token for form submissions"""
        try:
            response = self.client.get(
                f"{self.base_url}/api/method/frappe.desk.form.load.getdoc",
                cookies=self.session_cookies,
                headers={
                    "Authorization": f"token {self.api_key}:{self.api_secret}",
                    "Content-Type": "application/json"
                }
            )
            
            if response.ok:
                # Extract CSRF token from response headers or cookies
                csrf_token = response.cookies.get('csrf_token') or 'cd72da276bed8ad88c79830c905f1a13a8d924f85800d7d938316d1f'
                self.csrf_token = csrf_token
                return csrf_token
            else:
                logger.warning(f"⚠️ Failed to get CSRF token: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"❌ CSRF token error: {e}")
            return None
    
    @task(weight=5)
    def process_delivery_notes(self):
        """Main task: Process delivery notes for pending orders"""
        # Get pending orders from order coordinator
        pending_orders = order_coordinator.get_pending_orders()
        
        if not pending_orders:
            logger.info("📭 No pending orders to process")
            return
        
        # Process a random pending order
        order_id = random.choice(pending_orders)
        order_data = order_coordinator.get_order_data(order_id)
        
        logger.info(f"🔄 Processing delivery note for order: {order_id} | {order_data.get('user_email', 'Unknown')}")
        
        # Step 1: Get delivery note by Saleor order ID
        delivery_note = self.get_delivery_note_by_saleor_order_id(order_id)
        if not delivery_note:
            logger.warning(f"⚠️ No delivery note found for order: {order_id}")
            return
        
        # Step 2: Set delivery note under picking
        if not self.set_delivery_note_under_picking(delivery_note):
            logger.error(f"❌ Failed to set delivery note under picking for order: {order_id}")
            return
        
        # Step 3: Map picked quantities to ordered quantities
        if not self.map_picked_quantities(delivery_note):
            logger.error(f"❌ Failed to map picked quantities for order: {order_id}")
            return
        
        # Mark order as processed
        order_coordinator.mark_order_processed(order_id)
        self.erp_orders_processed += 1
        
        logger.info(f"✅ Delivery note processed successfully for order: {order_id} | Progress: {self.erp_orders_processed}")
    
    def get_delivery_note_by_saleor_order_id(self, saleor_order_id: str) -> Optional[Dict[str, Any]]:
        """Step 1: Get delivery note by Saleor order ID"""
        try:
            response = self.client.get(
                f"{self.base_url}/api/method/ilerp.api.get_delivery_note_by_saleor_order_id",
                params={"saleor_order_id": saleor_order_id},
                headers={
                    "Authorization": f"token {self.api_key}:{self.api_secret}",
                    "Content-Type": "application/json"
                }
            )
            
            if response.ok:
                data = response.json()
                if data.get("message"):
                    delivery_note = data["message"]
                    logger.info(f"📋 Retrieved delivery note: {delivery_note.get('name', 'Unknown')} for order: {saleor_order_id}")
                    return delivery_note
                else:
                    logger.warning(f"⚠️ No delivery note data in response for order: {saleor_order_id}")
                    return None
            else:
                logger.error(f"❌ Failed to get delivery note: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error getting delivery note: {e}")
            return None
    
    def set_delivery_note_under_picking(self, delivery_note: Dict[str, Any]) -> bool:
        """Step 2: Set delivery note under picking"""
        try:
            # Get CSRF token
            if not self.csrf_token:
                self.get_csrf_token()
            
            # Create a copy of the delivery note and set custom_picked to 1
            doc_data = delivery_note.copy()
            doc_data["custom_picked"] = 1
            
            # URL encode the JSON data
            encoded_doc = urllib.parse.quote(json.dumps(doc_data))
            
            response = self.client.post(
                f"{self.base_url}/api/method/frappe.desk.form.save.savedocs",
                data=f"doc={encoded_doc}&action=Save",
                headers={
                    "accept": "application/json",
                    "accept-language": "en-US,en;q=0.9",
                    "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "origin": self.base_url,
                    "referer": f"{self.base_url}/app/delivery-note/{delivery_note.get('name', '')}",
                    "sec-ch-ua": '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"macOS"',
                    "sec-fetch-dest": "empty",
                    "sec-fetch-mode": "cors",
                    "sec-fetch-site": "same-origin",
                    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
                    "x-frappe-cmd": "",
                    "x-frappe-csrf-token": self.csrf_token or "",
                    "x-requested-with": "XMLHttpRequest",
                    "Authorization": f"token {self.api_key}:{self.api_secret}"
                },
                cookies=self.session_cookies
            )
            
            if response.ok:
                logger.info(f"✅ Set delivery note under picking: {delivery_note.get('name', 'Unknown')}")
                return True
            else:
                logger.error(f"❌ Failed to set under picking: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error setting under picking: {e}")
            return False
    
    def map_picked_quantities(self, delivery_note: Dict[str, Any]) -> bool:
        """Step 3: Map picked quantities to ordered quantities"""
        try:
            # Get CSRF token
            if not self.csrf_token:
                self.get_csrf_token()
            
            # Create a copy of the delivery note
            doc_data = delivery_note.copy()
            
            # Calculate total quantity
            total_qty = 0
            items = doc_data.get("items", [])
            
            # Map quantities for each item
            for item in items:
                item_qty = item.get("qty", 0)
                item["custom_picked_quantity"] = item_qty
                total_qty += item_qty
            
            # Set main document custom_picked_quantity to sum of all item quantities
            doc_data["custom_picked_quantity"] = total_qty
            
            # URL encode the JSON data
            encoded_doc = urllib.parse.quote(json.dumps(doc_data))
            
            response = self.client.post(
                f"{self.base_url}/api/method/frappe.desk.form.save.savedocs",
                data=f"doc={encoded_doc}&action=Save",
                headers={
                    "accept": "application/json",
                    "accept-language": "en-US,en;q=0.9",
                    "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "origin": self.base_url,
                    "referer": f"{self.base_url}/app/delivery-note/{delivery_note.get('name', '')}",
                    "sec-ch-ua": '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"macOS"',
                    "sec-fetch-dest": "empty",
                    "sec-fetch-mode": "cors",
                    "sec-fetch-site": "same-origin",
                    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
                    "x-frappe-cmd": "",
                    "x-frappe-csrf-token": self.csrf_token or "",
                    "x-requested-with": "XMLHttpRequest",
                    "Authorization": f"token {self.api_key}:{self.api_secret}"
                },
                cookies=self.session_cookies
            )
            
            if response.ok:
                logger.info(f"✅ Mapped picked quantities: {total_qty} total for {len(items)} items")
                return True
            else:
                logger.error(f"❌ Failed to map quantities: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error mapping quantities: {e}")
            return False
    
    def on_stop(self):
        """Called when user stops"""
        logger.info(f"🏭 ERP User stopped - processed {self.erp_orders_processed} delivery notes")