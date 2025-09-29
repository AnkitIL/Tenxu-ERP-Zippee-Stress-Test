"""
Main Locust file for Saleor stress testing.
Runs Saleor user flows with order management.
"""
import os
import logging
from locust import HttpUser, task, between, events
from config.settings import settings
from utils.user_manager import user_manager
from utils.order_coordinator import order_coordinator
from users.saleor_user import SaleorUser
from users.erp_user import ERPUser

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("locust")

# Initialize user credentials if needed
if settings.users.GENERATE_CREDENTIALS:
    logger.info("Generating user credentials...")
    user_manager.generate_user_credentials(settings.users.CREDENTIALS_COUNT)
    logger.info(f"Generated {user_manager.get_user_count()} user credentials")
    
    # Register all users before test starts
    logger.info("Registering all users...")
    SaleorUser.register_all_users()
    logger.info("User registration completed")

# Event handlers for monitoring
@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Called when the test starts"""
    logger.info("🚀 Starting Saleor-ERP stress test")
    logger.info(f"📊 Configuration: {settings.to_dict()}")
    logger.info(f"📋 Order Limits: Each user can create up to {settings.load.ORDERS_PER_USER} orders")
    logger.info(f"👥 Total Users: {settings.load.USER_COUNT} users will be spawned")
    logger.info(f"🏭 ERP Users: Will process delivery notes for created orders")
    logger.info(f"⏱️  Test Duration: {settings.load.RUN_TIME}")
    
    # Clear previous order data
    order_coordinator.clear_orders()

@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Called when the test stops"""
    logger.info("Stopping Saleor-ERP stress test")
    
    # Log final statistics
    stats = order_coordinator.get_order_statistics()
    logger.info(f"Final order statistics: {stats}")

@events.request.add_listener
def on_request(request_type, name, response_time, response_length, response, context, exception, **kwargs):
    """Called for each request"""
    if exception:
        logger.error(f"Request failed: {name} - {exception}")
    else:
        logger.debug(f"Request completed: {name} - {response_time}ms")

# Export both SaleorUser and ERPUser for Locust
# Both classes are imported from their respective modules