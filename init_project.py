#!/usr/bin/env python3
"""
Initialize the Saleor-ERP stress testing project.
Generates user credentials and sets up the testing environment.
"""
import os
import sys
from utils.user_manager import user_manager
from config.settings import settings

def main():
    """Initialize the project"""
    print("🚀 Initializing Saleor-ERP Stress Testing Project")
    print("=" * 50)
    
    # Generate user credentials
    print(f"📝 Generating {settings.users.CREDENTIALS_COUNT} user credentials...")
    user_manager.generate_user_credentials(settings.users.CREDENTIALS_COUNT)
    print(f"✅ Generated {user_manager.get_user_count()} user credentials")
    
    # Show sample credentials
    sample_user = user_manager.get_user_credentials("user_0")
    if sample_user:
        print(f"   Sample user: {sample_user['email']}")
        print(f"   Password: {sample_user['password']}")
        print(f"   Name: {sample_user['first_name']} {sample_user['last_name']}")
    
    # Register all users
    print("\n📝 Registering all users...")
    from users.saleor_user import SaleorUser
    SaleorUser.register_all_users()
    print("✅ All users registered successfully")
    
    # Display configuration
    print("\n📋 Configuration:")
    print(f"   • User Count: {settings.load.USER_COUNT}")
    print(f"   • Spawn Rate: {settings.load.SPAWN_RATE}")
    print(f"   • Run Time: {settings.load.RUN_TIME}")
    print(f"   • Orders per User: {settings.load.ORDERS_PER_USER}")
    print(f"   • Saleor URL: {settings.api.SALEOR_BASE_URL}")
    print(f"   • ERP URL: {settings.api.ERP_BASE_URL}")
    
    # Check if credentials file exists
    if os.path.exists(settings.users.USER_CREDENTIALS_FILE):
        print(f"\n📁 User credentials saved to: {settings.users.USER_CREDENTIALS_FILE}")
    
    print("\n🎯 Ready to run stress tests!")
    print("\nTo start testing, run:")
    print("   locust -f locustfile.py")
    print("\nFor custom configuration:")
    print("   locust -f locustfile.py --users 100 --spawn-rate 10 --run-time 30m")

if __name__ == "__main__":
    main()
