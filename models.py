# models.py - FIXED VERSION
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
import json

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'  # CHANGED TO PLURAL 'users' to match foreign key references
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    age_verified = db.Column(db.Boolean, default=False)
    location_verified = db.Column(db.Boolean, default=False)
    agreed_to_terms = db.Column(db.Boolean, default=False)
    is_admin = db.Column(db.Boolean, default=False)
    is_2fa_enabled = db.Column(db.Boolean, default=False)
    two_factor_secret = db.Column(db.String(32))
    two_factor_enabled_at = db.Column(db.DateTime)
    two_factor_disabled_at = db.Column(db.DateTime)
    deposit_limit = db.Column(db.Float, default=500.0)
    session_time_limit = db.Column(db.Integer, default=120)
    loss_limit = db.Column(db.Float, default=500.0)
    wager_limit = db.Column(db.Float, default=1000.0)
    self_excluded = db.Column(db.Boolean, default=False)
    exclusion_period = db.Column(db.String(50))
    exclusion_reason = db.Column(db.Text)
    exclusion_start = db.Column(db.DateTime)
    temp_break = db.Column(db.Boolean, default=False)
    break_until = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class CasinoWallet(db.Model):
    __tablename__ = 'casino_wallets'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)  # Now matches User table name
    luna_address = db.Column(db.String(120), unique=True, nullable=False)
    casino_chips = db.Column(db.Float, default=0.0)
    luna_balance = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    internal_adjustments = db.Column(db.Float, default=0.0)  # NEW: Track internal changes
    
    # Relationship
    user = db.relationship('User', backref=db.backref('casino_wallet', uselist=False))
    
    def __repr__(self):
        return f'<CasinoWallet {self.luna_address}>'

class Game(db.Model):
    __tablename__ = 'games'  # CHANGED TO PLURAL 'games' for consistency
    
    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    icon = db.Column(db.String(10), default='🎮')
    min_bet = db.Column(db.Float, default=5.0)
    max_bet = db.Column(db.Float, default=1000.0)
    rtp = db.Column(db.Float, default=95.0)
    category = db.Column(db.String(50), default='slots')
    is_active = db.Column(db.Boolean, default=True)
    template_file = db.Column(db.String(100))
    game_files_path = db.Column(db.String(200))
    version = db.Column(db.String(20), default='1.0.0')
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))  # Now matches User table name
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_by = db.Column(db.Integer, db.ForeignKey('users.id'))  # Now matches User table name
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Use different relationship names to avoid conflicts
    creator = db.relationship('User', foreign_keys=[created_by], backref='created_games')
    updater = db.relationship('User', foreign_keys=[updated_by], backref='updated_games')

class GameSession(db.Model):
    __tablename__ = 'game_sessions'  # CHANGED TO PLURAL for consistency
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # Now matches User table name
    game_id = db.Column(db.String(50), db.ForeignKey('games.id'), nullable=False)  # Now matches Game table name
    bet_amount = db.Column(db.Float, nullable=False)
    win_amount = db.Column(db.Float, default=0.0)
    result_data = db.Column(db.Text)  # Store JSON data
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='game_sessions')
    game = db.relationship('Game', backref='sessions')

class GameStat(db.Model):
    __tablename__ = 'game_stats'  # CHANGED TO PLURAL for consistency
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # Now matches User table name
    game_id = db.Column(db.String(50), db.ForeignKey('games.id'), nullable=False)  # Now matches Game table name
    total_plays = db.Column(db.Integer, default=0)
    total_wins = db.Column(db.Integer, default=0)
    total_wagered = db.Column(db.Float, default=0.0)
    total_won = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='game_stats')
    game = db.relationship('Game', backref='stats')
# Add to models.py
class GameConfig(db.Model):
    __tablename__ = 'game_configs'
    
    id = db.Column(db.Integer, primary_key=True)
    game_id = db.Column(db.String(50), db.ForeignKey('games.id'), unique=True, nullable=False)
    
    # Game API endpoints
    win_endpoint = db.Column(db.String(200), default='/api/game/win')
    lose_endpoint = db.Column(db.String(200), default='/api/game/lose')
    spin_endpoint = db.Column(db.String(200), default='/api/game/spin')
    bet_endpoint = db.Column(db.String(200), default='/api/game/bet')
    
    # Payout configuration
    base_multiplier = db.Column(db.Float, default=1.0)
    max_win_multiplier = db.Column(db.Float, default=100.0)
    house_edge = db.Column(db.Float, default=0.05)  # 5% house edge
    
    # Game-specific settings
    config_data = db.Column(db.JSON)  # Store game-specific configuration
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    game = db.relationship('Game', backref=db.backref('config', uselist=False))
class DepositTransaction(db.Model):
    __tablename__ = 'deposit_transactions'  # CHANGED TO PLURAL for consistency
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)  # Now matches User table name
    luna_address = db.Column(db.String(120), nullable=False)
    amount_luna = db.Column(db.Float, nullable=False)
    amount_chips = db.Column(db.Float, nullable=False)
    tx_hash = db.Column(db.String(120), unique=True, nullable=False)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    admin_wallet = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    
    # Relationships
    user = db.relationship('User', backref='deposit_transactions')

class WithdrawalTransaction(db.Model):
    __tablename__ = 'withdrawal_transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    luna_address = db.Column(db.String(120), nullable=False)
    amount_luna = db.Column(db.Float, nullable=False)
    amount_chips = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending')  # pending, completed, failed
    tx_hash = db.Column(db.String(120))  # ADD THIS - required by cashout route
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)  # ADD THIS - for tracking completion time
    admin_wallet = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    # Relationship
    user = db.relationship('User', backref='withdrawal_transactions')