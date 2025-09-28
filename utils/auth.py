"""
Authentication utilities for load testing.
"""
from typing import Optional, Dict
import time
from config.settings import settings

class TokenManager:
    """Manages authentication tokens and sessions"""
    
    def __init__(self):
        self.tokens: Dict[str, Dict] = {}
    
    def store_token(self, user_id: str, token: str) -> None:
        """Store a new token with expiry"""
        self.tokens[user_id] = {
            'token': token,
            'expires_at': time.time() + settings.security.TOKEN_EXPIRY
        }
    
    def get_token(self, user_id: str) -> Optional[str]:
        """Get valid token if exists"""
        if user_id not in self.tokens:
            return None
            
        token_data = self.tokens[user_id]
        if time.time() > token_data['expires_at']:
            del self.tokens[user_id]
            return None
            
        return token_data['token']
    
    def clear_token(self, user_id: str) -> None:
        """Remove token for user"""
        if user_id in self.tokens:
            del self.tokens[user_id]

class AuthenticationError(Exception):
    """Custom exception for authentication failures"""
    pass

def get_auth_headers(token: str) -> Dict[str, str]:
    """Generate authentication headers"""
    return {"Authorization": f"Bearer {token}"}

