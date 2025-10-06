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
        self.api_secret = "708e727ac7256ef"
        self.base_url = settings.api.ERP_BASE_URL
        self.csrf_token = None
        
    def on_start(self):
        """Initialize ERP user session"""
        logger.info(f"🏭 ERP User started - will process delivery notes for Saleor orders")
    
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
        
        # Mark order as being processed to prevent reprocessing
        order_coordinator.mark_order_processing(order_id)
        
        # Step 2-3: Atomic operation - Get data and set under picking with retry
        if not self.process_delivery_note_atomic(delivery_note, order_id, max_retries=3):
            # Mark as failed and remove from processing
            order_coordinator.mark_order_failed(order_id)
            return
        
        # Mark order as processed
        order_coordinator.mark_order_processed(order_id)
        self.erp_orders_processed += 1
        
        logger.info(f"✅ Delivery note processed successfully for order: {order_id} | Progress: {self.erp_orders_processed}")
    
    def process_delivery_note_atomic(self, delivery_note: str, order_id: str, max_retries: int = 3) -> bool:
        """Atomic operation: Get data and set under picking with retry logic"""
        
        # Phase 1: Steps 2-3 (Get data + Set under picking) - With retry
        logger.info(f"🔄 Phase 1: Getting data and setting under picking for order: {order_id}")
        
        for attempt in range(max_retries):
            try:
                logger.info(f"🔄 Phase 1 attempt {attempt + 1}/{max_retries} for order: {order_id}")
                
                # Step 1: Get fresh delivery note data
                delivery_note_data = self.get_delivery_note_data(delivery_note)
                if not delivery_note_data:
                    logger.warning(f"⚠️ No delivery note data found for order: {order_id} (attempt {attempt + 1})")
                    if attempt == max_retries - 1:
                        logger.error(f"❌ Failed to get delivery note data after {max_retries} attempts")
                        return False
                    time.sleep(1)  # Wait before retry
                    continue
                
                # Step 2: Set delivery note under picking
                if not self.set_delivery_note_under_picking(delivery_note_data):
                    logger.warning(f"⚠️ Failed to set under picking for order: {order_id} (attempt {attempt + 1})")
                    if attempt == max_retries - 1:
                        logger.error(f"❌ Failed to set under picking after {max_retries} attempts")
                        return False
                    time.sleep(1)  # Wait before retry
                    continue
                
                # Phase 1 successful
                logger.info(f"✅ Phase 1 completed: Under picking set for order: {order_id} (attempt {attempt + 1})")
                break
                
            except Exception as e:
                logger.error(f"❌ Error in Phase 1 for order {order_id} (attempt {attempt + 1}): {e}")
                if attempt == max_retries - 1:
                    logger.error(f"❌ Phase 1 failed after {max_retries} attempts")
                    return False
                time.sleep(1)  # Wait before retry
        else:
            # This runs if the for loop completes without breaking
            logger.error(f"❌ Phase 1 failed after {max_retries} attempts")
            return False
        
        # Phase 2: Steps 4-5 (Get fresh data + Map quantities) - With retry
        logger.info(f"🔄 Phase 2: Mapping quantities for order: {order_id}")
        
        for attempt in range(max_retries):
            try:
                logger.info(f"🔄 Phase 2 attempt {attempt + 1}/{max_retries} for order: {order_id}")
                
                # Step 3: Get fresh data again for quantity mapping
                delivery_note_data = self.get_delivery_note_data(delivery_note)
                if not delivery_note_data:
                    logger.warning(f"⚠️ No delivery note data for mapping for order: {order_id} (attempt {attempt + 1})")
                    if attempt == max_retries - 1:
                        logger.error(f"❌ Failed to get fresh data for mapping after {max_retries} attempts")
                        return False
                    time.sleep(1)  # Wait before retry
                    continue
                
                # Step 4: Map picked quantities
                if not self.map_picked_quantities(delivery_note_data):
                    logger.warning(f"⚠️ Failed to map quantities for order: {order_id} (attempt {attempt + 1})")
                    if attempt == max_retries - 1:
                        logger.error(f"❌ Failed to map quantities after {max_retries} attempts")
                        return False
                    time.sleep(1)  # Wait before retry
                    continue
                
                # Phase 2 successful
                logger.info(f"✅ Phase 2 completed: Quantities mapped for order: {order_id} (attempt {attempt + 1})")
                return True
                
            except Exception as e:
                logger.error(f"❌ Error in Phase 2 for order {order_id} (attempt {attempt + 1}): {e}")
                if attempt == max_retries - 1:
                    logger.error(f"❌ Phase 2 failed after {max_retries} attempts")
                    return False
                time.sleep(1)  # Wait before retry
        
        return False
    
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
                logger.info(f"📋 Retrieved delivery note: {data}")
                if data.get("message"):
                    message = data["message"]
                    status = message.get("status")
                    if status == "success":
                        delivery_note = message.get("delivery_note")
                    else:
                        logger.warning(f"⚠️ No delivery note data in response for order: {saleor_order_id}")
                        return None
                    logger.info(f"📋 Retrieved delivery note: {delivery_note} for order: {saleor_order_id}")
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
        
    def get_delivery_note_data(self, delivery_note: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Step 2: Get full delivery note data from ERP"""
        try:
            if not delivery_note:
                logger.error("❌ No delivery note found")
                return None
            
            
            response = self.client.get(
                f"{self.base_url}/api/resource/Delivery%20Note/{delivery_note}",
                headers={
                    "accept": "application/json",
                    "accept-language": "en-US,en;q=0.9",
                    "content-type": "application/json",
                    "origin": self.base_url,
                    "priority": "u=1, i",
                    "referer": f"{self.base_url}/app/delivery-note/{delivery_note}",
                    "sec-ch-ua": '"Not;A=Brand";v="99", "Google Chrome";v="139", "Chromium";v="139"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"macOS"',
                    "sec-fetch-dest": "empty",
                    "sec-fetch-mode": "cors",
                    "sec-fetch-site": "same-origin",
                    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
                    "x-frappe-csrf-token": "cd72da276bed8ad88c79830c905f1a13a8d924f85800d7d938316d1f",
                    "x-requested-with": "XMLHttpRequest",
                    "Authorization": f"token {self.api_key}:{self.api_secret}"
                }
            )
            
            if response.ok:
                data = response.json()
                if data.get("data"):
                    logger.info(f"📋 Retrieved full delivery note data: {delivery_note}")
                    return data["data"]
                else:
                    logger.warning(f"⚠️ No data found in delivery note response: {delivery_note}")
                    return None
            else:
                logger.error(f"❌ Failed to get delivery note data: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error getting delivery note data: {e}")
            return None
    
    def set_delivery_note_under_picking(self, delivery_note: Dict[str, Any]) -> bool:
        """Step 2: Set delivery note under picking"""
        try:
            # Check if document is already submitted
            docstatus = delivery_note.get("docstatus", 0)
            if docstatus == 1:
                logger.info(f"📋 Document already submitted (docstatus=1), checking if already under picking")
                # Check if already under picking
                if delivery_note.get("custom_picked") == 1:
                    logger.info(f"✅ Document already under picking: {delivery_note.get('name', 'Unknown')}")
                    return True
                else:
                    logger.warning(f"⚠️ Document is submitted but not under picking: {delivery_note.get('name', 'Unknown')}")
                    # For submitted documents, we might need to use a different approach
                    # For now, we'll skip this document
                    return False
            
            # Check if already under picking
            if delivery_note.get("custom_picked") == 1:
                logger.info(f"✅ Document already under picking: {delivery_note.get('name', 'Unknown')}")
                return True
            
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
                }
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
            # Check if document is already submitted
            docstatus = delivery_note.get("docstatus", 0)
            if docstatus == 1:
                logger.info(f"📋 Document already submitted (docstatus=1), checking if quantities already mapped")
                # Check if quantities already mapped
                if delivery_note.get("custom_picked_quantity") and delivery_note.get("custom_picked_quantity") > 0:
                    logger.info(f"✅ Quantities already mapped: {delivery_note.get('name', 'Unknown')}")
                    return True
                else:
                    logger.warning(f"⚠️ Document is submitted but quantities not mapped: {delivery_note.get('name', 'Unknown')}")
                    # For submitted documents, we might need to use a different approach
                    # For now, we'll skip this document
                    return False
            
            # Check if quantities already mapped
            if delivery_note.get("custom_picked_quantity") and delivery_note.get("custom_picked_quantity") > 0:
                logger.info(f"✅ Quantities already mapped: {delivery_note.get('name', 'Unknown')}")
                return True
            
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
            
            doc_data["items"] = items
            # Set main document custom_picked_quantity to sum of all item quantities
            doc_data["custom_picked_quantity"] = total_qty or doc_data.get("total_qty", 0)
            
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
                }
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