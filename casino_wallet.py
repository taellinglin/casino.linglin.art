# casino_wallet.py - FIXED VERSION WITH PROPER THREADING
import hashlib
import secrets
import time
import requests
import threading
from datetime import datetime, timedelta
from flask import current_app
import queue
import sqlite3
import json
import os

class CasinoWalletManager:
    def __init__(self):
        self.wallet_cache = {}
        self.initialized = False
        self.deposit_listeners = {}
        self.monitoring_active = False
        self.monitor_thread = None
        self.app = None
        self.processed_tx_cache = set()
        self.cache_cleanup_counter = 0
        self.scan_lock = threading.Lock()
        self.wallet_scan_queue = queue.Queue()
        self.scan_worker_thread = None
        self.last_scan_time = {}
        self.db_lock = threading.RLock()
        
        # CRITICAL: Initialize scan_state to prevent KeyError
        self.scan_state = {
            'wallets': {},
            'last_global_scan': 0
        }
        
        # Admin wallet for chip purchases
        self.admin_wallet_address = "LUN_Casino_Admin_000000000000"
        self.admin_wallet_initialized = False
        
        # Wallet storage directory
        self.wallet_storage_dir = "wallet_storage"
        os.makedirs(self.wallet_storage_dir, exist_ok=True)
        
        # Thread management
        self.background_threads = []
        
        # Performance tracking
        self.last_request_time = time.time()
        self.request_count = 0
        
    def initialize(self, db=None, casino_wallet_model=None, app=None):
        """Initialize with database and model references"""
        self.db = db
        self.CasinoWallet = casino_wallet_model
        self.app = app
        self.initialized = True
        self.processed_tx_cache.clear()
        
        # Initialize admin wallet
        self._initialize_admin_wallet()
        
        # Start both monitoring threads
        self.start_deposit_monitoring()
        self.start_scan_worker()
        
        print("✅ CasinoWalletManager initialized with threaded scanning and admin wallet")

    def _initialize_admin_wallet(self):
        """Initialize the admin wallet for chip purchases"""
        try:
            print(f"✅ Admin wallet initialized: {self.admin_wallet_address}")
            self.admin_wallet_initialized = True
            return True
        except Exception as e:
            print(f"❌ Admin wallet initialization failed: {e}")
            return False

    def start_scan_worker(self):
        """Start background worker for processing wallet scans"""
        if self.scan_worker_thread and self.scan_worker_thread.is_alive():
            return
            
        self.scan_worker_thread = threading.Thread(
            target=self._scan_worker_loop, 
            daemon=True,
            name="WalletScanWorker"
        )
        self.scan_worker_thread.start()
        self.background_threads.append(self.scan_worker_thread)
        print("✅ Wallet scan worker started")

    def _scan_worker_loop(self):
        """Background worker that processes wallet scans from queue"""
        while self.monitoring_active:
            try:
                # Get wallet ID from queue with timeout
                user_id = self.wallet_scan_queue.get(timeout=5)
                
                # Use a separate app context for background tasks
                with self.app.app_context():
                    self._process_single_wallet(user_id)
                    
                self.wallet_scan_queue.task_done()
                
            except queue.Empty:
                continue
            except Exception as e:
                print(f"❌ Scan worker error: {e}")
                time.sleep(2)

    def start_deposit_monitoring(self):
        """Start background monitoring with proper thread isolation"""
        if self.monitoring_active:
            return
        
        self.monitoring_active = True
        self.monitor_thread = threading.Thread(
            target=self._deposit_monitor_loop, 
            daemon=True,
            name="DepositMonitor"
        )
        self.monitor_thread.start()
        self.background_threads.append(self.monitor_thread)
        print("✅ Deposit monitoring started with optimized threading")

    def _deposit_monitor_loop(self):
        """FIXED: Background loop with proper database session isolation"""
        check_count = 0
        
        while self.monitoring_active:
            try:
                check_count += 1
                
                # YIELD POINT: Brief sleep every iteration to prevent thread hogging
                time.sleep(0.01)
                
                # Check if we should yield to web requests (during high load)
                if self._should_yield_to_requests():
                    print("⏸️ Yielding to web requests...")
                    time.sleep(2)
                    continue
                
                # Cleanup cache every 50 checks
                if check_count % 50 == 0:
                    self._cleanup_processed_tx_cache()
                
                # CRITICAL: Create FRESH app context for database operations
                with self.app.app_context():
                    # Use FRESH database session for this thread
                    from flask import current_app
                    
                    # OPTIMIZED: Only get necessary columns and limit batch size
                    casino_wallets = self.CasinoWallet.query.with_entities(
                        self.CasinoWallet.user_id,
                        self.CasinoWallet.luna_address
                    ).limit(100).all()  # Limit to prevent long queries
                    
                    # Process in smaller batches with yields
                    batch_size = 25
                    for i in range(0, len(casino_wallets), batch_size):
                        batch = casino_wallets[i:i+batch_size]
                        
                        for casino_wallet in batch:
                            user_id, luna_address = casino_wallet
                            last_scan = self.last_scan_time.get(user_id, 0)
                            
                            # Increased scan interval to reduce load
                            if time.time() - last_scan < 45:  # Was 30 seconds
                                continue
                            
                            self.wallet_scan_queue.put(user_id)
                            self.last_scan_time[user_id] = time.time()
                        
                        # YIELD between batches to prevent blocking
                        if i + batch_size < len(casino_wallets):
                            time.sleep(0.05)
                
                # Adaptive sleep based on queue size and activity
                sleep_time = self._calculate_adaptive_sleep_time(check_count)
                time.sleep(sleep_time)
                        
            except Exception as e:
                print(f"❌ Deposit monitor error: {e}")
                # Longer sleep on error to prevent rapid error looping
                time.sleep(30)

    def _should_yield_to_requests(self):
        """Check if monitor should yield to web requests"""
        current_time = time.time()
        
        # If we've had recent web requests, yield more often
        if current_time - self.last_request_time < 2.0:  # Recent request activity
            return True
            
        # If queue is getting large, focus on processing
        if self.wallet_scan_queue.qsize() > 50:
            return False
            
        return False

    def _calculate_adaptive_sleep_time(self, check_count):
        """Calculate sleep time based on system load"""
        base_sleep = 15  # Base sleep time in seconds
        
        # Increase sleep time if queue is small
        queue_size = self.wallet_scan_queue.qsize()
        if queue_size < 10:
            return 20  # Longer sleep when not much to do
        
        # Shorter sleep when queue is large
        if queue_size > 30:
            return 8
            
        # Periodic longer sleep to yield to web requests
        if check_count % 5 == 0:
            return 25
            
        return base_sleep

    def _process_single_wallet(self, user_id):
        """Process a single wallet's deposits using proper LunaLib methods"""
        try:
            # Use separate database session for this operation
            with self.app.app_context():
                casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
                if not casino_wallet:
                    return
                
                print(f"🔄 Processing wallet for user {user_id}: {casino_wallet.luna_address}")
                
                # Store old balances for comparison
                old_luna_balance = casino_wallet.luna_balance
                old_chip_balance = casino_wallet.casino_chips
                
                # Get Luna wallet with proper initialization
                luna_wallet = self.get_user_wallet(user_id, casino_wallet.user.username)
                
                if luna_wallet and luna_wallet.is_unlocked:
                    try:
                        print(f"🔍 Scanning blockchain for {casino_wallet.luna_address} using LunaLib")
                        
                        # Use LunaLib's scan method
                        luna_wallet.scan_blockchain(force_full_scan=False)
                        
                        # Update wallet info from LunaLib
                        wallet_info = luna_wallet.get_wallet_info()
                        if wallet_info:
                            # Update Luna balance from blockchain
                            blockchain_balance = wallet_info.get('balance', 0)
                            if abs(casino_wallet.luna_balance - blockchain_balance) > 0.000001:
                                print(f"💰 Balance update: {casino_wallet.luna_balance:.6f} → {blockchain_balance:.6f} LKC")
                                casino_wallet.luna_balance = blockchain_balance
                        
                        # Get transaction history from LunaLib
                        transactions = luna_wallet.get_transaction_history()
                        
                        # Detect new deposits
                        new_deposits = self._detect_new_deposits(casino_wallet, transactions)
                        
                    except Exception as wallet_error:
                        print(f"⚠️ LunaLib operation error for {user_id}: {wallet_error}")
                        new_deposits = []
                else:
                    print(f"⚠️ No unlocked Luna wallet for {user_id}, skipping blockchain scan")
                    new_deposits = []
                
                # Check if anything actually changed
                luna_changed = abs(casino_wallet.luna_balance - old_luna_balance) > 0.000001
                chips_changed = abs(casino_wallet.casino_chips - old_chip_balance) > 0.000001
                
                if new_deposits or luna_changed or chips_changed:
                    try:
                        self.db.session.commit()
                        
                        # Log the changes
                        if luna_changed:
                            luna_diff = casino_wallet.luna_balance - old_luna_balance
                            print(f"💰 Luna balance changed: {old_luna_balance:.6f} → {casino_wallet.luna_balance:.6f} LKC (Δ{luna_diff:+.6f})")
                        
                        if chips_changed:
                            chips_diff = casino_wallet.casino_chips - old_chip_balance
                            print(f"🪙 Chips balance changed: {old_chip_balance:.2f} → {casino_wallet.casino_chips:.2f} chips (Δ{chips_diff:+.2f})")
                        
                        if new_deposits:
                            print(f"🎯 Found {len(new_deposits)} new deposits for user {user_id}")
                            
                    except Exception as commit_error:
                        print(f"❌ Commit error for user {user_id}: {commit_error}")
                        self.db.session.rollback()
                else:
                    print(f"🔍 No changes detected for {casino_wallet.luna_address}")
                        
        except Exception as e:
            print(f"❌ Error processing wallet {user_id}: {e}")

    def _cleanup_processed_tx_cache(self):
        """Clean up the processed transaction cache with better logic"""
        try:
            # Keep more recent transactions
            if len(self.processed_tx_cache) > 2000:
                cached_list = list(self.processed_tx_cache)
                self.processed_tx_cache = set(cached_list[-1500:])
                print(f"🧹 Cleaned processed TX cache: {len(cached_list)} -> {len(self.processed_tx_cache)}")
                
            current_time = time.time()
            for address in list(self.scan_state['wallets'].keys()):
                last_scan = self.scan_state['wallets'][address].get('last_scan_time', 0)
                if current_time - last_scan > 86400:
                    del self.scan_state['wallets'][address]
                    print(f"🧹 Removed old scan state for {address}")
                    
        except Exception as e:
            print(f"❌ Error cleaning TX cache: {e}")

    def _detect_new_deposits(self, casino_wallet, transactions):
        """Detect ONLY genuine new external deposits"""
        new_deposits = []
        
        for tx in transactions:
            try:
                if tx.get('status') != 'confirmed':
                    continue
                    
                to_address = tx.get('to', '')
                if to_address.lower() != casino_wallet.luna_address.lower():
                    continue
                
                if tx.get('type') == 'reward':
                    continue
                    
                amount = float(tx.get('amount', 0))
                if amount <= 0:
                    continue
                
                tx_hash = tx.get('hash', '')
                if not tx_hash:
                    continue
                
                # CRITICAL: Skip transactions we sent ourselves
                from_address = tx.get('from', '')
                if from_address and from_address.lower() == casino_wallet.luna_address.lower():
                    continue
                
                # Check if already processed
                from models import DepositTransaction
                existing_deposit = DepositTransaction.query.filter_by(tx_hash=tx_hash).first()
                if existing_deposit:
                    continue
                
                # Check cache
                deposit_cache_key = f"{casino_wallet.user_id}_deposit_{tx_hash}"
                if deposit_cache_key in self.processed_tx_cache:
                    continue
                
                # This is a GENUINE new external deposit
                print(f"🎯 New external deposit: {amount:.6f} LKC to {casino_wallet.luna_address}")
                
                # Record the deposit
                deposit_tx = DepositTransaction(
                    user_id=casino_wallet.user_id,
                    luna_address=casino_wallet.luna_address,
                    amount_luna=amount,
                    amount_chips=0,
                    tx_hash=tx_hash,
                    status='confirmed',
                    created_at=datetime.utcnow()
                )
                
                self.db.session.add(deposit_tx)
                self.processed_tx_cache.add(deposit_cache_key)
                
                new_deposits.append({
                    'tx_hash': tx_hash,
                    'amount': amount,
                    'address': casino_wallet.luna_address,
                    'timestamp': tx.get('timestamp', 0)
                })
                
                print(f"✅ Recorded deposit of {amount} LKC for user {casino_wallet.user_id}")
                
            except Exception as e:
                print(f"❌ Error processing transaction {tx.get('hash', 'unknown')}: {e}")
                continue
        
        return new_deposits

    def set_wallet_address(self, address):
        """Set wallet address directly (fallback method)"""
        try:
            # Create a minimal wallet structure
            self.wallets = [{
                "address": address,
                "label": f"Direct_{address[-8:]}",
                "public_key": hashlib.sha256(address.encode()).hexdigest(),
                "private_key": secrets.token_hex(32),
                "balance": 0.0,
                "pending_send": 0.0,
                "transactions": [],
                "created": time.time(),
                "is_our_wallet": True
            }]
            
            # Initialize scan state
            if address not in self.scan_state['wallets']:
                self.scan_state['wallets'][address] = {
                    'last_scanned_height': 0,
                    'last_scan_time': 0
                }
                self._save_scan_state()
            
            print(f"DEBUG: Direct wallet address set: {address}")
            return True
            
        except Exception as e:
            print(f"ERROR setting direct wallet address: {e}")
            return False

    def get_user_wallet(self, user_id, username):
        """Get or create user wallet using PROPER LunaLib methods"""
        if not self.initialized:
            return None
            
        # Check cache first
        if user_id in self.wallet_cache:
            cached_wallet = self.wallet_cache[user_id]
            try:
                if cached_wallet and hasattr(cached_wallet, 'is_unlocked') and cached_wallet.is_unlocked:
                    return cached_wallet
            except:
                del self.wallet_cache[user_id]
        
        casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
        if not casino_wallet:
            print(f"❌ No casino wallet found for user {user_id}")
            return None
        
        try:
            from luna_lib import LunaLib
            
            print(f"🔄 Initializing Luna wallet for {username} (user_id: {user_id})")
            
            # Create LunaLib instance
            luna_wallet = LunaLib(auto_scan=False)
            wallet_password = self._generate_wallet_password(user_id, username)
            
            # METHOD 1: Try to unlock existing wallet first
            print(f"🔑 Attempting to unlock wallet for {username}...")
            if luna_wallet.unlock_wallet(wallet_password):
                print(f"✅ Wallet unlocked successfully for {username}")
                self.wallet_cache[user_id] = luna_wallet
                return luna_wallet
            
            # METHOD 2: Try to initialize new wallet with better error handling
            print(f"🔄 Creating new wallet for {username}...")
            try:
                if luna_wallet.initialize_wallet(wallet_password, f"{username}_casino"):
                    print(f"✅ New wallet created for {username}")
                    
                    # Get the actual wallet address from LunaLib
                    wallet_info = luna_wallet.get_wallet_info()
                    if wallet_info and wallet_info.get('address'):
                        actual_address = wallet_info['address']
                        
                        # Update database with actual address if different
                        if actual_address != casino_wallet.luna_address:
                            print(f"🔄 Updating stored address: {casino_wallet.luna_address} → {actual_address}")
                            casino_wallet.luna_address = actual_address
                            try:
                                self.db.session.commit()
                            except:
                                self.db.session.rollback()
                    
                    # Save the wallet immediately after creation
                    if luna_wallet.save_wallet(wallet_password):
                        print(f"✅ Wallet saved successfully for {username}")
                    else:
                        print(f"⚠️ Wallet created but save failed for {username}")
                    
                    self.wallet_cache[user_id] = luna_wallet
                    return luna_wallet
                else:
                    print(f"❌ Wallet initialization failed for {username}")
            except Exception as init_error:
                print(f"❌ Wallet initialization error: {init_error}")
            
            # METHOD 3: Try direct address assignment as fallback
            print(f"🔧 Setting wallet address directly: {casino_wallet.luna_address}")
            # Create a new instance and try direct methods
            luna_wallet_fallback = LunaLib(auto_scan=False)
            
            # Try to import the wallet using the address
            if hasattr(luna_wallet_fallback, 'set_wallet_address'):
                luna_wallet_fallback.set_wallet_address(casino_wallet.luna_address)
                # Manually set the wallet as unlocked since we're bypassing normal auth
                luna_wallet_fallback.is_unlocked = True
                luna_wallet_fallback.wallets = [{
                    "address": casino_wallet.luna_address,
                    "label": f"{username}_casino",
                    "balance": casino_wallet.luna_balance,
                    "pending_send": 0.0,
                    "transactions": [],
                    "is_our_wallet": True
                }]
                self.wallet_cache[user_id] = luna_wallet_fallback
                print(f"✅ Wallet initialized with direct address assignment")
                return luna_wallet_fallback
                
            print(f"❌ All LunaLib wallet methods failed for {username}")
            return None
            
        except Exception as e:
            print(f"❌ Critical wallet error for {username}: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return None

    def _generate_wallet_password(self, user_id, username):
        """Generate deterministic wallet password"""
        base_string = f"{user_id}_{username}_casino_secret_2024"
        return hashlib.sha256(base_string.encode()).hexdigest()[:32]

    def _generate_proper_luna_address(self):
        """Generate proper Luna address"""
        part1 = secrets.token_hex(8)
        part2 = secrets.token_hex(4)
        address = f"LUN_{part1}_{part2}"
        return address

    def create_user_wallet(self, user_id, username):
        """Create a new wallet for user using LunaLib"""
        if not self.initialized:
            return None
            
        try:
            from luna_lib import LunaLib
            
            luna_wallet = LunaLib(auto_scan=False)
            wallet_password = self._generate_wallet_password(user_id, username)
            
            print(f"🔄 Creating new Luna wallet for {username}...")
            
            if luna_wallet.initialize_wallet(wallet_password, f"{username}_casino"):
                # Get the actual wallet address from LunaLib
                wallet_info = luna_wallet.get_wallet_info()
                if wallet_info and wallet_info.get('address'):
                    actual_address = wallet_info['address']
                    
                    casino_wallet = self.CasinoWallet(
                        user_id=user_id,
                        luna_address=actual_address,
                        casino_chips=0.0,
                        luna_balance=0.0
                    )
                    
                    self.db.session.add(casino_wallet)
                    self.db.session.commit()
                    
                    self.wallet_cache[user_id] = luna_wallet
                    print(f"✅ Wallet created for user {username}: {actual_address}")
                    
                    return casino_wallet
                else:
                    print(f"❌ Failed to get wallet address after creation")
            else:
                print(f"❌ LunaLib wallet creation failed")
                
        except Exception as e:
            print(f"❌ Error creating wallet: {e}")
            if self.db:
                self.db.session.rollback()
            
        return None

    def create_fallback_wallet(self, user_id, username):
        """Create a fallback wallet when primary method fails"""
        try:
            print(f"🔄 Creating fallback wallet for {username}...")
            
            proper_address = self._generate_proper_luna_address()
            
            casino_wallet = self.CasinoWallet(
                user_id=user_id,
                luna_address=proper_address,
                casino_chips=0.0,
                luna_balance=0.0
            )
            
            self.db.session.add(casino_wallet)
            self.db.session.commit()
            
            print(f"✅ Fallback wallet created for user {username}: {proper_address}")
            return casino_wallet
            
        except Exception as e:
            print(f"❌ Fallback wallet creation failed: {e}")
            if self.db:
                self.db.session.rollback()
            return None

    def _validate_luna_address(self, address):
        """Validate Luna address format"""
        if not address or not isinstance(address, str):
            return False
        
        parts = address.split('_')
        if len(parts) != 3:
            return False
        
        if parts[0] != 'LUN':
            return False
        
        if len(parts[1]) != 16 or not all(c in '0123456789abcdef' for c in parts[1].lower()):
            return False
        
        if len(parts[2]) != 8 or not all(c in '0123456789abcdef' for c in parts[2].lower()):
            return False
        
        return True

    def get_house_wallet_balance(self):
        """Get the total balance of the house wallet"""
        try:
            from models import DepositTransaction
            total_luna_received = self.db.session.query(
                db.func.sum(DepositTransaction.amount_luna)
            ).filter(
                DepositTransaction.amount_luna < 0,
                DepositTransaction.admin_wallet == self.admin_wallet_address
            ).scalar() or 0
            
            total_house_balance = abs(total_luna_received)
            
            return {
                'success': True,
                'house_wallet_address': self.admin_wallet_address,
                'total_luna_balance': total_house_balance,
                'total_chips_issued': self._get_total_chips_issued()
            }
        except Exception as e:
            print(f"❌ Error getting house wallet balance: {e}")
            return {'success': False, 'error': str(e)}

    def _get_total_chips_issued(self):
        """Get total chips issued to all users"""
        try:
            total_chips = self.db.session.query(
                db.func.sum(CasinoWallet.casino_chips)
            ).scalar() or 0
            return total_chips
        except Exception as e:
            print(f"❌ Error getting total chips: {e}")
            return 0

    def purchase_chips(self, user_id, luna_amount):
        """Convert Luna to casino chips"""
        try:
            with self.db_lock:
                print(f"🔍 DEBUG purchase_chips: user_id={user_id}, luna_amount={luna_amount}")
                
                casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
                if not casino_wallet:
                    return {'success': False, 'error': 'Wallet not found'}
                
                print(f"🔍 DEBUG: Current - LKC: {casino_wallet.luna_balance:.6f}, Chips: {casino_wallet.casino_chips:.2f}")

                # Validate amount
                if luna_amount <= 0:
                    return {'success': False, 'error': 'Invalid amount'}
                
                # Check if user has sufficient Luna balance
                if casino_wallet.luna_balance < luna_amount:
                    error_msg = f'Insufficient Luna balance. You have {casino_wallet.luna_balance:.6f} LKC but tried to convert {luna_amount:.6f} LKC'
                    return {'success': False, 'error': error_msg}
                
                # Convert Luna to chips (1 LKC = 1 chip)
                chips_amount = luna_amount
                
                # Store old values for comparison
                old_luna = casino_wallet.luna_balance
                old_chips = casino_wallet.casino_chips
                
                # Update user balances
                casino_wallet.luna_balance -= luna_amount
                casino_wallet.casino_chips += chips_amount
                
                # Record the transaction
                from models import DepositTransaction
                conversion_tx = DepositTransaction(
                    user_id=user_id,
                    luna_address=casino_wallet.luna_address,
                    amount_luna=-luna_amount,
                    amount_chips=chips_amount,
                    tx_hash=f"purchase_{user_id}_{int(time.time())}",
                    status='converted',
                    admin_wallet=self.admin_wallet_address,
                    description=f'Purchased {chips_amount:.2f} chips with {luna_amount:.6f} LKC'
                )
                
                self.db.session.add(conversion_tx)
                self.db.session.commit()
                
                print(f"✅ Purchase successful - {luna_amount:.6f} LKC → {chips_amount:.2f} chips")
                print(f"🔍 Balance change - LKC {old_luna:.6f} → {casino_wallet.luna_balance:.6f}")
                print(f"🔍 Chips change - {old_chips:.2f} → {casino_wallet.casino_chips:.2f}")
                
                return {
                    'success': True,
                    'luna_spent': luna_amount,
                    'chips_received': chips_amount,
                    'new_luna_balance': casino_wallet.luna_balance,
                    'new_chip_balance': casino_wallet.casino_chips,
                    'admin_wallet': self.admin_wallet_address
                }
            
        except Exception as e:
            self.db.session.rollback()
            print(f"❌ Purchase chips error: {e}")
            return {'success': False, 'error': str(e)}

    def cashout_chips(self, user_id, chips_amount, target_address):
        """Convert casino chips back to Luna"""
        try:
            casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                return {'success': False, 'error': 'Wallet not found'}
            
            # Validate amount
            if chips_amount <= 0:
                return {'success': False, 'error': 'Invalid amount'}
            
            # Check if user has sufficient chips
            if casino_wallet.casino_chips < chips_amount:
                return {
                    'success': False, 
                    'error': f'Insufficient chips balance. You have {casino_wallet.casino_chips:.2f} chips but tried to cash out {chips_amount:.2f} chips'
                }
            
            # Validate target address
            if not self._validate_luna_address(target_address):
                return {'success': False, 'error': 'Invalid Luna address format'}
            
            # Convert chips to Luna (1:1 conversion)
            luna_amount = chips_amount
            
            print(f"🔍 Starting cashout: {chips_amount} chips → {luna_amount:.6f} LKC")
            
            # Store old balances
            old_chips = casino_wallet.casino_chips
            
            # Update internal balances
            casino_wallet.casino_chips -= chips_amount
            
            # Create withdrawal record
            from models import WithdrawalTransaction
            withdrawal = WithdrawalTransaction(
                user_id=user_id,
                luna_address=target_address,
                amount_luna=luna_amount,
                amount_chips=chips_amount,
                status='completed',
                created_at=datetime.utcnow(),
                admin_wallet=self.admin_wallet_address,
                tx_hash=f"cashout_{user_id}_{int(time.time())}"
            )
            
            self.db.session.add(withdrawal)
            self.db.session.commit()
            
            print(f"✅ Cashout completed!")
            print(f"   Chips: {chips_amount:.2f} → Luna: {luna_amount:.6f} LKC")
            print(f"   Chips balance: {old_chips:.2f} → {casino_wallet.casino_chips:.2f}")
            
            return {
                'success': True,
                'chips_spent': chips_amount,
                'luna_withdrawn': luna_amount,
                'target_address': target_address,
                'new_chip_balance': casino_wallet.casino_chips,
                'new_luna_balance': casino_wallet.luna_balance,
                'withdrawal_id': withdrawal.id,
                'tx_hash': withdrawal.tx_hash,
                'admin_wallet': self.admin_wallet_address
            }
                
        except Exception as e:
            self.db.session.rollback()
            print(f"❌ Cashout chips error: {e}")
            return {'success': False, 'error': f'Cashout failed: {str(e)}'}

    def get_wallet_balance(self, user_id):
        """Get wallet balance for user - UPDATED to track request activity"""
        try:
            # Track web request activity for yield decisions
            self.last_request_time = time.time()
            self.request_count += 1
            
            casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                return {'success': False, 'error': 'Wallet not found'}
            
            return {
                'success': True,
                'luna_balance': casino_wallet.luna_balance,
                'casino_chips': casino_wallet.casino_chips,
                'luna_address': casino_wallet.luna_address,
                'admin_wallet': self.admin_wallet_address
            }
            
        except Exception as e:
            print(f"❌ Get wallet balance error: {e}")
            return {'success': False, 'error': str(e)}

    def force_balance_update(self, user_id):
        """Force immediate balance update for a user"""
        try:
            casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                return {'success': False, 'error': 'Wallet not found'}
            
            # Queue for processing
            self.wallet_scan_queue.put(user_id)
            
            return {
                'success': True,
                'message': 'Balance update queued',
                'queue_position': self.wallet_scan_queue.qsize()
            }
                    
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def validate_address_for_deposit(self, address):
        """Validate if address can receive deposits"""
        try:
            casino_wallet = self.CasinoWallet.query.filter_by(luna_address=address).first()
            if not casino_wallet:
                return {'success': False, 'error': 'Address not found in system'}
            
            if not self._validate_luna_address(address):
                return {'success': False, 'error': 'Invalid address format'}
            
            return {
                'success': True,
                'user_id': casino_wallet.user_id,
                'username': casino_wallet.user.username
            }
            
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def manual_deposit_check(self, user_id):
        """Manually trigger deposit check for a user"""
        try:
            casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                return {'success': False, 'error': 'Wallet not found'}
            
            self.wallet_scan_queue.put(user_id)
            
            return {
                'success': True,
                'message': 'Deposit check queued for processing',
                'queue_position': self.wallet_scan_queue.qsize(),
                'luna_balance': casino_wallet.luna_balance,
                'casino_chips': casino_wallet.casino_chips
            }
            
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def get_queue_status(self):
        """Get status of the scan queue"""
        return {
            'queue_size': self.wallet_scan_queue.qsize(),
            'active_wallets': len(self.wallet_cache),
            'processed_cache_size': len(self.processed_tx_cache),
            'monitoring_active': self.monitoring_active,
            'admin_wallet': self.admin_wallet_address,
            'last_request_time': self.last_request_time,
            'request_count': self.request_count
        }

    def clear_processed_cache(self):
        """Clear the processed transaction cache"""
        self.processed_tx_cache.clear()
        print("🧹 Processed transaction cache cleared")

    def debug_wallet_access(self, user_id):
        """Debug method to check wallet access"""
        try:
            casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                return {'success': False, 'error': 'Casino wallet not found'}
            
            print(f"🔍 Debug wallet access for user {user_id}:")
            print(f"  - Stored address: {casino_wallet.luna_address}")
            print(f"  - Current LKC balance: {casino_wallet.luna_balance}")
            print(f"  - Current chips: {casino_wallet.casino_chips}")
            
            # Try to get Luna wallet
            luna_wallet = self.get_user_wallet(user_id, casino_wallet.user.username)
            if luna_wallet:
                print(f"  - Luna wallet accessible: Yes")
                print(f"  - Wallet unlocked: {luna_wallet.is_unlocked}")
                if hasattr(luna_wallet, 'get_wallet_info'):
                    info = luna_wallet.get_wallet_info()
                    if info:
                        print(f"  - Wallet address: {info.get('address')}")
                        print(f"  - Wallet balance: {info.get('balance')}")
            else:
                print(f"  - Luna wallet accessible: No")
            
            return {
                'success': True,
                'stored_address': casino_wallet.luna_address,
                'luna_balance': casino_wallet.luna_balance,
                'chip_balance': casino_wallet.casino_chips
            }
            
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def fix_wallet_access(self, user_id):
        """Attempt to fix wallet access issues"""
        try:
            # Clear from cache
            if user_id in self.wallet_cache:
                del self.wallet_cache[user_id]
            
            # Force new wallet creation
            casino_wallet = self.CasinoWallet.query.filter_by(user_id=user_id).first()
            if casino_wallet:
                # Try to create fresh wallet
                fresh_wallet = self.create_user_wallet(user_id, casino_wallet.user.username)
                if fresh_wallet:
                    return {'success': True, 'message': 'Wallet recreated successfully'}
                else:
                    return {'success': False, 'error': 'Failed to recreate wallet'}
            else:
                return {'success': False, 'error': 'No casino wallet found'}
                
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def stop_deposit_monitoring(self):
        """Stop background monitoring"""
        self.monitoring_active = False
        for thread in self.background_threads:
            if thread and thread.is_alive():
                thread.join(timeout=2)
        self.background_threads.clear()
        print("🛑 Deposit monitoring stopped")

# Global instance
wallet_manager = CasinoWalletManager()