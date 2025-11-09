# gaming_commission.py
import sqlite3
from datetime import datetime

class TribalGamingCommissionLogger:
    def __init__(self, db_path):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.create_tables()
    
    def create_tables(self):
        """Create required gaming commission audit tables"""
        tables = [
            """CREATE TABLE IF NOT EXISTS game_audit (
                id INTEGER PRIMARY KEY,
                user_id TEXT,
                game_type TEXT,
                bet_amount REAL,
                result REAL,
                timestamp DATETIME,
                server_seed TEXT,
                client_seed TEXT,
                nonce INTEGER
            )""",
            """CREATE TABLE IF NOT EXISTS financial_audit (
                id INTEGER PRIMARY KEY,
                user_id TEXT,
                transaction_type TEXT,
                amount REAL,
                currency TEXT,
                timestamp DATETIME,
                balance_before REAL,
                balance_after REAL
            )""",
            """CREATE TABLE IF NOT EXISTS tribal_revenue (
                id INTEGER PRIMARY KEY,
                date DATE,
                revenue REAL,
                source TEXT
            )"""
        ]
        
        for table in tables:
            self.conn.execute(table)
        self.conn.commit()
    
    def log_game_activity(self, user_id, game_type, bet_amount, result, seeds):
        """Log all game activity for commission review"""
        query = """INSERT INTO game_audit 
                   (user_id, game_type, bet_amount, result, timestamp, server_seed, client_seed, nonce)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)"""
        self.conn.execute(query, (
            user_id, game_type, bet_amount, result, 
            datetime.utcnow(), seeds['server'], seeds['client'], seeds['nonce']
        ))
        self.conn.commit()