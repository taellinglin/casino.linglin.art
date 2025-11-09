# responsible_gaming.py
class TribalResponsibleGaming:
    def __init__(self):
        self.self_excluded_players = set()
        self.deposit_limits = {}
        self.time_limits = {}
    
    def set_deposit_limit(self, user_id, daily_limit):
        self.deposit_limits[user_id] = daily_limit
    
    def set_time_limit(self, user_id, hours_per_day):
        self.time_limits[user_id] = hours_per_day
    
    def self_exclude(self, user_id, duration_days):
        """Self-exclusion program"""
        self.self_excluded_players.add(user_id)
        # Implement cooling-off period
    
    def check_play_eligibility(self, user_id):
        """Check if user can play based on responsible gaming rules"""
        if user_id in self.self_excluded_players:
            return False, "Self-excluded player"
        
        if self.exceeded_deposit_limit(user_id):
            return False, "Deposit limit exceeded"
        
        if self.exceeded_time_limit(user_id):
            return False, "Time limit exceeded"
        
        return True, "Eligible to play"