"""
Base user classes for load testing.
"""
from locust import HttpUser, between
from typing import Optional, Dict, Any
import random
import time

from config.settings import settings
from utils.auth import TokenManager, get_auth_headers
from utils.metrics import metrics_collector

class BaseUser(HttpUser):
    """Base user class with common functionality"""
    
    abstract = True  # Locust won't create instances of this class
    wait_time = between(settings.timing.MIN_SLEEP, settings.timing.MAX_SLEEP)
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.token_manager = TokenManager()
        self.user_id: Optional[str] = None
        self.auth_token: Optional[str] = None
    
    def safe_request(self, method: str, url: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Make a safe HTTP request with retries"""
        for attempt in range(settings.security.MAX_RETRIES):
            try:
                response = getattr(self.client, method)(
                    url,
                    timeout=settings.timing.REQUEST_TIMEOUT,
                    **kwargs
                )
                response.raise_for_status()
                return response.json()
            except Exception as e:
                if attempt == settings.security.MAX_RETRIES - 1:
                    self.environment.runner.quit()
                    return None
                time.sleep(settings.security.RETRY_DELAY * (attempt + 1))
        return None
    
    def random_sleep(self, min_time: float = None, max_time: float = None):
        """Sleep for a random duration"""
        min_time = min_time or settings.timing.MIN_SLEEP
        max_time = max_time or settings.timing.MAX_SLEEP
        time.sleep(random.uniform(min_time, max_time))
    
    def get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers"""
        if not self.auth_token:
            return {}
        return get_auth_headers(self.auth_token)

