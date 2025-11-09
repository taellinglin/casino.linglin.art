# compliance.py - Regulatory compliance checks
class TribalGamingCompliance:
    def __init__(self):
        self.min_age = 21
        self.geo_restrictions = True
        self.self_exclusion_enabled = True
    
    def verify_eligibility(self, user_data):
        """Verify user meets tribal gaming requirements"""
        requirements = [
            self.age_verification(user_data['age']),
            self.location_verification(user_data['location']),
            self.self_exclusion_check(user_data['identity'])
        ]
        return all(requirements)
    
    def age_verification(self, age):
        return age >= self.min_age
    
    def location_verification(self, location):
        # Verify user is within approved geographic boundaries
        return self.check_tribal_jurisdiction(location)