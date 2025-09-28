"""
User management utilities for Saleor-ERP stress testing.
Handles user credential generation, storage, and retrieval.
"""
import json
import random
import string
from typing import Dict, List, Optional
from faker import Faker
import os
from config.settings import settings

fake = Faker()

class UserManager:
    """Manages user credentials and data for testing"""
    
    def __init__(self):
        self.credentials_file = settings.users.USER_CREDENTIALS_FILE
        self.credentials: Dict[str, Dict] = {}
        self.load_credentials()
    
    def load_credentials(self):
        """Load existing credentials from file"""
        if os.path.exists(self.credentials_file):
            try:
                with open(self.credentials_file, 'r') as f:
                    self.credentials = json.load(f)
            except (json.JSONDecodeError, FileNotFoundError):
                self.credentials = {}
        else:
            self.credentials = {}
    
    def save_credentials(self):
        """Save credentials to file"""
        with open(self.credentials_file, 'w') as f:
            json.dump(self.credentials, f, indent=2)
    
    def generate_user_credentials(self, count: int = None) -> List[Dict]:
        """Generate new user credentials with tenxyou.com email format"""
        if count is None:
            count = settings.users.CREDENTIALS_COUNT
        
        new_credentials = []
        
        for i in range(count):
            # Generate email in format: (1000000 + i)@tenxyou.com
            email_number = 1000000 + i
            email = f"{email_number}@tenxyou.com"
            
            # Password is same as email
            password = email
            
            # Generate user data
            user_data = {
                "email": email,
                "password": password,
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "phone": fake.phone_number(),
                "address": {
                    "street": fake.street_address(),
                    "street2": fake.secondary_address(),
                    "city": fake.city(),
                    "postal_code": fake.postcode(),
                    "country": "IN",  # India for the API
                    "state": fake.state(),
                    "company": fake.company()
                }
            }
            
            # Store in credentials dict
            user_id = f"user_{i}"
            self.credentials[user_id] = user_data
            new_credentials.append(user_data)
        
        # Save to file
        self.save_credentials()
        return new_credentials
    
    def _generate_password(self, length: int = 12) -> str:
        """Generate a secure password"""
        characters = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(random.choice(characters) for _ in range(length))
    
    def get_user_credentials(self, user_id: str) -> Optional[Dict]:
        """Get credentials for a specific user"""
        return self.credentials.get(user_id)
    
    def get_all_credentials(self) -> Dict[str, Dict]:
        """Get all stored credentials"""
        return self.credentials
    
    def get_random_credentials(self) -> Optional[Dict]:
        """Get random user credentials"""
        if not self.credentials:
            return None
        return random.choice(list(self.credentials.values()))
    
    def get_user_count(self) -> int:
        """Get total number of stored users"""
        return len(self.credentials)
    
    def clear_credentials(self):
        """Clear all stored credentials"""
        self.credentials = {}
        if os.path.exists(self.credentials_file):
            os.remove(self.credentials_file)

# Global user manager instance
user_manager = UserManager()
