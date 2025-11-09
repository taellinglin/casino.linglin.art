# routes.py - All Application Routes
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, send_file
from flask_login import login_user, logout_user, login_required, current_user
import hashlib
import secrets
import time
import pyotp
from io import BytesIO
import qrcode as qr_lib
from datetime import datetime, date
import re

from app import db
from models import User, CasinoWallet, DepositTransaction, GameStat
from luna_wallet_lib import LunaWallet, SecureDataManager

# Create blueprints
auth = Blueprint('auth', __name__)
wallet = Blueprint('wallet', __name__)
main = Blueprint('main', __name__)

# Gambling Compliance Functions
def calculate_age(born):
    """Calculate age from date of birth"""
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

def verify_gambling_eligibility(date_of_birth, location_agreement):
    """Verify user is eligible for gambling"""
    age = calculate_age(date_of_birth)
    return age >= 21 and location_agreement

def validate_password(password):
    """Validate password strength"""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r"\d", password):
        return False, "Password must contain at least one number"
    return True, "Password is valid"

# 2FA Helper Functions
def generate_2fa_secret():
    """Generate a new 2FA secret"""
    return pyotp.random_base32()

def verify_2fa_token(secret, token):
    """Verify 2FA token"""
    if not secret or not token:
        return False
    totp = pyotp.TOTP(secret)
    return totp.verify(token)

def get_2fa_qr_code(secret, username):
    """Generate QR code for 2FA setup"""
    totp = pyotp.TOTP(secret)
    uri = totp.provisioning_uri(username, issuer_name="Tribal Crypto Casino")
    
    qr = qr_lib.QRCode()
    qr.add_data(uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="red", back_color="black")
    
    bio = BytesIO()
    img.save(bio, 'PNG')
    bio.seek(0)
    return bio

# Wallet Manager
class CasinoWalletManager:
    def __init__(self):
        self.wallet_cache = {}
    
    def create_user_wallet(self, user_id, username):
        """Create a new Luna wallet for a user"""
        try:
            luna_wallet = LunaWallet(auto_scan=False)
            wallet_password = self._generate_wallet_password(user_id, username)
            
            if luna_wallet.initialize_wallet(wallet_password, f"{username}_casino_wallet"):
                wallet_info = luna_wallet.get_wallet_info()
                
                casino_wallet = CasinoWallet(
                    user_id=user_id,
                    luna_address=wallet_info['address'],
                    private_key_encrypted=self._encrypt_private_key(
                        luna_wallet.export_wallet()['private_key'], 
                        wallet_password
                    ),
                    casino_chips=0.0,
                    luna_balance=0.0
                )
                
                db.session.add(casino_wallet)
                db.session.commit()
                self.wallet_cache[user_id] = luna_wallet
                return casino_wallet
                
        except Exception as e:
            print(f"Error creating wallet: {e}")
            return None
    
    def get_user_wallet(self, user_id):
        """Get or load user's wallet"""
        if user_id in self.wallet_cache:
            return self.wallet_cache[user_id]
        
        casino_wallet = CasinoWallet.query.filter_by(user_id=user_id).first()
        if not casino_wallet:
            return None
        
        luna_wallet = LunaWallet(auto_scan=True)
        wallet_password = self._generate_wallet_password(user_id, current_user.username)
        
        if luna_wallet.unlock_wallet(wallet_password):
            self.wallet_cache[user_id] = luna_wallet
            return luna_wallet
        
        return None
    
    def _generate_wallet_password(self, user_id, username):
        """Generate deterministic wallet password"""
        base_string = f"{user_id}_{username}_casino_secret_2024"
        return hashlib.sha256(base_string.encode()).hexdigest()[:32]
    
    def _encrypt_private_key(self, private_key, password):
        """Encrypt private key for storage"""
        encrypted = ''.join(chr(ord(c) ^ ord(password[i % len(password)])) 
                          for i, c in enumerate(private_key))
        return encrypted

wallet_manager = CasinoWalletManager()

# Auth Routes
@auth.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # Basic account information
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Gambling credentials
        date_of_birth_str = request.form['date_of_birth']
        location_agreement = 'location_agreement' in request.form
        terms_agreement = 'terms_agreement' in request.form
        responsible_gambling = 'responsible_gambling' in request.form
        
        # Validate basic information
        if User.query.filter_by(username=username).first():
            return render_template('register.html', error='Username already exists')
        
        if User.query.filter_by(email=email).first():
            return render_template('register.html', error='Email already exists')
        
        if password != confirm_password:
            return render_template('register.html', error='Passwords do not match')
        
        # Validate password strength
        is_valid_password, password_message = validate_password(password)
        if not is_valid_password:
            return render_template('register.html', error=password_message)
        
        # Validate gambling credentials
        try:
            date_of_birth = datetime.strptime(date_of_birth_str, '%Y-%m-%d').date()
        except ValueError:
            return render_template('register.html', error='Invalid date of birth format')
        
        if not location_agreement:
            return render_template('register.html', error='You must confirm your location to gamble')
        
        if not terms_agreement:
            return render_template('register.html', error='You must agree to the terms and conditions')
        
        if not responsible_gambling:
            return render_template('register.html', error='You must acknowledge responsible gambling practices')
        
        # Verify gambling eligibility
        if not verify_gambling_eligibility(date_of_birth, location_agreement):
            return render_template('register.html', error='You must be 21 years or older and located in an authorized jurisdiction to gamble')
        
        # Create user
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        user = User(
            username=username, 
            email=email, 
            password_hash=password_hash,
            date_of_birth=date_of_birth,
            age_verified=True,  # Since we verified age
            location_verified=location_agreement,
            agreed_to_terms=terms_agreement
        )
        
        db.session.add(user)
        db.session.commit()
        
        # Create wallet for user
        wallet = wallet_manager.create_user_wallet(user.id, username)
        if not wallet:
            db.session.delete(user)
            db.session.commit()
            return render_template('register.html', error='Failed to create wallet')
        
        # Auto-login after registration
        login_user(user)
        return redirect(url_for('main.dashboard'))
    
    return render_template('register.html')

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        if user and user.password_hash == hashlib.sha256(password.encode()).hexdigest():
            
            # Check if user is self-excluded
            if user.self_excluded:
                return render_template('login.html', error='Account is self-excluded from gambling activities')
            
            if user.is_2fa_enabled:
                session['pre_2fa_user_id'] = user.id
                return redirect(url_for('auth.verify_2fa'))
            
            login_user(user)
            return redirect(url_for('main.dashboard'))
        
        return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@auth.route('/verify-2fa', methods=['GET', 'POST'])
def verify_2fa():
    if 'pre_2fa_user_id' not in session:
        return redirect(url_for('auth.login'))
    
    user = User.query.get(session['pre_2fa_user_id'])
    if not user:
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        token = request.form['token']
        if verify_2fa_token(user.two_factor_secret, token):
            login_user(user)
            session.pop('pre_2fa_user_id', None)
            return redirect(url_for('main.dashboard'))
        else:
            return render_template('verify_2fa.html', error='Invalid 2FA code')
    
    return render_template('verify_2fa.html')

@auth.route('/setup-2fa')
@login_required
def setup_2fa():
    if current_user.is_2fa_enabled:
        return redirect(url_for('main.dashboard'))
    
    secret = generate_2fa_secret()
    session['2fa_secret'] = secret
    qr_code = get_2fa_qr_code(secret, current_user.username)
    
    return render_template('setup_2fa.html', secret=secret, qr_code=qr_code)

@auth.route('/enable-2fa', methods=['POST'])
@login_required
def enable_2fa():
    token = request.form['token']
    secret = session.get('2fa_secret')
    
    if verify_2fa_token(secret, token):
        current_user.two_factor_secret = secret
        current_user.is_2fa_enabled = True
        db.session.commit()
        session.pop('2fa_secret', None)
        return jsonify({'success': True, 'message': '2FA enabled successfully'})
    else:
        return jsonify({'success': False, 'error': 'Invalid verification code'})

@auth.route('/responsible-gaming')
@login_required
def responsible_gaming():
    """Responsible gaming settings page"""
    return render_template('responsible_gaming.html', user=current_user)

@auth.route('/update-limits', methods=['POST'])
@login_required
def update_limits():
    """Update responsible gaming limits"""
    try:
        deposit_limit = float(request.form['deposit_limit'])
        session_time_limit = int(request.form['session_time_limit'])
        
        current_user.deposit_limit = deposit_limit
        current_user.session_time_limit = session_time_limit
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Limits updated successfully'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@auth.route('/self-exclude', methods=['POST'])
@login_required
def self_exclude():
    """Self-exclusion feature"""
    current_user.self_excluded = True
    db.session.commit()
    logout_user()
    return jsonify({'success': True, 'message': 'You have been self-excluded. Account will be disabled.'})

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.index'))

# Main Routes
@main.route('/')
def index():
    try:
        total_players = db.session.query(User).count()
        total_wallets = db.session.query(CasinoWallet).count()
        total_chips_result = db.session.query(db.func.sum(CasinoWallet.casino_chips)).scalar()
        total_chips = total_chips_result if total_chips_result else 0.0
        recent_transactions = db.session.query(DepositTransaction).order_by(DepositTransaction.created_at.desc()).limit(5).all()
        
        return render_template('index.html',
                             total_players=total_players,
                             total_wallets=total_wallets,
                             total_chips=total_chips,
                             recent_transactions=recent_transactions)
    except Exception as e:
        print(f"Error in index route: {e}")
        return render_template('index.html',
                             total_players=0,
                             total_wallets=0,
                             total_chips=0,
                             recent_transactions=[])

@main.route('/dashboard')
@login_required
def dashboard():
    # Check if user is eligible to gamble
    if not current_user.age_verified or not current_user.location_verified:
        return render_template('verification_required.html')
    
    if current_user.self_excluded:
        return render_template('self_excluded.html')
    
    wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
    return render_template('dashboard.html', 
                         user=current_user, 
                         wallet=wallet,
                         chips=wallet.casino_chips if wallet else 0)

# Wallet Routes
@wallet.route('/wallet')
@login_required
def wallet_page():
    casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
    luna_wallet = wallet_manager.get_user_wallet(current_user.id)
    
    wallet_info = None
    if luna_wallet:
        wallet_info = luna_wallet.get_wallet_info()
        if wallet_info and casino_wallet:
            casino_wallet.luna_balance = wallet_info['balance']
            db.session.commit()
    
    return render_template('wallet.html',
                         casino_wallet=casino_wallet,
                         luna_wallet_info=wallet_info)

@wallet.route('/deposit-luna', methods=['POST'])
@login_required
def deposit_luna():
    try:
        amount_luna = float(request.form['amount'])
        
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        luna_wallet = wallet_manager.get_user_wallet(current_user.id)
        
        if not casino_wallet or not luna_wallet:
            return jsonify({'error': 'Wallet not found'}), 400
        
        wallet_info = luna_wallet.get_wallet_info()
        if wallet_info['available_balance'] < amount_luna:
            return jsonify({'error': 'Insufficient Luna balance'}), 400
        
        conversion_rate = 100
        amount_chips = amount_luna * conversion_rate
        
        deposit_tx = DepositTransaction(
            user_id=current_user.id,
            luna_address=casino_wallet.luna_address,
            amount_luna=amount_luna,
            amount_chips=amount_chips,
            status='pending'
        )
        db.session.add(deposit_tx)
        
        tx_hash = f"deposit_{current_user.id}_{int(time.time())}"
        deposit_tx.tx_hash = tx_hash
        deposit_tx.status = 'confirmed'
        casino_wallet.casino_chips += amount_chips
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Deposited {amount_luna} Luna for {amount_chips} casino chips',
            'new_balance': casino_wallet.casino_chips,
            'tx_hash': tx_hash
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Deposit failed: {str(e)}'}), 500

@wallet.route('/withdraw-chips', methods=['POST'])
@login_required
def withdraw_chips():
    try:
        amount_chips = float(request.form['amount'])
        
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        
        if not casino_wallet:
            return jsonify({'error': 'Wallet not found'}), 400
        
        if casino_wallet.casino_chips < amount_chips:
            return jsonify({'error': 'Insufficient chips'}), 400
        
        conversion_rate = 100
        amount_luna = amount_chips / conversion_rate
        casino_wallet.casino_chips -= amount_chips
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Withdrew {amount_chips} chips for {amount_luna} Luna',
            'new_balance': casino_wallet.casino_chips
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Withdrawal failed: {str(e)}'}), 500

@wallet.route('/get-deposit-address')
@login_required
def get_deposit_address():
    casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
    if casino_wallet:
        return jsonify({'address': casino_wallet.luna_address})
    return jsonify({'error': 'Wallet not found'}), 404

@wallet.route('/qr-code/<address>')
@login_required
def get_qr_code(address):
    luna_wallet = wallet_manager.get_user_wallet(current_user.id)
    if luna_wallet:
        qr_bio = luna_wallet.generate_qr_code(address)
        if qr_bio:
            return send_file(qr_bio, mimetype='image/png')
    
    qr = qr_lib.QRCode()
    qr.add_data(address)
    qr.make(fit=True)
    img = qr.make_image(fill_color="red", back_color="black")
    
    bio = BytesIO()
    img.save(bio, 'PNG')
    bio.seek(0)
    return send_file(bio, mimetype='image/png')