# auth.py
import pyotp
import qrcode
from io import BytesIO
import base64

class TwoFactorAuth:
    def __init__(self):
        self.totp_secrets = {}
    
    def generate_secret(self, user_id: str) -> str:
        secret = pyotp.random_base32()
        self.totp_secrets[user_id] = secret
        return secret
    
    def generate_qr_code(self, user_id: str, username: str) -> str:
        secret = self.totp_secrets.get(user_id)
        if not secret:
            return None
        
        totp = pyotp.TOTP(secret)
        uri = totp.provisioning_uri(username, issuer_name="Crypto Casino")
        
        # Generate QR code
        img = qrcode.make(uri)
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode()
    
    def verify_code(self, user_id: str, code: str) -> bool:
        secret = self.totp_secrets.get(user_id)
        if not secret:
            return False
        
        totp = pyotp.TOTP(secret)
        return totp.verify(code)