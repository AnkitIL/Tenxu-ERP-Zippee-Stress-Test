"""
Configuration settings for Saleor-ERP stress testing.
"""
# Load environment variables from .env file FIRST
from dotenv import load_dotenv
load_dotenv()

from dataclasses import dataclass
from typing import Dict, Any, List
import os

@dataclass
class APIEndpoints:
    SALEOR_BASE_URL: str = os.getenv("SALEOR_BASE_URL", "https://api.txy-saleor.infinitelocus.com")
    ERP_BASE_URL: str = os.getenv("ERP_BASE_URL", "https://txy-erp.infinitelocus.com")
    SALEOR_GRAPHQL_ENDPOINT: str = os.getenv("SALEOR_GRAPHQL_ENDPOINT", "https://api.txy-saleor.infinitelocus.com/graphql/")

@dataclass
class TimingConfig:
    MIN_SLEEP: float = 1.0
    MAX_SLEEP: float = 3.0
    REQUEST_TIMEOUT: int = 30
    ORDER_CREATION_DELAY: float = 10.0  # Delay between order creation and ERP processing

@dataclass
class LoadConfig:
    USER_COUNT: int = int(os.getenv("USER_COUNT", "5"))
    SPAWN_RATE: int = int(os.getenv("SPAWN_RATE", "2"))
    RUN_TIME: str = os.getenv("RUN_TIME", "10m")
    ORDERS_PER_USER: int = int(os.getenv("ORDERS_PER_USER", "3"))
    
    # User distribution settings
    SALEOR_USER_COUNT: int = int(os.getenv("SALEOR_USER_COUNT", "3"))
    ERP_USER_COUNT: int = int(os.getenv("ERP_USER_COUNT", "2"))
    AUTO_DISTRIBUTE: bool = os.getenv("AUTO_DISTRIBUTE", "true").lower() == "true"

@dataclass
class UserConfig:
    USER_CREDENTIALS_FILE: str = os.getenv("USER_CREDENTIALS_FILE", "user_credentials.json")
    GENERATE_CREDENTIALS: bool = os.getenv("GENERATE_CREDENTIALS", "true").lower() == "true"
    CREDENTIALS_COUNT: int = int(os.getenv("CREDENTIALS_COUNT", "100"))

@dataclass
class SecurityConfig:
    MAX_RETRIES: int = 3
    RETRY_DELAY: float = 1.0
    TOKEN_EXPIRY: int = 3600  # seconds

class Settings:
    """Global settings singleton"""
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Settings, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize configuration"""
        self.api = APIEndpoints()
        self.timing = TimingConfig()
        self.load = LoadConfig()
        self.users = UserConfig()
        self.security = SecurityConfig()
        
    def get_user_distribution(self) -> Dict[str, int]:
        """Calculate user distribution based on settings"""
        if self.load.AUTO_DISTRIBUTE:
            # Auto-distribute: 60% Saleor, 40% ERP
            saleor_count = int(self.load.USER_COUNT * 0.6)
            erp_count = self.load.USER_COUNT - saleor_count
        else:
            # Use explicit counts
            saleor_count = self.load.SALEOR_USER_COUNT
            erp_count = self.load.ERP_USER_COUNT
            
            # Validate that they don't exceed total
            total_explicit = saleor_count + erp_count
            if total_explicit > self.load.USER_COUNT:
                # Scale down proportionally
                scale_factor = self.load.USER_COUNT / total_explicit
                saleor_count = int(saleor_count * scale_factor)
                erp_count = self.load.USER_COUNT - saleor_count
        
        return {
            "saleor_users": saleor_count,
            "erp_users": erp_count,
            "total_users": saleor_count + erp_count
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert settings to dictionary"""
        return {
            "api": self.api.__dict__,
            "timing": self.timing.__dict__,
            "load": self.load.__dict__,
            "users": self.users.__dict__,
            "security": self.security.__dict__,
            "user_distribution": self.get_user_distribution()
        }

# Global settings instance
settings = Settings()