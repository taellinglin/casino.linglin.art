# game_engine.py
import hashlib
import hmac
import time

class ProvablyFairGame:
    def __init__(self, server_seed: str):
        self.server_seed = server_seed
    
    def generate_result(self, client_seed: str, nonce: int) -> float:
        # Provably fair random number generation
        message = f"{self.server_seed}:{client_seed}:{nonce}"
        hash_result = hashlib.sha256(message.encode()).hexdigest()
        
        # Convert to number between 0 and 1
        return int(hash_result[:8], 16) / 0xFFFFFFFF

class SlotMachine:
    def __init__(self, game_engine: ProvablyFairGame):
        self.engine = game_engine
    
    def spin(self, client_seed: str, nonce: int, bet: float):
        result = self.engine.generate_result(client_seed, nonce)
        # Determine slot outcome based on result
        return self.calculate_payout(result, bet)