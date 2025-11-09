# app.py - Complete Flask Casino Application
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_file, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
import hashlib
import time
import pyotp
from io import BytesIO
import qrcode as qr_lib
from datetime import datetime, date, timedelta
import re
import qrcode
import base64
from functools import wraps
from models import db
import game_integration
import json

# Initialize extensions
login_manager = LoginManager()

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///casino.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # Configure MIME types for font files
    from werkzeug.utils import send_from_directory
    import mimetypes

    # Add custom MIME types for fonts
    mimetypes.add_type('font/otf', '.otf')
    mimetypes.add_type('font/ttf', '.ttf')
    mimetypes.add_type('font/woff', '.woff')
    mimetypes.add_type('font/woff2', '.woff2')

    # Initialize extensions with app
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'login'
    login_manager.login_message = 'Please log in to access this page.'

    # Import models after db is initialized
    with app.app_context():

        db.create_all()

    return app
    
# Create app instance
app = create_app()

# Import wallet manager after app is created
try:
    from casino_wallet import wallet_manager
    print("✅ Wallet manager imported")
except ImportError as e:
    print(f"❌ Failed to import wallet manager: {e}")
    wallet_manager = None

# Import models for use in routes
from models import User, CasinoWallet, DepositTransaction, GameStat, Game, GameSession, WithdrawalTransaction

# User loader
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Initialize wallet system
# In app.py, update the initialize_wallet_system function:
def initialize_wallet_system():
    """Initialize wallet system with database context"""
    try:
        if wallet_manager and not wallet_manager.initialized:
            wallet_manager.initialize(db=db, casino_wallet_model=CasinoWallet, app=app)
            print("✅ Wallet system fully initialized")
        return True
    except Exception as e:
        print(f"❌ Wallet system initialization failed: {e}")
        return False

# Call initialization
initialize_wallet_system()

# Helper Functions
def calculate_age(born):
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

def verify_gambling_eligibility(date_of_birth, location_agreement):
    age = calculate_age(date_of_birth)
    return age >= 21 and location_agreement

def validate_password(password):
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r"\d", password):
        return False, "Password must contain at least one number"
    return True, "Password is valid"

def verify_2fa_token(secret, token, window=1):
    """Verify 2FA token with time window tolerance"""
    try:
        totp = pyotp.TOTP(secret)
        return totp.verify(token, valid_window=window)
    except Exception as e:
        print(f"2FA verification error: {e}")
        return False

def generate_2fa_secret():
    """Generate a new 2FA secret"""
    return pyotp.random_base32()

def get_2fa_qr_code(secret, username):
    """Generate QR code for 2FA setup"""
    try:
        totp = pyotp.TOTP(secret)
        uri = totp.provisioning_uri(username, issuer_name="Luna Casino")
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="#ff0000", back_color="black")
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode()
    except Exception as e:
        print(f"QR code generation error: {e}")
        return None

# Template filter
@app.template_filter('b64encode')
def b64encode_filter(data):
    """Template filter to base64 encode data"""
    if hasattr(data, 'getvalue'):
        return base64.b64encode(data.getvalue()).decode('utf-8')
    elif isinstance(data, bytes):
        return base64.b64encode(data).decode('utf-8')
    return data

# 2FA Helper Functions
def is_2fa_verified(max_minutes=5):
    """Check if 2FA verification is still valid within the time window"""
    if not session.get('2fa_verified'):
        return False
    
    verified_at = session.get('2fa_verified_at')
    if not verified_at:
        return False
    
    try:
        verified_time = datetime.fromisoformat(verified_at)
        time_diff = datetime.utcnow() - verified_time
        return time_diff.total_seconds() <= (max_minutes * 60)
    except:
        return False

# Decorator for routes that require recent 2FA verification
def require_recent_2fa(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_2fa_verified():
            session['next_url'] = request.url
            return redirect(url_for('verify_2fa', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
def index():
    try:
        from datetime import datetime, timedelta
        from sqlalchemy import func
        
        # Basic counts
        total_players = User.query.count()
        total_wallets = CasinoWallet.query.count()
        total_games = Game.query.filter_by(is_active=True).count()
        
        # Chip statistics
        total_chips_result = db.session.query(func.sum(CasinoWallet.casino_chips)).scalar()
        total_chips = total_chips_result if total_chips_result else 0.0
        
        # Today's deposits
        today = datetime.utcnow().date()
        today_deposits = DepositTransaction.query.filter(
            func.date(DepositTransaction.created_at) == today,
            DepositTransaction.status == 'completed'
        ).all()
        
        today_deposits_count = len(today_deposits)
        today_deposits_amount = sum(tx.amount_luna for tx in today_deposits)
        
        # Yesterday's deposits for comparison
        yesterday = today - timedelta(days=1)
        yesterday_deposits = DepositTransaction.query.filter(
            func.date(DepositTransaction.created_at) == yesterday,
            DepositTransaction.status == 'completed'
        ).all()
        
        yesterday_amount = sum(tx.amount_luna for tx in yesterday_deposits)
        if yesterday_amount > 0:
            today_deposits_percent = ((today_deposits_amount - yesterday_amount) / yesterday_amount) * 100
        else:
            today_deposits_percent = 100.0 if today_deposits_amount > 0 else 0.0
        
        # Active sessions (last 30 minutes)
        active_threshold = datetime.utcnow() - timedelta(minutes=30)
        active_sessions = GameSession.query.filter(
            GameSession.created_at >= active_threshold
        ).count()
        
        # Total wagered
        total_wagered_result = db.session.query(func.sum(GameSession.bet_amount)).scalar()
        total_wagered = total_wagered_result if total_wagered_result else 0.0
        
        # Wagering trend (placeholder - you'd want more sophisticated calculation)
        total_wagered_percent = 12.5  # Example growth percentage
        
        # Average RTP
        total_won_result = db.session.query(func.sum(GameSession.win_amount)).scalar()
        total_won = total_won_result if total_won_result else 0.0
        
        if total_wagered > 0:
            avg_rtp = (total_won / total_wagered) * 100
        else:
            avg_rtp = 95.0  # Default RTP
        
        recent_transactions = DepositTransaction.query.order_by(
            DepositTransaction.created_at.desc()
        ).limit(5).all()
        
        return render_template('index.html',
                             total_players=total_players,
                             total_wallets=total_wallets,
                             total_games=total_games,
                             total_chips=total_chips,
                             today_deposits_count=today_deposits_count,
                             today_deposits_amount=today_deposits_amount,
                             today_deposits_percent=today_deposits_percent,
                             active_sessions=active_sessions,
                             total_wagered=total_wagered,
                             total_wagered_percent=total_wagered_percent,
                             avg_rtp=avg_rtp,
                             recent_transactions=recent_transactions)
                             
    except Exception as e:
        print(f"Error in index route: {e}")
        # Return default values in case of error
        return render_template('index.html',
                             total_players=0,
                             total_wallets=0,
                             total_games=0,
                             total_chips=0,
                             today_deposits_count=0,
                             today_deposits_amount=0,
                             today_deposits_percent=0,
                             active_sessions=0,
                             total_wagered=0,
                             total_wagered_percent=0,
                             avg_rtp=95.0,
                             recent_transactions=[])

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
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
        
        if not verify_gambling_eligibility(date_of_birth, location_agreement):
            return render_template('register.html', error='You must be 21 years or older and located in an authorized jurisdiction to gamble')
        
        # Create user
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        user = User(
            username=username, 
            email=email, 
            password_hash=password_hash,
            date_of_birth=date_of_birth,
            age_verified=True,
            location_verified=location_agreement,
            agreed_to_terms=terms_agreement
        )
        
        db.session.add(user)
        db.session.commit()
        
        # Create wallet for user
        try:
            wallet = wallet_manager.create_user_wallet(user.id, username)
            if not wallet:
                print("Primary wallet creation failed, trying fallback...")
                wallet = wallet_manager.create_fallback_wallet(user.id, username)
                
            if not wallet:
                db.session.delete(user)
                db.session.commit()
                return render_template('register.html', error='Failed to create wallet. Please try again.')
                
        except Exception as e:
            print(f"Wallet creation error: {e}")
            db.session.delete(user)
            db.session.commit()
            return render_template('register.html', error='System error during registration. Please try again.')
        
        login_user(user)
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        if user and user.password_hash == hashlib.sha256(password.encode()).hexdigest():
            
            if user.self_excluded:
                return render_template('login.html', error='Account is self-excluded from gambling activities')
            
            if user.is_2fa_enabled:
                session['pre_2fa_user_id'] = user.id
                return redirect(url_for('verify_2fa_login'))
            
            login_user(user)
            return redirect(url_for('dashboard'))
        
        return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@app.route('/verify-2fa-login', methods=['GET', 'POST'])
def verify_2fa_login():
    """2FA verification for login"""
    user_id = session.get('pre_2fa_user_id')
    if not user_id:
        return redirect(url_for('login'))
    
    user = User.query.get(user_id)
    if not user:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        token = request.form.get('token', '').strip()
        
        if not token:
            flash('Please enter the verification code', 'error')
            return redirect(request.url)
        
        # Use robust verification
        totp = pyotp.TOTP(user.two_factor_secret)
        
        is_valid = False
        if totp.verify(token):
            is_valid = True
        elif totp.verify(token, valid_window=1):
            is_valid = True
        elif totp.verify(token, valid_window=2):
            is_valid = True
        
        if is_valid:
            session.pop('pre_2fa_user_id', None)
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid token. Please try again.', 'error')
    
    return render_template('verify_2fa.html', title="Verify Login")

@app.route('/setup-2fa')
@login_required
def setup_2fa():
    """2FA setup page"""
    if current_user.is_2fa_enabled:
        return redirect(url_for('dashboard'))
    
    secret = generate_2fa_secret()
    session['pending_2fa_secret'] = secret
    
    qr_code_data = get_2fa_qr_code(secret, current_user.username)
    
    return render_template('setup_2fa.html', 
                         secret=secret, 
                         qr_code=qr_code_data)

@app.route('/enable-2fa', methods=['POST'])
@login_required
def enable_2fa():
    """Enable 2FA for the user"""
    try:
        if current_user.is_2fa_enabled:
            return jsonify({'success': False, 'error': '2FA is already enabled'})
        
        token = request.form.get('token', '').strip()
        
        if not token:
            return jsonify({'success': False, 'error': 'Please enter the verification code'})
        
        secret = session.get('pending_2fa_secret')
        if not secret:
            return jsonify({'success': False, 'error': '2FA setup session expired. Please refresh the page and try again.'})
        
        totp = pyotp.TOTP(secret)
        
        is_valid = False
        if totp.verify(token):
            is_valid = True
        elif totp.verify(token, valid_window=1):
            is_valid = True
        elif totp.verify(token, valid_window=2):
            is_valid = True
        
        if is_valid:
            current_user.is_2fa_enabled = True
            current_user.two_factor_secret = secret
            current_user.two_factor_enabled_at = datetime.utcnow()
            db.session.commit()
            
            session.pop('pending_2fa_secret', None)
            
            return jsonify({
                'success': True, 
                'message': 'Two-factor authentication enabled successfully!',
                'redirect': url_for('dashboard')
            })
        else:
            return jsonify({
                'success': False, 
                'error': 'Invalid token. Please make sure you entered the correct 6-digit code from your authenticator app.'
            })
    
    except Exception as e:
        print(f"Error in enable_2fa route: {str(e)}")
        return jsonify({
            'success': False, 
            'error': 'An unexpected error occurred. Please try again.'
        })

@app.route('/disable-2fa', methods=['POST'])
@login_required
def disable_2fa():
    """Disable 2FA for the user"""
    if not current_user.is_2fa_enabled:
        return jsonify({'success': False, 'error': '2FA is not enabled'})
    
    token = request.form.get('token', '').strip()
    
    if not token:
        return jsonify({'success': False, 'error': 'Verification code required'})
    
    totp = pyotp.TOTP(current_user.two_factor_secret)
    
    is_valid = False
    if totp.verify(token):
        is_valid = True
    elif totp.verify(token, valid_window=1):
        is_valid = True
    elif totp.verify(token, valid_window=2):
        is_valid = True
    
    if is_valid:
        current_user.is_2fa_enabled = False
        current_user.two_factor_secret = None
        current_user.two_factor_disabled_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': 'Two-factor authentication disabled successfully!'
        })
    else:
        return jsonify({
            'success': False, 
            'error': 'Invalid verification code. Please try again.'
        })

@app.route('/verify-2fa', methods=['GET', 'POST'])
@login_required
def verify_2fa():
    """2FA verification for sensitive operations"""
    if request.method == 'POST':
        token = request.form.get('token', '').strip()
        
        if not token:
            flash('Please enter the verification code', 'error')
            return redirect(request.url)
        
        totp = pyotp.TOTP(current_user.two_factor_secret)
        
        is_valid = False
        if totp.verify(token):
            is_valid = True
        elif totp.verify(token, valid_window=1):
            is_valid = True
        elif totp.verify(token, valid_window=2):
            is_valid = True
        
        if is_valid:
            session['2fa_verified'] = True
            session['2fa_verified_at'] = datetime.utcnow().isoformat()
            
            next_url = request.args.get('next', url_for('dashboard'))
            return redirect(next_url)
        else:
            flash('Invalid token. Please try again.', 'error')
    
    return render_template('verify_2fa.html', title="Verify 2FA")

@app.route('/dashboard')
@login_required
def dashboard():
    if not current_user.age_verified or not current_user.location_verified:
        return render_template('verification_required.html')
    
    if current_user.self_excluded:
        return render_template('self_excluded.html')
    
    wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
    return render_template('dashboard.html', 
                         user=current_user, 
                         wallet=wallet,
                         chips=wallet.casino_chips if wallet else 0)

@app.route('/wallet')
@login_required
def wallet_page():
    """Wallet page with complete transaction history"""
    try:
        # Get casino wallet
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        
        # Get Luna wallet info
        luna_wallet = wallet_manager.get_user_wallet(current_user.id, current_user.username)
        wallet_info = None
        luna_transactions = []
        
        if luna_wallet:
            try:
                wallet_info = luna_wallet.get_wallet_info()
                luna_transactions = luna_wallet.get_transaction_history()[:50] if luna_wallet.get_transaction_history() else []
            except Exception as e:
                print(f"Wallet info error (non-critical): {e}")
        
        # Get ALL transaction types from database
        deposit_transactions = DepositTransaction.query.filter_by(
            user_id=current_user.id
        ).order_by(DepositTransaction.created_at.desc()).limit(100).all()
        
        withdrawal_transactions = WithdrawalTransaction.query.filter_by(
            user_id=current_user.id
        ).order_by(WithdrawalTransaction.created_at.desc()).limit(100).all()
        
        # Convert all transactions to a unified format for the template
        all_transactions = []
        
        # Process Luna blockchain deposits (incoming LKC)
        for tx in luna_transactions:
            if tx.get('status') == 'confirmed' and tx.get('to', '').lower() == casino_wallet.luna_address.lower():
                all_transactions.append({
                    'id': f"luna_{tx.get('hash', '')}",
                    'type': 'deposit',
                    'amount': float(tx.get('amount', 0)),
                    'currency': 'LKC',
                    'chips_received': 0,  # No chips from blockchain deposits directly
                    'address': tx.get('from', 'Unknown'),
                    'tx_hash': tx.get('hash', ''),
                    'status': 'confirmed',
                    'timestamp': datetime.fromtimestamp(tx.get('timestamp', time.time())),
                    'created_at': datetime.fromtimestamp(tx.get('timestamp', time.time())),
                    'description': 'Luna Deposit'
                })
        
        # Process deposit transactions (Luna to chips conversions)
        for tx in deposit_transactions:
            if tx.amount_luna > 0:  # Actual Luna deposits that added chips
                all_transactions.append({
                    'id': f"deposit_{tx.id}",
                    'type': 'deposit',
                    'amount': tx.amount_luna,
                    'currency': 'LKC',
                    'chips_received': tx.amount_chips,
                    'address': 'Your Wallet',
                    'tx_hash': tx.tx_hash,
                    'status': tx.status,
                    'timestamp': tx.created_at,
                    'created_at': tx.created_at,
                    'description': 'Luna Deposit'
                })
            else:  # Chip purchases (Luna spent to buy chips)
                all_transactions.append({
                    'id': f"purchase_{tx.id}",
                    'type': 'purchase',
                    'amount': abs(tx.amount_luna),  # Convert to positive for display
                    'currency': 'LKC',
                    'chips_received': tx.amount_chips,
                    'address': 'Casino Chips',
                    'tx_hash': tx.tx_hash,
                    'status': tx.status,
                    'timestamp': tx.created_at,
                    'created_at': tx.created_at,
                    'description': 'Chip Purchase'
                })
        
        # Process withdrawal transactions (chips to Luna conversions)
        for tx in withdrawal_transactions:
            all_transactions.append({
                'id': f"withdrawal_{tx.id}",
                'type': 'withdrawal',
                'amount': tx.amount_luna,
                'currency': 'LKC',
                'chips_used': tx.amount_chips,
                'address': tx.luna_address,
                'tx_hash': tx.tx_hash,
                'status': tx.status,
                'timestamp': tx.created_at,
                'created_at': tx.created_at,
                'description': 'Chip Cashout'
            })
        
        # Sort all transactions by timestamp (newest first)
        all_transactions.sort(key=lambda x: x['timestamp'], reverse=True)
        
        # Limit to last 50 transactions for performance
        all_transactions = all_transactions[:50]
        
        return render_template('wallet.html',
                            casino_wallet=casino_wallet,
                            luna_wallet_info=wallet_info,
                            transactions=all_transactions,
                            user=current_user)
    
    except Exception as e:
        print(f"Error in wallet_page: {e}")
        import traceback
        traceback.print_exc()
        
        # Fallback
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        return render_template('wallet.html',
                            casino_wallet=casino_wallet,
                            luna_wallet_info=None,
                            transactions=[],
                            user=current_user)
@app.route('/force-scan')
@login_required
def force_scan():
    """Force blockchain scan and return results"""
    try:
        luna_wallet = wallet_manager.get_user_wallet(current_user.id, current_user.username)
        if luna_wallet:
            success = luna_wallet.scan_blockchain()
            wallet_info = luna_wallet.get_wallet_info()
            
            casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
            if casino_wallet and wallet_info:
                casino_wallet.luna_balance = wallet_info['balance']
                db.session.commit()
            
            return jsonify({
                'success': success,
                'wallet_info': wallet_info,
                'message': 'Blockchain scan completed'
            })
        
        return jsonify({'success': False, 'error': 'Wallet not found'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/scan-blockchain')
@login_required
def scan_blockchain():
    """Manually trigger blockchain scanning"""
    try:
        luna_wallet = wallet_manager.get_user_wallet(current_user.id, current_user.username)
        if luna_wallet:
            success = luna_wallet.scan_blockchain()
            if success:
                wallet_info = luna_wallet.get_wallet_info()
                casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
                if casino_wallet and wallet_info:
                    casino_wallet.luna_balance = wallet_info['balance']
                    db.session.commit()
                
                return jsonify({
                    'success': True,
                    'message': 'Blockchain scanned successfully',
                    'luna_balance': wallet_info['balance'] if wallet_info else 0
                })
        
        return jsonify({'success': False, 'error': 'Failed to scan blockchain'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/deposit-luna', methods=['POST'])
@login_required
def deposit_luna():
    try:
        amount_luna = float(request.form['amount'])
        
        if amount_luna <= 0:
            return jsonify({'success': False, 'error': 'Amount must be positive'})
        
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        if not casino_wallet:
            return jsonify({'success': False, 'error': 'Wallet not found'})
        
        # Use the database balance that's being updated by the deposit monitor
        available_balance = casino_wallet.luna_balance
        
        print(f"DEBUG: Database balance: {available_balance}, Requested: {amount_luna}")
        
        if available_balance < amount_luna:
            return jsonify({'success': False, 'error': f'Insufficient Luna balance. Available: {available_balance:.6f} LKC'})
        
        # Conversion rate: 1 Luna = 100 chips (100:100 ratio as requested)
        amount_chips = amount_luna 
        
        # Update balances in database
        casino_wallet.luna_balance -= amount_luna
        casino_wallet.casino_chips += amount_chips
        
        # Record the conversion transaction
        deposit_tx = DepositTransaction(
            user_id=current_user.id,
            luna_address=casino_wallet.luna_address,
            amount_luna=-amount_luna,  # Negative because we're converting Luna to chips
            amount_chips=amount_chips,
            tx_hash=f"convert_{current_user.id}_{int(time.time())}",
            status='confirmed'
        )
        
        db.session.add(deposit_tx)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Converted {amount_luna:.6f} Luna to {amount_chips:.2f} casino chips',
            'casino_chips': casino_wallet.casino_chips,
            'luna_balance': casino_wallet.luna_balance,
            'new_balance': casino_wallet.casino_chips  # For UI update
        })
        
    except ValueError:
        return jsonify({'success': False, 'error': 'Invalid amount format'})
    except Exception as e:
        db.session.rollback()
        print(f"Conversion error: {str(e)}")
        import traceback
        print(f"Conversion traceback: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': f'Conversion failed: {str(e)}'})
@app.route('/withdraw-chips', methods=['POST'])
@login_required
def withdraw_chips():
    try:
        if 'amount' not in request.form:
            return jsonify({'error': 'Amount is required'}), 400
        if 'withdraw-address' not in request.form:
            return jsonify({'error': 'Luna address is required'}), 400
        
        amount_chips = float(request.form['amount'])
        luna_address = request.form['withdraw-address'].strip()
        
        if amount_chips <= 0:
            return jsonify({'error': 'Amount must be positive'}), 400
        
        if not luna_address:
            return jsonify({'error': 'Luna address is required'}), 400
        
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        
        if not casino_wallet:
            return jsonify({'error': 'Wallet not found'}), 400
        
        if amount_chips < 100:
            return jsonify({'error': 'Minimum withdrawal is 100 chips'}), 400
        
        if casino_wallet.casino_chips < amount_chips:
            return jsonify({'error': 'Insufficient casino chips'}), 400
        
        conversion_rate = 1
        amount_luna = amount_chips / conversion_rate
        
        withdrawal_tx = DepositTransaction(
            user_id=current_user.id,
            luna_address=luna_address,
            amount_luna=-amount_luna,
            amount_chips=-amount_chips,
            status='pending'
        )
        db.session.add(withdrawal_tx)
        
        tx_hash = f"withdraw_{current_user.id}_{int(time.time())}"
        withdrawal_tx.tx_hash = tx_hash
        withdrawal_tx.status = 'confirmed'
        
        casino_wallet.casino_chips -= amount_chips
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Withdrew {amount_chips} chips for {amount_luna:.6f} Luna',
            'new_balance': casino_wallet.casino_chips,
            'tx_hash': tx_hash
        })
        
    except ValueError:
        return jsonify({'error': 'Invalid amount format'}), 400
    except Exception as e:
        db.session.rollback()
        print(f"Withdrawal error: {str(e)}")
        return jsonify({'error': f'Withdrawal failed: {str(e)}'}), 500

@app.route('/get-deposit-address')
@login_required
def get_deposit_address():
    casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
    if casino_wallet:
        return jsonify({'address': casino_wallet.luna_address})
    return jsonify({'error': 'Wallet not found'}), 404

@app.route('/qr-code/<address>')
@login_required
def get_qr_code(address):
    luna_wallet = wallet_manager.get_user_wallet(current_user.id, current_user.username)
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

@app.route('/responsible-gaming')
@login_required
def responsible_gaming():
    """Responsible gaming settings page"""
    return render_template('responsible_gaming.html', user=current_user)

@app.route('/update-gaming-limits', methods=['POST'])
@login_required
def update_gaming_limits():
    """Update responsible gaming limits"""
    try:
        deposit_limit = float(request.form['deposit_limit'])
        session_time_limit = int(request.form['session_time_limit'])
        loss_limit = float(request.form.get('loss_limit', 500.0))
        wager_limit = float(request.form.get('wager_limit', 1000.0))
        
        if deposit_limit < 0 or session_time_limit < 0 or loss_limit < 0 or wager_limit < 0:
            return jsonify({'success': False, 'error': 'Limits cannot be negative'})
        
        current_user.deposit_limit = deposit_limit
        current_user.session_time_limit = session_time_limit
        current_user.loss_limit = loss_limit
        current_user.wager_limit = wager_limit
        
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': 'Gaming limits updated successfully',
            'limits': {
                'deposit_limit': deposit_limit,
                'session_time_limit': session_time_limit,
                'loss_limit': loss_limit,
                'wager_limit': wager_limit
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/self-exclusion', methods=['POST'])
@login_required
def self_exclusion():
    """Self-exclusion feature"""
    try:
        exclusion_period = request.form.get('exclusion_period', '6months')
        reason = request.form.get('reason', 'Personal choice')
        
        current_user.self_excluded = True
        current_user.exclusion_period = exclusion_period
        current_user.exclusion_reason = reason
        current_user.exclusion_start = datetime.utcnow()
        
        db.session.commit()
        
        logout_user()
        
        return jsonify({
            'success': True, 
            'message': f'You have been self-excluded for {exclusion_period}. Account access will be restricted.'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/take-break', methods=['POST'])
@login_required
def take_break():
    """Take a temporary break from gambling"""
    try:
        break_duration = request.form.get('break_duration', '24hours')
        
        current_user.temp_break = True
        current_user.break_until = datetime.utcnow() + timedelta(
            hours=24 if break_duration == '24hours' else 
                  168 if break_duration == '7days' else 720
        )
        
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'Break activated for {break_duration}. You will not be able to gamble until {current_user.break_until.strftime("%Y-%m-%d %H:%M")}'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})
@app.route('/debug/mempool')
@login_required
def debug_mempool():
    """Debug route to check mempool status"""
    try:
        import requests
        response = requests.get('http://localhost:5555/mempool', timeout=10)
        
        if response.status_code == 200:
            mempool = response.json()
            return jsonify({
                'success': True,
                'mempool_size': len(mempool),
                'mempool_transactions': mempool[:10]  # First 10 transactions
            })
        else:
            return jsonify({
                'success': False,
                'error': f'Mempool API returned status {response.status_code}'
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Mempool check failed: {str(e)}'
        })
@app.route('/debug/wallet-info')
@login_required
def debug_wallet_info():
    """Debug route to check wallet status"""
    try:
        luna_wallet = wallet_manager.get_user_wallet(current_user.id, current_user.username)
        if luna_wallet:
            wallet_info = luna_wallet.get_wallet_info()
            return jsonify({
                'success': True,
                'wallet_info': wallet_info,
                'is_unlocked': luna_wallet.is_unlocked,
                'has_wallets': len(luna_wallet.wallets) > 0
            })
        return jsonify({'success': False, 'error': 'No wallet found'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
@app.route('/purchase-chips', methods=['POST'])
@login_required
def purchase_chips():
    """Purchase casino chips with Luna - DEBUG VERSION"""
    try:
        print(f"🔍 DEBUG /purchase-chips: Starting - User: {current_user.id}")
        amount_luna = float(request.form['amount'])
        print(f"🔍 DEBUG /purchase-chips: Amount: {amount_luna}")
        
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        if not casino_wallet:
            print(f"❌ DEBUG /purchase-chips: Wallet not found")
            return jsonify({'success': False, 'error': 'Wallet not found'})

        print(f"🔍 DEBUG /purchase-chips: LKC Balance: {casino_wallet.luna_balance}, Requested: {amount_luna}")

        # Use the wallet manager
        result = wallet_manager.purchase_chips(current_user.id, amount_luna)
        print(f"🔍 DEBUG /purchase-chips: Wallet manager result: {result}")
        
        if result.get('success'):
            return jsonify({
                'success': True,
                'message': f'Converted {amount_luna:.6f} LKC to {result["chips_received"]:.2f} casino chips',
                'luna_spent': amount_luna,
                'chips_received': result['chips_received'],
                'new_luna_balance': result['new_luna_balance'],
                'new_chip_balance': result['new_chip_balance'],
                'admin_wallet': result.get('admin_wallet', 'LUN_Casino_Admin')
            })
        else:
            return jsonify({'success': False, 'error': result.get('error', 'Purchase failed')})
            
    except ValueError as e:
        print(f"❌ DEBUG /purchase-chips: ValueError: {e}")
        return jsonify({'success': False, 'error': 'Invalid amount format'})
    except Exception as e:
        print(f"❌ DEBUG /purchase-chips: Exception: {e}")
        import traceback
        print(f"❌ DEBUG /purchase-chips: Traceback: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': f'Purchase failed: {str(e)}'})

@app.route('/admin')
@login_required
def admin_dashboard():
    """Admin dashboard main page"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    # Get basic stats for dashboard
    total_users = User.query.count()
    total_games = Game.query.count()
    total_wallets = CasinoWallet.query.count()
    
    # Total chips in circulation
    total_chips_result = db.session.query(db.func.sum(CasinoWallet.casino_chips)).scalar()
    total_chips = total_chips_result if total_chips_result else 0.0
    
    # Total Luna in wallets
    total_luna_result = db.session.query(db.func.sum(CasinoWallet.luna_balance)).scalar()
    total_luna = total_luna_result if total_luna_result else 0.0
    
    # Recent activity
    recent_deposits = DepositTransaction.query.order_by(
        DepositTransaction.created_at.desc()
    ).limit(10).all()
    
    recent_withdrawals = WithdrawalTransaction.query.order_by(
        WithdrawalTransaction.created_at.desc()
    ).limit(10).all()
    
    # Game statistics
    game_stats = db.session.query(
        GameStat.game_id,
        Game.name,
        db.func.sum(GameStat.total_plays).label('total_plays'),
        db.func.sum(GameStat.total_wagered).label('total_wagered'),
        db.func.sum(GameStat.total_won).label('total_won')
    ).join(Game, GameStat.game_id == Game.id).group_by(
        GameStat.game_id, Game.name
    ).all()
    
    return render_template('admin/dashboard.html',
                         total_users=total_users,
                         total_games=total_games,
                         total_wallets=total_wallets,
                         total_chips=total_chips,
                         total_luna=total_luna,
                         recent_deposits=recent_deposits,
                         recent_withdrawals=recent_withdrawals,
                         game_stats=game_stats)

@app.route('/admin/stats')
@login_required
def admin_stats():
    """Detailed statistics page"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    # User growth stats (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    new_users = User.query.filter(User.created_at >= thirty_days_ago).count()
    
    # Game activity stats
    total_game_sessions = GameSession.query.count()
    total_wagered = db.session.query(db.func.sum(GameSession.bet_amount)).scalar() or 0
    total_won = db.session.query(db.func.sum(GameSession.win_amount)).scalar() or 0
    
    # Financial stats
    total_deposits = db.session.query(db.func.sum(DepositTransaction.amount_chips)).filter(
        DepositTransaction.amount_chips > 0
    ).scalar() or 0
    
    total_withdrawals = db.session.query(db.func.sum(WithdrawalTransaction.amount_chips)).filter(
        WithdrawalTransaction.status == 'completed'
    ).scalar() or 0
    
    # Game popularity
    popular_games = db.session.query(
        Game.name,
        db.func.count(GameSession.id).label('session_count'),
        db.func.sum(GameSession.bet_amount).label('total_bet')
    ).join(GameSession, Game.id == GameSession.game_id).group_by(
        Game.name
    ).order_by(db.desc('session_count')).limit(10).all()
    
    return render_template('admin/stats.html',
                         new_users=new_users,
                         total_game_sessions=total_game_sessions,
                         total_wagered=total_wagered,
                         total_won=total_won,
                         total_deposits=total_deposits,
                         total_withdrawals=total_withdrawals,
                         popular_games=popular_games)

@app.route('/admin/users')
@login_required
def admin_users():
    """User management page"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    users = User.query.all()
    return render_template('admin/users.html', users=users)

@app.route('/admin/user/<int:user_id>')
@login_required
def admin_user_detail(user_id):
    """Individual user detail page"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    user = User.query.get_or_404(user_id)
    wallet = CasinoWallet.query.filter_by(user_id=user_id).first()
    game_stats = GameStat.query.filter_by(user_id=user_id).all()
    transactions = DepositTransaction.query.filter_by(user_id=user_id).order_by(
        DepositTransaction.created_at.desc()
    ).limit(20).all()
    
    return render_template('admin/user_detail.html',
                         user=user,
                         wallet=wallet,
                         game_stats=game_stats,
                         transactions=transactions)

@app.route('/admin/update-user/<int:user_id>', methods=['POST'])
@login_required
def admin_update_user(user_id):
    """Update user information"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'})
    
    try:
        user = User.query.get_or_404(user_id)
        
        # Update fields
        if 'deposit_limit' in request.form:
            user.deposit_limit = float(request.form['deposit_limit'])
        if 'is_admin' in request.form:
            user.is_admin = request.form['is_admin'] == 'true'
        if 'self_excluded' in request.form:
            user.self_excluded = request.form['self_excluded'] == 'true'
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'User updated successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/game/<game_id>')
@login_required
def admin_game_detail(game_id):
    """Individual game detail page - FIXED to use game ID"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    # Look up by game ID (primary key)
    game = Game.query.get_or_404(game_id)
    game_stats = GameStat.query.filter_by(game_id=game_id).all()
    total_sessions = GameSession.query.filter_by(game_id=game_id).count()
    
    # Calculate game performance
    total_wagered = sum(stat.total_wagered for stat in game_stats)
    total_won = sum(stat.total_won for stat in game_stats)
    actual_rtp = (total_won / total_wagered * 100) if total_wagered > 0 else 0
    
    return render_template('admin/game_detail.html',
                         game=game,
                         game_stats=game_stats,
                         total_sessions=total_sessions,
                         total_wagered=total_wagered,
                         total_won=total_won,
                         actual_rtp=actual_rtp)

@app.route('/admin/update-game/<game_id>', methods=['POST'])
@login_required
def admin_update_game(game_id):
    """Update game configuration - FIXED to use game ID"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'})
    
    try:
        game = Game.query.get_or_404(game_id)
        
        # Update fields
        if 'min_bet' in request.form:
            game.min_bet = float(request.form['min_bet'])
        if 'max_bet' in request.form:
            game.max_bet = float(request.form['max_bet'])
        if 'rtp' in request.form:
            game.rtp = float(request.form['rtp'])
        if 'is_active' in request.form:
            game.is_active = request.form['is_active'] == 'true'
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Game updated successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/accounting')
@login_required
def admin_accounting():
    """Accounting and financial management with house wallet"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    # Financial summaries
    total_deposits = db.session.query(db.func.sum(DepositTransaction.amount_chips)).filter(
        DepositTransaction.amount_chips > 0
    ).scalar() or 0
    
    total_withdrawals = db.session.query(db.func.sum(WithdrawalTransaction.amount_chips)).filter(
        WithdrawalTransaction.status == 'completed'
    ).scalar() or 0
    
    net_revenue = total_deposits - total_withdrawals
    
    # Recent transactions
    recent_deposits = DepositTransaction.query.order_by(
        DepositTransaction.created_at.desc()
    ).limit(50).all()
    
    recent_withdrawals = WithdrawalTransaction.query.order_by(
        WithdrawalTransaction.created_at.desc()
    ).limit(50).all()
    
    # Pending withdrawals
    pending_withdrawals = WithdrawalTransaction.query.filter_by(
        status='pending'
    ).all()
    
    # House wallet information
    house_balance = wallet_manager.get_house_wallet_balance()
    
    # Get all transaction types for comprehensive history
    all_transactions = []
    
    # Add deposit transactions (Luna to chips conversions)
    for deposit in recent_deposits:
        if deposit.amount_luna < 0:  # Chip purchases (Luna spent to buy chips)
            all_transactions.append({
                'id': f"purchase_{deposit.id}",
                'type': 'purchase',
                'user_id': deposit.user_id,
                'amount': abs(deposit.amount_luna),
                'currency': 'LKC',
                'chips_amount': deposit.amount_chips,
                'address': deposit.luna_address,
                'admin_wallet': deposit.admin_wallet,
                'tx_hash': deposit.tx_hash,
                'status': deposit.status,
                'timestamp': deposit.created_at,
                'created_at': deposit.created_at,
                'description': 'Chip Purchase'
            })
        else:  # Actual Luna deposits
            all_transactions.append({
                'id': f"deposit_{deposit.id}",
                'type': 'deposit',
                'user_id': deposit.user_id,
                'amount': deposit.amount_luna,
                'currency': 'LKC',
                'chips_amount': 0,
                'address': deposit.luna_address,
                'admin_wallet': None,
                'tx_hash': deposit.tx_hash,
                'status': deposit.status,
                'timestamp': deposit.created_at,
                'created_at': deposit.created_at,
                'description': 'Luna Deposit'
            })
    
    # Add withdrawal transactions (chips to Luna conversions)
    for withdrawal in recent_withdrawals:
        all_transactions.append({
            'id': f"withdrawal_{withdrawal.id}",
            'type': 'withdrawal',
            'user_id': withdrawal.user_id,
            'amount': withdrawal.amount_luna,
            'currency': 'LKC',
            'chips_amount': withdrawal.amount_chips,
            'address': withdrawal.luna_address,
            'admin_wallet': withdrawal.admin_wallet,
            'tx_hash': withdrawal.tx_hash,
            'status': withdrawal.status,
            'timestamp': withdrawal.created_at,
            'created_at': withdrawal.created_at,
            'description': 'Chip Cashout'
        })
    
    # Sort all transactions by timestamp (newest first)
    all_transactions.sort(key=lambda x: x['timestamp'], reverse=True)
    
    return render_template('admin/accounting.html',
                         total_deposits=total_deposits,
                         total_withdrawals=total_withdrawals,
                         net_revenue=net_revenue,
                         recent_deposits=recent_deposits,
                         recent_withdrawals=recent_withdrawals,
                         pending_withdrawals=pending_withdrawals,
                         house_balance=house_balance,
                         all_transactions=all_transactions[:100],  # Limit to 100 most recent
                         admin_wallet=wallet_manager.admin_wallet_address)

@app.route('/admin/house-withdrawal', methods=['POST'])
@login_required
def admin_house_withdrawal():
    """Withdraw from house wallet - REAL IMPLEMENTATION"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'})
    
    try:
        amount = float(request.form['amount'])
        to_address = request.form['to_address']
        
        if amount <= 0:
            return jsonify({'success': False, 'error': 'Invalid amount'})
        
        if not to_address:
            return jsonify({'success': False, 'error': 'Luna address required'})
        
        # Validate address format
        if not wallet_manager._validate_luna_address(to_address):
            return jsonify({'success': False, 'error': 'Invalid Luna address format'})
        
        # Get current house balance
        house_balance = wallet_manager.get_house_wallet_balance()
        if not house_balance.get('success'):
            return jsonify({'success': False, 'error': 'Could not retrieve house balance'})
        
        current_balance = house_balance.get('total_luna_balance', 0)
        
        if amount > current_balance:
            return jsonify({'success': False, 'error': f'Insufficient house balance. Available: {current_balance:.6f} LKC'})
        
        # Create real withdrawal transaction using LunaLib
        # We'll use the first available user wallet as the sender (in production, use dedicated house wallet)
        from models import CasinoWallet
        casino_wallet = CasinoWallet.query.first()
        if not casino_wallet:
            return jsonify({'success': False, 'error': 'No casino wallet available for transaction'})
        
        luna_wallet = wallet_manager.get_user_wallet(casino_wallet.user_id, casino_wallet.user.username)
        if not luna_wallet:
            return jsonify({'success': False, 'error': 'Luna wallet not accessible'})
        
        # Create the actual blockchain transaction
        tx_hash = wallet_manager._create_withdrawal_transaction(
            luna_wallet, 
            to_address, 
            amount, 
            f"house_withdrawal_{int(time.time())}"
        )
        
        if not tx_hash:
            return jsonify({'success': False, 'error': 'Failed to create blockchain transaction'})
        
        # Record the withdrawal
        from models import WithdrawalTransaction
        house_withdrawal = WithdrawalTransaction(
            user_id=current_user.id,  # Admin user
            luna_address=to_address,
            amount_luna=amount,
            amount_chips=0,  # No chips involved in house withdrawals
            tx_hash=tx_hash,
            status='completed',
            admin_wallet=wallet_manager.admin_wallet_address,
            description=f'House wallet withdrawal to {to_address}',
            created_at=datetime.utcnow()
        )
        
        db.session.add(house_withdrawal)
        db.session.commit()
        
        # Update house balance after withdrawal
        updated_balance = current_balance - amount
        
        return jsonify({
            'success': True,
            'message': f'Successfully withdrew {amount:.6f} LKC from house wallet',
            'amount': amount,
            'to_address': to_address,
            'tx_hash': tx_hash,
            'new_balance': updated_balance,
            'withdrawal_id': house_withdrawal.id
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ House withdrawal error: {e}")
        return jsonify({'success': False, 'error': f'Withdrawal failed: {str(e)}'})

@app.route('/admin/refresh-house-balance')
@login_required
def admin_refresh_house_balance():
    """Refresh house wallet balance"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'})
    
    try:
        house_balance = wallet_manager.get_house_wallet_balance()
        return jsonify(house_balance)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
@app.route('/admin/process-withdrawal/<int:withdrawal_id>', methods=['POST'])
@login_required
def admin_process_withdrawal(withdrawal_id):
    """Process a withdrawal request"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'})
    
    try:
        withdrawal = WithdrawalTransaction.query.get_or_404(withdrawal_id)
        
        action = request.form.get('action')
        if action == 'approve':
            withdrawal.status = 'completed'
            withdrawal.completed_at = datetime.utcnow()
            # Here you would integrate with your payment processor
            # to actually send the Luna to the user's address
        elif action == 'reject':
            withdrawal.status = 'failed'
            # Refund chips to user's wallet
            wallet = CasinoWallet.query.filter_by(user_id=withdrawal.user_id).first()
            if wallet:
                wallet.casino_chips += withdrawal.amount_chips
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': f'Withdrawal {action}d successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/settings')
@login_required
def admin_settings():
    """System settings page"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    return render_template('admin/settings.html')

@app.route('/admin/update-settings', methods=['POST'])
@login_required
def admin_update_settings():
    """Update system settings"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'})
    
    try:
        # Here you would update system settings from a configuration table
        # For now, we'll just return success
        return jsonify({'success': True, 'message': 'Settings updated successfully'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/security')
@login_required
def admin_security():
    """Security and monitoring page"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    # Get security-related stats
    users_with_2fa = User.query.filter_by(is_2fa_enabled=True).count()
    recent_logins = User.query.order_by(User.updated_at.desc()).limit(10).all()
    
    # Suspicious activity (example criteria)
    suspicious_users = User.query.filter(
        (User.created_at >= datetime.utcnow() - timedelta(hours=24)) |
        (User.self_excluded == True)
    ).all()
    
    return render_template('admin/security.html',
                         users_with_2fa=users_with_2fa,
                         recent_logins=recent_logins,
                         suspicious_users=suspicious_users)

@app.route('/admin/activity')
@login_required
def admin_activity():
    """System activity log"""
    if not current_user.is_admin:
        return redirect(url_for('dashboard'))
    
    # Combine various activities
    deposits = DepositTransaction.query.order_by(
        DepositTransaction.created_at.desc()
    ).limit(50).all()
    
    withdrawals = WithdrawalTransaction.query.order_by(
        WithdrawalTransaction.created_at.desc()
    ).limit(50).all()
    
    game_sessions = GameSession.query.order_by(
        GameSession.created_at.desc()
    ).limit(50).all()
    
    # Format activities for timeline
    activities = []
    
    for deposit in deposits:
        activities.append({
            'type': 'deposit',
            'timestamp': deposit.created_at,
            'user_id': deposit.user_id,
            'amount': deposit.amount_chips,
            'description': f'Deposit: {deposit.amount_chips} chips'
        })
    
    for withdrawal in withdrawals:
        activities.append({
            'type': 'withdrawal',
            'timestamp': withdrawal.created_at,
            'user_id': withdrawal.user_id,
            'amount': withdrawal.amount_chips,
            'description': f'Withdrawal: {withdrawal.amount_chips} chips',
            'status': withdrawal.status
        })
    
    for session in game_sessions:
        activities.append({
            'type': 'game',
            'timestamp': session.created_at,
            'user_id': session.user_id,
            'amount': session.bet_amount,
            'description': f'Game session: {session.bet_amount} chips bet'
        })
    
    # Sort by timestamp
    activities.sort(key=lambda x: x['timestamp'], reverse=True)
    
    return render_template('admin/activity.html', activities=activities[:100])

@app.route('/admin/api/stats/chart-data')
@login_required
def admin_chart_data():
    """API endpoint for chart data"""
    if not current_user.is_admin:
        return jsonify({'error': 'Unauthorized'})
    
    # User growth over last 7 days
    user_growth = []
    for i in range(7):
        date = datetime.utcnow() - timedelta(days=6-i)
        count = User.query.filter(
            db.func.date(User.created_at) == date.date()
        ).count()
        user_growth.append({'date': date.strftime('%Y-%m-%d'), 'count': count})
    
    # Game popularity data
    game_popularity = db.session.query(
        Game.name,
        db.func.count(GameSession.id).label('sessions')
    ).join(GameSession, Game.id == GameSession.game_id).group_by(
        Game.name
    ).all()
    
    game_data = [{'name': game.name, 'sessions': game.sessions} for game in game_popularity]
    
    # Revenue data
    revenue_data = []
    for i in range(7):
        date = datetime.utcnow() - timedelta(days=6-i)
        deposits = db.session.query(db.func.sum(DepositTransaction.amount_chips)).filter(
            db.func.date(DepositTransaction.created_at) == date.date(),
            DepositTransaction.amount_chips > 0
        ).scalar() or 0
        
        withdrawals = db.session.query(db.func.sum(WithdrawalTransaction.amount_chips)).filter(
            db.func.date(WithdrawalTransaction.created_at) == date.date(),
            WithdrawalTransaction.status == 'completed'
        ).scalar() or 0
        
        revenue_data.append({
            'date': date.strftime('%Y-%m-%d'),
            'deposits': float(deposits),
            'withdrawals': float(withdrawals),
            'net': float(deposits - withdrawals)
        })
    
    return jsonify({
        'user_growth': user_growth,
        'game_popularity': game_data,
        'revenue': revenue_data
    })
@app.route('/cashout-chips', methods=['POST'])
@login_required
def cashout_chips():
    """Cash out chips for Luna - UPDATED VERSION"""
    try:
        amount_chips = float(request.form['amount'])
        to_address = request.form['to_address']
        
        if amount_chips <= 0:
            return jsonify({'success': False, 'error': 'Amount must be positive'})
        
        if not to_address:
            return jsonify({'success': False, 'error': 'Luna address required'})
        
        # Use the wallet manager to process the cashout
        result = wallet_manager.cashout_chips(current_user.id, amount_chips, to_address)
        
        if result.get('success'):
            return jsonify({
                'success': True,
                'message': f'Successfully cashed out {amount_chips:.2f} chips for {result["luna_withdrawn"]:.6f} LKC',
                'chips_spent': amount_chips,
                'luna_withdrawn': result['luna_withdrawn'],
                'target_address': to_address,
                'new_chip_balance': result['new_chip_balance'],
                'withdrawal_id': result['withdrawal_id'],
                'tx_hash': result['tx_hash']
            })
        else:
            return jsonify({'success': False, 'error': result.get('error', 'Cashout failed')})
            
    except ValueError:
        return jsonify({'success': False, 'error': 'Invalid amount format'})
    except Exception as e:
        print(f"❌ Cashout chips error: {e}")
        return jsonify({'success': False, 'error': f'Cashout failed: {str(e)}'})
@app.route('/wallet-balance')
@login_required
def wallet_balance():
    """Get comprehensive wallet balance"""
    balance_info = wallet_manager.get_wallet_balance(current_user.id)
    if balance_info:
        return jsonify({'success': True, 'balance': balance_info})
    else:
        return jsonify({'success': False, 'error': 'Could not get balance'})
@app.route('/check-deposits')
@login_required
def check_deposits():
    """Manually check for new deposits"""
    try:
        result = wallet_manager.manual_deposit_check(current_user.id)
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
@app.route('/force-balance-update')
@login_required
def force_balance_update():
    """Force a balance update"""
    result = wallet_manager.force_balance_update(current_user.id)
    return jsonify(result)
@app.route('/debug/create-wallet')
@login_required
def debug_create_wallet():
    """Debug route to create wallet if missing"""
    try:
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        if not casino_wallet:
            wallet = wallet_manager.create_user_wallet(current_user.id, current_user.username)
            if wallet:
                return jsonify({'success': True, 'message': 'Wallet created', 'address': wallet.luna_address})
            else:
                return jsonify({'success': False, 'error': 'Failed to create wallet'})
        return jsonify({'success': True, 'message': 'Wallet already exists', 'address': casino_wallet.luna_address})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
# Add to app.py or create new routes file
@app.route('/games')
@login_required
def games():
    """Games gallery for players"""
    try:
        # Get user's casino wallet
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        
        # Get available games
        available_games = Game.query.filter_by(is_active=True).all()
        
        # Get user's game statistics
        user_stats = GameStat.query.filter_by(user_id=current_user.id).all()
        
        # Calculate player statistics
        total_plays = sum(stat.total_plays for stat in user_stats)
        total_wins = sum(stat.total_wins for stat in user_stats)
        total_wagered = sum(stat.total_wagered for stat in user_stats)
        total_won = sum(stat.total_won for stat in user_stats)
        
        win_rate = (total_wins / total_plays * 100) if total_plays > 0 else 0
        best_win = max([stat.total_won for stat in user_stats]) if user_stats else 0
        current_streak = 0  # You would calculate this based on recent games
        
        # Create game stats dictionary for template
        game_stats = {}
        for stat in user_stats:
            game_stats[stat.game_id] = {
                'total_plays': stat.total_plays,
                'total_wins': stat.total_wins,
                'total_wagered': stat.total_wagered,
                'total_won': stat.total_won
            }
        
        return render_template('games.html',
                             user=current_user,
                             wallet=casino_wallet,
                             games=available_games,
                             game_stats=game_stats,
                             total_plays=total_plays,
                             total_wins=total_wins,
                             total_wagered=total_wagered,
                             total_won=total_won,
                             win_rate=win_rate,
                             best_win=best_win,
                             current_streak=current_streak)
                             
    except Exception as e:
        print(f"Error in games route: {e}")
        # Fallback with basic data
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        return render_template('games.html',
                             user=current_user,
                             wallet=casino_wallet,
                             games=[],
                             game_stats={},
                             total_plays=0,
                             total_wins=0,
                             total_wagered=0,
                             total_won=0,
                             win_rate=0,
                             best_win=0,
                             current_streak=0)
@app.route('/api/game/bet', methods=['POST'])
@login_required
def game_place_bet():
    """Place a bet for a game - ACTUALLY DEDUCTS CHIPS"""
    try:
        print(f"🌐 DEBUG /api/game/bet: Starting - User: {current_user.id}")
        data = request.get_json()
        
        if not data:
            print(f"❌ DEBUG /api/game/bet: No data provided")
            return jsonify({'success': False, 'error': 'No data provided'})
        
        game_id = data.get('game_id')
        bet_amount = data.get('bet_amount')
        
        print(f"🌐 DEBUG /api/game/bet: Data received - Game: {game_id}, Bet: {bet_amount}")
        
        if not game_id or not bet_amount:
            print(f"❌ DEBUG /api/game/bet: Missing game_id or bet_amount")
            return jsonify({'success': False, 'error': 'Game ID and bet amount required'})
        
        try:
            bet_amount = float(bet_amount)
        except (ValueError, TypeError):
            print(f"❌ DEBUG /api/game/bet: Invalid bet amount: {bet_amount}")
            return jsonify({'success': False, 'error': 'Invalid bet amount'})
        
        # Validate bet limits
        is_valid, message = game_integration.validate_bet_limits(game_id, bet_amount)
        if not is_valid:
            print(f"❌ DEBUG /api/game/bet: Bet validation failed: {message}")
            return jsonify({'success': False, 'error': message})
        
        print(f"✅ DEBUG /api/game/bet: Bet validation successful")
        
        # Get user's casino wallet
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        if not casino_wallet:
            print(f"❌ DEBUG /api/game/bet: Wallet not found for user {current_user.id}")
            return jsonify({'success': False, 'error': 'Wallet not found'})
        
        print(f"💰 DEBUG /api/game/bet: Current balance: {casino_wallet.casino_chips}")
        
        # Check if user has sufficient chips
        if casino_wallet.casino_chips < bet_amount:
            print(f"❌ DEBUG /api/game/bet: Insufficient chips. Balance: {casino_wallet.casino_chips}, Bet: {bet_amount}")
            return jsonify({'success': False, 'error': 'Insufficient chips'})
        
        # Store old balance for debugging
        old_balance = casino_wallet.casino_chips
        
        # ACTUALLY DEDUCT THE BET AMOUNT FROM THE DATABASE
        casino_wallet.casino_chips -= bet_amount
        
        # Record the bet as a game session with 0 win amount
        game_session = GameSession(
            user_id=current_user.id,
            game_id=game_id,
            bet_amount=bet_amount,
            win_amount=0,  # This is just the bet placement
            result_data=json.dumps({'action': 'bet_placed'})
        )
        db.session.add(game_session)
        
        db.session.commit()
        
        print(f"✅ DEBUG /api/game/bet: SUCCESS - User {current_user.id}, Old: {old_balance}, Bet: {bet_amount}, New: {casino_wallet.casino_chips}")
        
        return jsonify({
            'success': True,
            'message': 'Bet placed successfully',
            'bet_amount': bet_amount,
            'old_balance': old_balance,
            'new_balance': casino_wallet.casino_chips  # This is the key field that should be returned
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"💥 DEBUG /api/game/bet: ERROR - {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/game/win', methods=['POST'])
@login_required
def game_record_win():
    """Record a game win"""
    try:
        data = request.get_json()
        game_id = data.get('game_id')
        bet_amount = float(data.get('bet_amount', 0))
        win_amount = float(data.get('win_amount', 0))
        result_data = data.get('result_data')
        
        if not game_id:
            return jsonify({'success': False, 'error': 'Game ID required'})
        
        result = game_integration.process_game_result(
            game_id=game_id,
            user_id=current_user.id,
            bet_amount=bet_amount,
            win_amount=win_amount,
            result_data=result_data
        )
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/game/lose', methods=['POST'])
@login_required
def game_record_loss():
    """Record a game loss"""
    try:
        data = request.get_json()
        game_id = data.get('game_id')
        bet_amount = float(data.get('bet_amount', 0))
        result_data = data.get('result_data')
        
        if not game_id:
            return jsonify({'success': False, 'error': 'Game ID required'})
        
        result = game_integration.process_game_result(
            game_id=game_id,
            user_id=current_user.id,
            bet_amount=bet_amount,
            win_amount=0,  # No win for loss
            result_data=result_data
        )
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/game/spin', methods=['POST'])
@login_required
def game_spin():
    """Handle a game spin (combines bet and result)"""
    try:
        data = request.get_json()
        game_id = data.get('game_id')
        bet_amount = float(data.get('bet_amount', 0))
        win_amount = float(data.get('win_amount', 0))
        result_data = data.get('result_data')
        
        if not game_id:
            return jsonify({'success': False, 'error': 'Game ID required'})
        
        result = game_integration.process_game_result(
            game_id=game_id,
            user_id=current_user.id,
            bet_amount=bet_amount,
            win_amount=win_amount,
            result_data=result_data
        )
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/game/balance')
@login_required
def get_game_balance():
    """Get current chip balance for games"""
    try:
        casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
        if not casino_wallet:
            return jsonify({'success': False, 'error': 'Wallet not found'})
        
        return jsonify({
            'success': True,
            'balance': casino_wallet.casino_chips,
            'luna_balance': casino_wallet.luna_balance,
            'address': casino_wallet.luna_address
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

if __name__ == '__main__':
    # Import and initialize game routes
    try:
        from games import init_games_routes
        from game_admin import init_games_admin_routes
        init_games_routes(app)
        init_games_admin_routes(app)
        print("✅ Game routes initialized")
    except ImportError as e:
        print(f"⚠️ Game routes not available: {e}")
    
    print("✅ All systems initialized")
    app.run(debug=True, host="0.0.0.0", port=3030)