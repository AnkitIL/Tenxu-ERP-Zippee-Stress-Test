"""
Saleor user simulation for stress testing.
Handles user registration, login, address management, cart operations, and order creation.
"""
import time
import random
import json
import threading
from locust import HttpUser, task, between
from faker import Faker
import logging
from utils.user_manager import user_manager
from utils.order_coordinator import order_coordinator
from utils.constants import CONTENT_TYPE_JSON, AUTHORIZATION_HEADER, BEARER_TOKEN_PREFIX
from config.settings import settings

logger = logging.getLogger("locust")
fake = Faker()

# Global user counter for sequential user assignment
_user_counter = 0
_user_counter_lock = threading.Lock()

# Constants for predefined data
SOUTH_WEST_DELHI = "South West Delhi"

class SaleorUser(HttpUser):
    """Simulates Saleor user behavior"""
    
    wait_time = between(settings.timing.MIN_SLEEP, settings.timing.MAX_SLEEP)
    
    # GraphQL mutations
    REGISTER_MUTATION = """
    mutation AccountRegister($input: AccountRegisterInput!) {
        accountRegister(input: $input) {
            accountErrors {
                field
                message
                code
                __typename
            }
            user {
                id
                email
                __typename
            }
            __typename
        }
    }
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user_credentials = None
        self.auth_token = None
        self.refresh_token = None
        self.user_id = None
        self.user_email = None
        self.address_id = None
        self.cart_id = None
        self.checkout_total = None
        self.orders_created = 0
        self.token_expiry_time = None
        
        # Predefined data for testing
        self.predefined_variants = [
            "UHJvZHVjdFZhcmlhbnQ6Nzcw",
            "UHJvZHVjdFZhcmlhbnQ6Nzcx",
            "UHJvZHVjdFZhcmlhbnQ6Nzcy",
            "UHJvZHVjdFZhcmlhbnQ6Nzcz"
        ]
        
        self.predefined_addresses = [
            {
                "firstName": "Priya",
                "lastName": "Sharma",
                "streetAddress1": "Plot No. 45, Okhla Industrial Estate",
                "streetAddress2": "Phase I",
                "city": "DELHI",
                "postalCode": "110020",
                "phone": "+919876543210",
                "country": "IN",
                "countryArea": "Delhi"
            },
            {
                "firstName": "Priya",
                "lastName": "Sharma",
                "streetAddress1": "A-12, Chanakya Puri",
                "streetAddress2": "Diplomatic Enclave",
                "city": "DELHI",
                "postalCode": "110021",
                "phone": "+919876543211",
                "country": "IN",
                "countryArea": "Delhi"
            },
            {
                "firstName": "Priya",
                "lastName": "Sharma",
                "streetAddress1": "B-78, Kidwai Nagar West",
                "streetAddress2": "Block C",
                "city": "DELHI",
                "postalCode": "110023",
                "phone": "+919876543212",
                "country": "IN",
                "countryArea": "Delhi"
            },
            {
                "firstName": "Priya",
                "lastName": "Sharma",
                "streetAddress1": "Flat No. 203, Sector-6",
                "streetAddress2": "Dwarka",
                "city": "DELHI",
                "postalCode": "110075",
                "phone": "+919876543213",
                "country": "IN",
                "countryArea": "Delhi"
            },
            {
                "firstName": "Priya",
                "lastName": "Sharma",
                "streetAddress1": "House No. 456, Raj Nagar Extension",
                "streetAddress2": "Part II",
                "city": "DELHI",
                "postalCode": "110077",
                "phone": "+919876543214",
                "country": "IN",
                "countryArea": "Delhi"
            },
            {
                "firstName": "Priya",
                "lastName": "Sharma",
                "streetAddress1": "D-315, Sushant Lok Phase I",
                "streetAddress2": "Sector 43",
                "city": "GURUGRAM",
                "postalCode": "122002",
                "phone": "+919876543215",
                "country": "IN",
                "countryArea": "Haryana"
            },
            {
                "firstName": "Priya",
                "lastName": "Sharma",
                "streetAddress1": "Post Office Road",
                "streetAddress2": "Sector 3, R.K. Puram",
                "city": "DELHI",
                "postalCode": "110022",
                "phone": "+919876543216",
                "country": "IN",
                "countryArea": "Delhi"
            }
        ]
        
        self.shipping_method_id = "U2hpcHBpbmdNZXRob2Q6MjE="  # Predefined shipping method
    
    def on_start(self):
        """Initialize user session"""
        # Get next user index sequentially
        global _user_counter, _user_counter_lock
        with _user_counter_lock:
            self.user_index = _user_counter
            _user_counter += 1
        
        # Get user credentials based on user index
        self.user_credentials = user_manager.get_user_credentials(f"user_{self.user_index}")
        
        if not self.user_credentials:
            logger.error(f"No user credentials available for user_{self.user_index}")
            return
        
        # Skip registration since all users are pre-registered
        # Just login the user
        self.login_user()
    
    @task(weight=10)
    def complete_saleor_flow(self):
        """Complete Saleor user flow: register -> login -> add address -> add to cart -> create order"""
        # Check if user has reached maximum orders first
        if self.orders_created >= settings.load.ORDERS_PER_USER:
            logger.info(f"🚫 MAX ORDERS REACHED: User {self.user_email} has completed {self.orders_created}/{settings.load.ORDERS_PER_USER} orders - skipping flow")
            return
        
        # Ensure we have a valid token
        self.ensure_valid_token()
        
        if not self.auth_token:
            logger.warning("User not authenticated, skipping flow")
            return
        
        # Add address if not exists
        if not self.address_id:
            self.add_address()
        
        # Add items to cart
        self.add_to_cart()
        
        # Create order
        order_id = self.create_order()
        if order_id:
            self.orders_created += 1
            if self.orders_created >= settings.load.ORDERS_PER_USER:
                logger.info(f"🎯 FINAL ORDER COMPLETED: {order_id} for user {self.user_id} | {self.user_email} | User has reached maximum orders ({self.orders_created}/{settings.load.ORDERS_PER_USER})")
            else:
                logger.info(f"✅ ORDER CREATED: {order_id} for user {self.user_id} | {self.user_email} | Progress: {self.orders_created}/{settings.load.ORDERS_PER_USER}")
    
    def get_saleor_headers(self, operation_name: str = None):
        """Get standard headers for Saleor GraphQL requests"""
        headers = {
            "Content-Type": CONTENT_TYPE_JSON,
            "authorization": "Q6hcaBLUjdasy3QDOCteB6jXbrtk6R",
            "Referer": "https://tenxyou.infinitelocus.com/",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
            "accept": "*/*",
            "sec-ch-ua": '"Chromium";v="140", "Not=A?Brand";v="24", "Google Chrome";v="140"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"'
        }
        return headers
    
    def register_user(self):
        """Register a new user using GraphQL mutation"""
        mutation = """
        mutation AccountRegister($input: AccountRegisterInput!) {
            accountRegister(input: $input) {
                accountErrors {
                    field
                    message
                    code
                    __typename
                }
                user {
                    id
                    email
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "input": {
                "email": self.user_credentials["email"],
                "password": self.user_credentials["password"],
                "redirectUrl": "https://preprod-ecomm.tenxyou.com",
                "channel": "txy"
            }
        }
        
        headers = self.get_saleor_headers()
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "AccountRegister",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            account_register = data.get("data", {}).get("accountRegister", {})
            if account_register.get("user"):
                logger.info(f"User registered: {self.user_credentials['email']}")
            else:
                errors = account_register.get("accountErrors", [])
                logger.warning(f"Registration failed: {errors}")
        else:
            logger.error(f"Registration request failed: {response.status_code}")
    
    def login_user(self):
        """Login user using GraphQL mutation"""
        mutation = """
        mutation TokenCreate($email: String!, $password: String!) {
            tokenCreate(email: $email, password: $password) {
                token
                refreshToken
                user {
                    id
                    email
                    firstName
                    lastName
                    __typename
                }
                accountErrors {
                    field
                    message
                    code
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "email": self.user_credentials["email"],
            "password": self.user_credentials["password"]
        }
        
        headers = self.get_saleor_headers()
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "TokenCreate",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            token_data = data.get("data", {}).get("tokenCreate", {})
            if token_data.get("token"):
                self.auth_token = token_data["token"]
                self.refresh_token = token_data.get("refreshToken")
                self.user_id = token_data["user"]["id"]
                self.user_email = token_data["user"]["email"]
                # Set token expiry time (5 minutes from now)
                import time
                self.token_expiry_time = time.time() + 300  # 5 minutes
                logger.info(f"User logged in: {self.user_credentials['email']}")
            else:
                errors = token_data.get("accountErrors", [])
                logger.warning(f"Login failed: {errors}")
        else:
            logger.error(f"Login request failed: {response.status_code}")
    
    def refresh_auth_token(self):
        """Refresh authentication token using refresh token"""
        if not self.refresh_token:
            logger.warning("No refresh token available")
            return False
        
        mutation = """
        mutation TokenRefresh($refreshToken: String!) {
            tokenRefresh(refreshToken: $refreshToken) {
                token
                refreshToken
                user {
                    id
                    email
                    __typename
                }
                accountErrors {
                    field
                    message
                    code
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "refreshToken": self.refresh_token
        }
        
        headers = self.get_saleor_headers()
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "TokenRefresh",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            token_data = data.get("data", {}).get("tokenRefresh", {})
            if token_data.get("token"):
                self.auth_token = token_data["token"]
                self.refresh_token = token_data.get("refreshToken")
                # Set new token expiry time (5 minutes from now)
                import time
                self.token_expiry_time = time.time() + 300  # 5 minutes
                logger.info("Token refreshed successfully")
                return True
            else:
                errors = token_data.get("accountErrors", [])
                logger.warning(f"Token refresh failed: {errors}")
        else:
            logger.error(f"Token refresh request failed: {response.status_code}")
        
        return False
    
    def ensure_valid_token(self):
        """Ensure we have a valid authentication token"""
        import time
        if not self.auth_token or (self.token_expiry_time and time.time() >= self.token_expiry_time):
            logger.info("Token expired or missing, attempting refresh")
            if not self.refresh_auth_token():
                # If refresh fails, try to login again
                logger.info("Token refresh failed, attempting re-login")
                self.login_user()
    
    def add_address(self):
        """Add address using GraphQL mutation - Complete flow: create, set as shipping, set as billing"""
        # Ensure we have a valid token
        self.ensure_valid_token()
        
        # Step 1: Create Address
        address_id = self.create_address()
        if not address_id:
            logger.error("Failed to create address")
            return
        
        # Step 2: Set as Shipping Address
        if not self.set_default_shipping_address(address_id):
            logger.warning("Failed to set address as shipping address")
        
        # Step 3: Set as Billing Address
        if not self.set_default_billing_address(address_id):
            logger.warning("Failed to set address as billing address")
        
        self.address_id = address_id
        logger.info(f"Address setup completed for user {self.user_id} | {self.user_email}")
    
    def create_address(self):
        """Create a new address"""
        mutation = """
        mutation CreateMyAddress($input: AddressInput!, $type: AddressTypeEnum) {
            accountAddressCreate(input: $input, type: $type) {
                address {
                    id
                    __typename
                }
                user {
                    id
                    addresses {
                        id
                        firstName
                        lastName
                        companyName
                        streetAddress1
                        streetAddress2
                        city
                        postalCode
                        phone
                        __typename
                    }
                    defaultShippingAddress {
                        id
                        __typename
                    }
                    defaultBillingAddress {
                        id
                        __typename
                    }
                    __typename
                }
                errors {
                    field
                    code
                    message
                    __typename
                }
                accountErrors {
                    field
                    code
                    message
                    __typename
                }
                __typename
            }
        }
        """
        
        # Select a random predefined address instead of using generated address
        selected_address = random.choice(self.predefined_addresses)
        variables = {
            "input": {
                "firstName": selected_address["firstName"],
                "lastName": selected_address["lastName"],
                "streetAddress1": selected_address["streetAddress1"],
                "streetAddress2": selected_address.get("streetAddress2", ""),
                "companyName": selected_address.get("companyName", ""),
                "city": selected_address["city"],
                "postalCode": selected_address["postalCode"],
                "country": selected_address["country"],
                "countryArea": selected_address.get("countryArea", "Delhi"),
                "phone": selected_address["phone"]
            },
            "type": "SHIPPING"
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "CreateMyAddress",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            address_result = data.get("data", {}).get("accountAddressCreate", {})
            if address_result.get("address"):
                address_id = address_result["address"]["id"]
                logger.info(f"Address created with ID: {address_id} | {self.user_email}")
                return address_id
            else:
                errors = address_result.get("accountErrors", [])
                logger.warning(f"Address creation failed: {errors}")
        else:
            logger.error(f"Address creation request failed: {response.status_code}")
        
        return None
    
    def set_default_shipping_address(self, address_id):
        """Set address as default shipping address"""
        mutation = """
        mutation SetDefaultAddress($id: ID!, $type: AddressTypeEnum!) {
            accountSetDefaultAddress(id: $id, type: $type) {
                user {
                    id
                    defaultShippingAddress {
                        id
                        __typename
                    }
                    defaultBillingAddress {
                        id
                        __typename
                    }
                    __typename
                }
                errors {
                    field
                    message
                    code
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "id": address_id,
            "type": "SHIPPING"
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "SetDefaultAddress",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            result = data.get("data", {}).get("accountSetDefaultAddress", {})
            if result.get("user"):
                logger.info(f"Address {address_id} set as default shipping address")
                return True
            else:
                errors = result.get("errors", [])
                logger.warning(f"Failed to set shipping address: {errors}")
        else:
            logger.error(f"Set shipping address request failed: {response.status_code}")
        
        return False
    
    def set_default_billing_address(self, address_id):
        """Set address as default billing address"""
        mutation = """
        mutation SetDefaultAddress($id: ID!, $type: AddressTypeEnum!) {
            accountSetDefaultAddress(id: $id, type: $type) {
                user {
                    id
                    defaultShippingAddress {
                        id
                        __typename
                    }
                    defaultBillingAddress {
                        id
                        __typename
                    }
                    __typename
                }
                errors {
                    field
                    message
                    code
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "id": address_id,
            "type": "BILLING"
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "SetDefaultAddress",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            result = data.get("data", {}).get("accountSetDefaultAddress", {})
            if result.get("user"):
                logger.info(f"Address {address_id} set as default billing address")
                return True
            else:
                errors = result.get("errors", [])
                logger.warning(f"Failed to set billing address: {errors}")
        else:
            logger.error(f"Set billing address request failed: {response.status_code}")
        
        return False
    
    def add_to_cart(self):
        """Create checkout with predefined products"""
        # Check if user has reached maximum orders first
        if self.orders_created >= settings.load.ORDERS_PER_USER:
            logger.info(f"🚫 MAX ORDERS REACHED: User {self.user_email} has completed {self.orders_created}/{settings.load.ORDERS_PER_USER} orders - skipping checkout creation")
            return False
        
        # Ensure we have a valid token
        self.ensure_valid_token()
        
        # Select random variants and quantities
        selected_variants = random.sample(self.predefined_variants, random.randint(1, 3))
        lines = []
        for variant_id in selected_variants:
            lines.append({
                "variantId": variant_id,
                "quantity": random.randint(1, 3)
            })
        
        mutation = """
        mutation CheckoutCreate($email: String!, $channel: String!, $lines: [CheckoutLineInput!]!) {
            checkoutCreate(input: {email: $email, channel: $channel, lines: $lines}) {
                checkout {
                    id
                    token
                    totalPrice {
                        gross {
                            amount
                            currency
                            __typename
                        }
                        net {
                            amount
                            currency
                            __typename
                        }
                        __typename
                    }
                    subtotalPrice {
                        gross {
                            amount
                            currency
                            __typename
                        }
                        __typename
                    }
                    lines {
                        id
                        quantity
                        variant {
                            id
                            name
                            __typename
                        }
                        metadata {
                            key
                            value
                            __typename
                        }
                        __typename
                    }
                    __typename
                }
                errors {
                    field
                    message
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "email": self.user_credentials["email"],
            "channel": "txy",
            "lines": lines
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "CheckoutCreate",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            checkout_data = data.get("data", {}).get("checkoutCreate", {})
            if checkout_data.get("checkout"):
                self.cart_id = checkout_data["checkout"]["id"]
                # Store checkout total for payment
                total_price = checkout_data["checkout"].get("totalPrice", {})
                self.checkout_total = total_price.get("gross", {}).get("amount")
                logger.info(f"Checkout created with ID: {self.cart_id} | Total: {self.checkout_total} | {self.user_email}")
                return True
            else:
                errors = checkout_data.get("errors", [])
                logger.warning(f"Checkout creation failed: {errors}")
        else:
            logger.error(f"Checkout creation request failed: {response.status_code}")
        
        return False
    
    
    def create_order(self):
        """Complete 6-step checkout process to create order"""
        # Check if user has reached maximum orders first
        if self.orders_created >= settings.load.ORDERS_PER_USER:
            logger.info(f"🚫 MAX ORDERS REACHED: User {self.user_email} has completed {self.orders_created}/{settings.load.ORDERS_PER_USER} orders - skipping order creation")
            return None
        
        # Ensure we have a valid token
        self.ensure_valid_token()
        
        if not self.cart_id:
            logger.warning("No checkout available for order creation")
            return None
        
        # Step 1: Update Shipping Address
        if not self.update_checkout_shipping_address():
            logger.error("Failed to update shipping address")
            return None
        
        # Step 2: Update Billing Address  
        if not self.update_checkout_billing_address():
            logger.error("Failed to update billing address")
            return None
        
        # Step 3: Update Shipping Method
        if not self.update_checkout_shipping_method():
            logger.error("Failed to update shipping method")
            return None
        
        # Step 4: Create Payment
        if not self.create_checkout_payment():
            logger.error("Failed to create payment")
            return None
        
        # Step 5: Complete Checkout
        order_id = self.complete_checkout()
        if order_id:
            logger.info(f"Order created successfully: {order_id} | {self.user_email}")
            return order_id
        else:
            logger.error("Failed to complete checkout")
            return None
    
    def update_checkout_shipping_address(self):
        """Step 1: Update shipping address on checkout"""
        # Select random predefined address
        selected_address = random.choice(self.predefined_addresses)
        
        mutation = """
        mutation CheckoutShippingAddressUpdate($checkoutId: ID!, $shippingAddress: AddressInput!) {
            checkoutShippingAddressUpdate(
                checkoutId: $checkoutId
                shippingAddress: $shippingAddress
            ) {
                checkout {
                    id
                    __typename
                }
                errors {
                    field
                    message
                    __typename
                }
                __typename
            }
        }
        """
        
        # Format address for checkout
        formatted_address = {
            "firstName": selected_address["firstName"],
            "lastName": selected_address["lastName"],
            "streetAddress1": selected_address["streetAddress1"],
            "streetAddress2": selected_address.get("streetAddress2", ""),
            "companyName": selected_address.get("companyName", ""),
            "city": selected_address["city"],
            "postalCode": selected_address["postalCode"],
            "country": selected_address["country"],
            "countryArea": selected_address.get("countryArea", "Delhi"),
            "phone": selected_address["phone"]
        }
        
        variables = {
            "checkoutId": self.cart_id,
            "shippingAddress": formatted_address
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "CheckoutShippingAddressUpdate",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            result = data.get("data", {}).get("checkoutShippingAddressUpdate", {})
            if result.get("checkout"):
                logger.info("Shipping address updated successfully")
                return True
            else:
                errors = result.get("errors", [])
                logger.warning(f"Failed to update shipping address: {errors}")
        else:
            logger.error(f"Shipping address update failed: {response.status_code}")
        
        return False
    
    def update_checkout_billing_address(self):
        """Step 2: Update billing address on checkout"""
        # Use the same address as shipping (common practice)
        selected_address = random.choice(self.predefined_addresses)
        
        mutation = """
        mutation CheckoutBillingAddressUpdate($checkoutId: ID!, $billingAddress: AddressInput!) {
            checkoutBillingAddressUpdate(
                checkoutId: $checkoutId
                billingAddress: $billingAddress
            ) {
                checkout {
                    id
                    __typename
                }
                errors {
                    field
                    message
                    __typename
                }
                __typename
            }
        }
        """
        
        # Format address for checkout
        formatted_address = {
            "firstName": selected_address["firstName"],
            "lastName": selected_address["lastName"],
            "streetAddress1": selected_address["streetAddress1"],
            "streetAddress2": selected_address.get("streetAddress2", ""),
            "companyName": selected_address.get("companyName", ""),
            "city": selected_address["city"],
            "postalCode": selected_address["postalCode"],
            "country": selected_address["country"],
            "countryArea": selected_address.get("countryArea", "Delhi"),
            "phone": selected_address["phone"]
        }
        
        variables = {
            "checkoutId": self.cart_id,
            "billingAddress": formatted_address
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "CheckoutBillingAddressUpdate",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            result = data.get("data", {}).get("checkoutBillingAddressUpdate", {})
            if result.get("checkout"):
                logger.info("Billing address updated successfully")
                return True
            else:
                errors = result.get("errors", [])
                logger.warning(f"Failed to update billing address: {errors}")
        else:
            logger.error(f"Billing address update failed: {response.status_code}")
        
        return False
    
    def update_checkout_shipping_method(self):
        """Step 3: Update shipping method on checkout"""
        mutation = """
        mutation CheckoutShippingMethodUpdate($checkoutId: ID!, $shippingMethodId: ID!) {
            checkoutShippingMethodUpdate(
                checkoutId: $checkoutId
                shippingMethodId: $shippingMethodId
            ) {
                checkout {
                    id
                    shippingMethod {
                        id
                        name
                        __typename
                    }
                    __typename
                }
                errors {
                    field
                    message
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "checkoutId": self.cart_id,
            "shippingMethodId": self.shipping_method_id
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "CheckoutShippingMethodUpdate",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            result = data.get("data", {}).get("checkoutShippingMethodUpdate", {})
            if result.get("checkout"):
                logger.info("Shipping method updated successfully")
                return True
            else:
                errors = result.get("errors", [])
                logger.warning(f"Failed to update shipping method: {errors}")
        else:
            logger.error(f"Shipping method update failed: {response.status_code}")
        
        return False
    
    def create_checkout_payment(self):
        """Step 4: Create payment for checkout (COD)"""
        mutation = """
        mutation CheckoutPaymentCreate($checkoutId: ID!, $input: PaymentInput!) {
            checkoutPaymentCreate(checkoutId: $checkoutId, input: $input) {
                checkout {
                    id
                    totalPrice {
                        gross {
                            amount
                            currency
                            __typename
                        }
                        __typename
                    }
                    availablePaymentGateways {
                        id
                        name
                        __typename
                    }
                    __typename
                }
                payment {
                    id
                    gateway
                    chargeStatus
                    __typename
                }
                errors {
                    field
                    message
                    code
                    __typename
                }
                __typename
            }
        }
        """
        
        # Use actual checkout total for payment
        if not self.checkout_total:
            logger.error("Checkout total not available for payment")
            return False
        amount = self.checkout_total
        
        variables = {
            "checkoutId": self.cart_id,
            "input": {
                "gateway": "mirumee.payments.dummy",
                "token": "not-applicable-for-cod",
                "amount": amount,
                "metadata": [
                    {"key": "payment_method", "value": "COD"}
                ]
            }
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "CheckoutPaymentCreate",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            result = data.get("data", {}).get("checkoutPaymentCreate", {})
            if result.get("payment"):
                logger.info(f"Payment created successfully | {self.user_email}")
                return True
            else:
                errors = result.get("errors", [])
                logger.warning(f"Failed to create payment: {errors} | {self.user_email}")
        else:
            logger.error(f"Payment creation failed: {response.status_code}")
        
        return False
    
    def complete_checkout(self):
        """Step 5: Complete checkout and create order"""
        mutation = """
        mutation CompleteCheckout($checkoutId: ID!, $metadata: [MetadataInput!]!) {
            checkoutComplete(
                checkoutId: $checkoutId
                storeSource: true
                metadata: $metadata
            ) {
                order {
                    id
                    number
                    status
                    lines {
                        id
                        quantity
                        variant {
                            id
                            name
                            __typename
                        }
                        __typename
                    }
                    metadata {
                        key
                        value
                        __typename
                    }
                    __typename
                }
                errors {
                    field
                    message
                    __typename
                }
                __typename
            }
        }
        """
        
        variables = {
            "checkoutId": self.cart_id,
            "metadata": [
                {"key": "payment_method", "value": "COD"},
                {"key": "orderTryAndBuysIds", "value": "[]"}
            ]
        }
        
        headers = self.get_saleor_headers()
        headers["authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.post(
            settings.api.SALEOR_GRAPHQL_ENDPOINT,
            json={
                "operationName": "CompleteCheckout",
                "query": mutation,
                "variables": variables
            },
            headers=headers
        )
        
        if response.ok:
            data = response.json()
            result = data.get("data", {}).get("checkoutComplete", {})
            if result.get("order"):
                order_id = result["order"]["id"]
                order_number = result["order"]["number"]
                
                # Store order for ERP processing
                order_coordinator.store_order(order_id, {
                    "order_number": order_number,
                    "user_id": self.user_id,
                    "user_email": self.user_credentials["email"],
                    "created_by": "saleor_user",
                    "status": result["order"]["status"]
                })
                
                logger.info(f"Order completed: {order_id} (Number: {order_number})")
                return order_id
            else:
                errors = result.get("errors", [])
                logger.warning(f"Checkout completion failed: {errors}")
        else:
            logger.error(f"Checkout completion failed: {response.status_code}")
        
        return None
    
    @classmethod
    def register_all_users(cls):
        """Register all users before test starts"""
        logger.info("Starting bulk user registration...")
        
        # Get all user credentials
        all_credentials = user_manager.get_all_credentials()
        if not all_credentials:
            logger.error("No user credentials available for registration")
            return False
        
        registered_count = 0
        failed_count = 0
        
        for user_id, credentials in all_credentials.items():
            try:
                # Register user without creating a full user instance
                success = cls._register_single_user(credentials)
                if success:
                    registered_count += 1
                    logger.info(f"Registered user: {credentials['email']}")
                else:
                    failed_count += 1
                    logger.warning(f"Failed to register user: {credentials['email']}")
                
                # Small delay between registrations
                import time
                time.sleep(0.1)
                
            except Exception as e:
                failed_count += 1
                logger.error(f"Error registering user {credentials['email']}: {str(e)}")
        
        logger.info(f"Bulk registration completed: {registered_count} successful, {failed_count} failed")
        return registered_count > 0
    
    @classmethod
    def _register_single_user(cls, credentials):
        """Register a single user without creating a full user instance"""
        import requests
        
        # Prepare registration data
        registration_data = {
            "email": credentials["email"],
            "password": credentials["password"],
            "firstName": credentials["first_name"],
            "lastName": credentials["last_name"]
        }
        
        try:
            # Make registration request directly
            response = requests.post(
                settings.api.SALEOR_GRAPHQL_ENDPOINT,
                json={
                    "query": cls.REGISTER_MUTATION,
                    "variables": {"input": registration_data}
                },
                headers={"Content-Type": "application/json"},
                timeout=settings.timing.REQUEST_TIMEOUT
            )
            
            if response.status_code == 200:
                result = response.json()
                if "errors" in result:
                    logger.error(f"Registration failed: {result['errors']}")
                    return False
                return True
            else:
                logger.error(f"Registration failed with status {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Registration request failed: {e}")
            return False
