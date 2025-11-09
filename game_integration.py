# game_integration.py
from flask import jsonify, request
from flask_login import current_user, login_required
from models import db, CasinoWallet, GameSession, GameStat, GameConfig, Game, User
import time
import json
from datetime import datetime

class GameIntegrationManager:
    def __init__(self):
        pass
    
    def process_game_result(self, game_id, user_id, bet_amount, win_amount, result_data=None):
        """Process game result and update balances"""
        try:
            print(f"🔧 DEBUG process_game_result: Starting - User: {user_id}, Game: {game_id}, Bet: {bet_amount}, Win: {win_amount}")
            
            # Get user's casino wallet
            casino_wallet = CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                print(f"❌ DEBUG process_game_result: Wallet not found for user {user_id}")
                return {'success': False, 'error': 'Wallet not found'}
            
            print(f"💰 DEBUG process_game_result: Current balance: {casino_wallet.casino_chips}")
            
            # Validate bet amount
            if bet_amount <= 0:
                print(f"❌ DEBUG process_game_result: Invalid bet amount: {bet_amount}")
                return {'success': False, 'error': 'Invalid bet amount'}
            
            # Check if user has sufficient chips
            if casino_wallet.casino_chips < bet_amount:
                print(f"❌ DEBUG process_game_result: Insufficient chips. Balance: {casino_wallet.casino_chips}, Bet: {bet_amount}")
                return {'success': False, 'error': 'Insufficient chips'}
            
            # Store old balance for debugging
            old_balance = casino_wallet.casino_chips
            
            # Deduct bet amount
            casino_wallet.casino_chips -= bet_amount
            print(f"➖ DEBUG process_game_result: Deducted bet. New balance after bet: {casino_wallet.casino_chips}")
            
            # Add win amount if any
            if win_amount > 0:
                casino_wallet.casino_chips += win_amount
                print(f"➕ DEBUG process_game_result: Added win amount. New balance after win: {casino_wallet.casino_chips}")
            
            # Record game session
            game_session = GameSession(
                user_id=user_id,
                game_id=game_id,
                bet_amount=bet_amount,
                win_amount=win_amount,
                result_data=json.dumps(result_data) if result_data else None
            )
            db.session.add(game_session)
            
            # Update game statistics
            self.update_game_stats(user_id, game_id, bet_amount, win_amount, win_amount > 0)
            
            db.session.commit()
            
            print(f"✅ DEBUG process_game_result: SUCCESS - User {user_id}, Old: {old_balance}, Bet: {bet_amount}, Win: {win_amount}, New: {casino_wallet.casino_chips}")
            
            return {
                'success': True,
                'bet_amount': bet_amount,
                'win_amount': win_amount,
                'net_change': win_amount - bet_amount,
                'new_balance': casino_wallet.casino_chips,  # Always include new balance
                'session_id': game_session.id
            }
            
        except Exception as e:
            db.session.rollback()
            print(f"💥 DEBUG process_game_result: ERROR - {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def update_game_stats(self, user_id, game_id, bet_amount, win_amount, is_win):
        """Update game statistics for a user"""
        try:
            print(f"📊 DEBUG update_game_stats: Updating stats - User: {user_id}, Game: {game_id}, Bet: {bet_amount}, Win: {win_amount}, IsWin: {is_win}")
            
            stats = GameStat.query.filter_by(user_id=user_id, game_id=game_id).first()
            
            if not stats:
                print(f"📊 DEBUG update_game_stats: Creating new stats record")
                stats = GameStat(user_id=user_id, game_id=game_id)
                db.session.add(stats)
            
            stats.total_plays += 1
            stats.total_wagered += bet_amount
            stats.total_won += win_amount
            
            if is_win:
                stats.total_wins += 1
            
            stats.updated_at = datetime.utcnow()
            
            print(f"📊 DEBUG update_game_stats: Updated - Plays: {stats.total_plays}, Wagered: {stats.total_wagered}, Won: {stats.total_won}, Wins: {stats.total_wins}")
            
        except Exception as e:
            print(f"💥 DEBUG update_game_stats: ERROR - {str(e)}")
    
    def get_game_config(self, game_id):
        """Get configuration for a specific game"""
        print(f"⚙️ DEBUG get_game_config: Getting config for game {game_id}")
        return GameConfig.query.filter_by(game_id=game_id).first()
    
    def validate_bet_limits(self, game_id, bet_amount):
        """Validate bet against game limits"""
        print(f"🔍 DEBUG validate_bet_limits: Validating - Game: {game_id}, Bet: {bet_amount}")
        
        game = Game.query.filter_by(id=game_id).first()
        if not game:
            print(f"❌ DEBUG validate_bet_limits: Game not found: {game_id}")
            return False, "Game not found"
        
        if bet_amount < game.min_bet:
            print(f"❌ DEBUG validate_bet_limits: Bet below minimum. Bet: {bet_amount}, Min: {game.min_bet}")
            return False, f"Bet amount below minimum: {game.min_bet}"
        
        if bet_amount > game.max_bet:
            print(f"❌ DEBUG validate_bet_limits: Bet above maximum. Bet: {bet_amount}, Max: {game.max_bet}")
            return False, f"Bet amount above maximum: {game.max_bet}"
        
        print(f"✅ DEBUG validate_bet_limits: Bet validation successful")
        return True, "Valid bet"
    
    def get_user_balance(self, user_id):
        """Get user's casino chip balance"""
        try:
            print(f"💰 DEBUG get_user_balance: Getting balance for user {user_id}")
            
            casino_wallet = CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                print(f"❌ DEBUG get_user_balance: Wallet not found for user {user_id}")
                return {'success': False, 'error': 'Wallet not found'}
            
            print(f"💰 DEBUG get_user_balance: Balance found: {casino_wallet.casino_chips}")
            
            return {
                'success': True,
                'balance': casino_wallet.casino_chips,
                'user_id': user_id
            }
        except Exception as e:
            print(f"💥 DEBUG get_user_balance: ERROR - {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def place_bet(self, user_id, game_id, bet_amount):
        """Place a bet for a game - validates and ACTUALLY DEDUCTS the amount"""
        try:
            print(f"🎯 DEBUG place_bet: Starting - User: {user_id}, Game: {game_id}, Bet: {bet_amount}")
            
            # Validate bet limits
            is_valid, message = self.validate_bet_limits(game_id, bet_amount)
            if not is_valid:
                print(f"❌ DEBUG place_bet: Bet validation failed: {message}")
                return {'success': False, 'error': message}
            
            # Get user's casino wallet
            casino_wallet = CasinoWallet.query.filter_by(user_id=user_id).first()
            if not casino_wallet:
                print(f"❌ DEBUG place_bet: Wallet not found for user {user_id}")
                return {'success': False, 'error': 'Wallet not found'}
            
            print(f"💰 DEBUG place_bet: Current balance before bet: {casino_wallet.casino_chips}")
            
            # Check if user has sufficient chips
            if casino_wallet.casino_chips < bet_amount:
                print(f"❌ DEBUG place_bet: Insufficient chips. Balance: {casino_wallet.casino_chips}, Bet: {bet_amount}")
                return {'success': False, 'error': 'Insufficient chips'}
            
            # Store old balance for debugging
            old_balance = casino_wallet.casino_chips
            
            # ACTUALLY DEDUCT THE BET AMOUNT FROM THE DATABASE
            casino_wallet.casino_chips -= bet_amount
            
            # Record the bet as a game session with 0 win amount
            game_session = GameSession(
                user_id=user_id,
                game_id=game_id,
                bet_amount=bet_amount,
                win_amount=0,  # This is just the bet placement
                result_data=json.dumps({'action': 'bet_placed'})
            )
            db.session.add(game_session)
            
            db.session.commit()
            
            print(f"✅ DEBUG place_bet: SUCCESS - User {user_id}, Old: {old_balance}, Bet: {bet_amount}, New: {casino_wallet.casino_chips}")
            
            return {
                'success': True,
                'bet_amount': bet_amount,
                'new_balance': casino_wallet.casino_chips,  # Always include new balance
                'old_balance': old_balance,  # For debugging
                'message': 'Bet placed successfully'
            }
            
        except Exception as e:
            db.session.rollback()
            print(f"💥 DEBUG place_bet: ERROR - {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def record_win(self, user_id, game_id, bet_amount, win_amount, result_data=None):
        """Record a win for a game - returns new balance"""
        print(f"🏆 DEBUG record_win: Starting - User: {user_id}, Game: {game_id}, Bet: {bet_amount}, Win: {win_amount}")
        result = self.process_game_result(game_id, user_id, bet_amount, win_amount, result_data)
        print(f"🏆 DEBUG record_win: Result - {result}")
        return result
    
    def record_loss(self, user_id, game_id, bet_amount, result_data=None):
        """Record a loss for a game - returns new balance"""
        print(f"💔 DEBUG record_loss: Starting - User: {user_id}, Game: {game_id}, Bet: {bet_amount}")
        result = self.process_game_result(game_id, user_id, bet_amount, 0, result_data)
        print(f"💔 DEBUG record_loss: Result - {result}")
        return result
    
    def get_game_session_history(self, user_id, game_id=None, limit=50):
        """Get game session history for a user"""
        try:
            print(f"📜 DEBUG get_game_session_history: Getting sessions - User: {user_id}, Game: {game_id}, Limit: {limit}")
            
            query = GameSession.query.filter_by(user_id=user_id)
            
            if game_id:
                query = query.filter_by(game_id=game_id)
            
            sessions = query.order_by(GameSession.created_at.desc()).limit(limit).all()
            
            session_list = []
            for session in sessions:
                session_list.append({
                    'id': session.id,
                    'game_id': session.game_id,
                    'bet_amount': session.bet_amount,
                    'win_amount': session.win_amount,
                    'net_result': session.win_amount - session.bet_amount,
                    'result_data': json.loads(session.result_data) if session.result_data else None,
                    'created_at': session.created_at.isoformat()
                })
            
            print(f"📜 DEBUG get_game_session_history: Found {len(session_list)} sessions")
            
            return {
                'success': True,
                'sessions': session_list,
                'total_count': len(session_list)
            }
            
        except Exception as e:
            print(f"💥 DEBUG get_game_session_history: ERROR - {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def get_user_stats(self, user_id, game_id=None):
        """Get comprehensive stats for a user"""
        try:
            print(f"📈 DEBUG get_user_stats: Getting stats - User: {user_id}, Game: {game_id}")
            
            if game_id:
                # Get stats for specific game
                stats = GameStat.query.filter_by(user_id=user_id, game_id=game_id).first()
                if not stats:
                    print(f"❌ DEBUG get_user_stats: No stats found for game {game_id}")
                    return {'success': False, 'error': 'No stats found for this game'}
                
                print(f"📈 DEBUG get_user_stats: Found stats for specific game")
                
                return {
                    'success': True,
                    'stats': {
                        'total_plays': stats.total_plays,
                        'total_wins': stats.total_wins,
                        'total_wagered': stats.total_wagered,
                        'total_won': stats.total_won,
                        'win_rate': (stats.total_wins / stats.total_plays * 100) if stats.total_plays > 0 else 0,
                        'net_result': stats.total_won - stats.total_wagered,
                        'game_id': game_id
                    }
                }
            else:
                # Get stats for all games
                all_stats = GameStat.query.filter_by(user_id=user_id).all()
                
                total_plays = sum(stat.total_plays for stat in all_stats)
                total_wins = sum(stat.total_wins for stat in all_stats)
                total_wagered = sum(stat.total_wagered for stat in all_stats)
                total_won = sum(stat.total_won for stat in all_stats)
                
                print(f"📈 DEBUG get_user_stats: Found stats for {len(all_stats)} games")
                
                return {
                    'success': True,
                    'stats': {
                        'total_plays': total_plays,
                        'total_wins': total_wins,
                        'total_wagered': total_wagered,
                        'total_won': total_won,
                        'win_rate': (total_wins / total_plays * 100) if total_plays > 0 else 0,
                        'net_result': total_won - total_wagered,
                        'games_played': len(all_stats)
                    }
                }
                
        except Exception as e:
            print(f"💥 DEBUG get_user_stats: ERROR - {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def can_user_play(self, user_id):
        """Check if user is allowed to play (not self-excluded, etc.)"""
        try:
            print(f"👤 DEBUG can_user_play: Checking user {user_id}")
            
            user = User.query.get(user_id)
            if not user:
                print(f"❌ DEBUG can_user_play: User not found")
                return False, "User not found"
            
            if user.self_excluded:
                print(f"❌ DEBUG can_user_play: User is self-excluded")
                return False, "User is self-excluded"
            
            if user.temp_break and user.break_until and user.break_until > datetime.utcnow():
                print(f"❌ DEBUG can_user_play: User is on temporary break until {user.break_until}")
                return False, "User is on a temporary break"
            
            print(f"✅ DEBUG can_user_play: User can play")
            return True, "User can play"
            
        except Exception as e:
            print(f"💥 DEBUG can_user_play: ERROR - {str(e)}")
            return False, f"Error checking user status: {str(e)}"

# Global instance
game_manager = GameIntegrationManager()
process_game_result = game_manager.process_game_result
def validate_bet_limits(game_id, bet_amount):
    """Standalone function to validate bet limits - called from external modules"""
    print(f"🔍 DEBUG validate_bet_limits (standalone): Game: {game_id}, Bet: {bet_amount}")
    return game_manager.validate_bet_limits(game_id, bet_amount)

def get_user_balance(user_id):
    """Standalone function to get user balance"""
    print(f"💰 DEBUG get_user_balance (standalone): User: {user_id}")
    return game_manager.get_user_balance(user_id)

def place_bet(user_id, game_id, bet_amount):
    """Standalone function to place bet"""
    print(f"🎯 DEBUG place_bet (standalone): User: {user_id}, Game: {game_id}, Bet: {bet_amount}")
    return game_manager.place_bet(user_id, game_id, bet_amount)

def record_win(user_id, game_id, bet_amount, win_amount, result_data=None):
    """Standalone function to record win"""
    print(f"🏆 DEBUG record_win (standalone): User: {user_id}, Game: {game_id}, Bet: {bet_amount}, Win: {win_amount}")
    return game_manager.record_win(user_id, game_id, bet_amount, win_amount, result_data)

def record_loss(user_id, game_id, bet_amount, result_data=None):
    """Standalone function to record loss"""
    print(f"💔 DEBUG record_loss (standalone): User: {user_id}, Game: {game_id}, Bet: {bet_amount}")
    return game_manager.record_loss(user_id, game_id, bet_amount, result_data)

# Make these functions available at module level
__all__ = [
    'validate_bet_limits',
    'get_user_balance', 
    'place_bet',
    'record_win',
    'record_loss',
    'process_game_result',  # Add this line
    'game_manager'
]

# Flask route handlers for game integration
def register_game_routes(app):
    """Register all game-related routes"""
    
    @app.route('/api/game/balance', methods=['GET'])
    @login_required
    def get_balance():
        """Get user's current balance"""
        print(f"🌐 DEBUG /api/game/balance: Request from user {current_user.id}")
        result = game_manager.get_user_balance(current_user.id)
        print(f"🌐 DEBUG /api/game/balance: Response - {result}")
        return jsonify(result)
    
    @app.route('/api/game/bet', methods=['POST'])
    @login_required
    def place_bet():
        """Place a bet for a game"""
        print(f"🌐 DEBUG /api/game/bet: Request from user {current_user.id}")
        data = request.get_json()
        
        if not data:
            print(f"❌ DEBUG /api/game/bet: No data provided")
            return jsonify({'success': False, 'error': 'No data provided'})
        
        game_id = data.get('game_id')
        bet_amount = data.get('bet_amount')
        
        print(f"🌐 DEBUG /api/game/bet: Data - Game: {game_id}, Bet: {bet_amount}")
        
        if not game_id or not bet_amount:
            print(f"❌ DEBUG /api/game/bet: Missing game_id or bet_amount")
            return jsonify({'success': False, 'error': 'Missing game_id or bet_amount'})
        
        try:
            bet_amount = float(bet_amount)
        except (ValueError, TypeError):
            print(f"❌ DEBUG /api/game/bet: Invalid bet amount: {bet_amount}")
            return jsonify({'success': False, 'error': 'Invalid bet amount'})
        
        # Check if user can play
        can_play, message = game_manager.can_user_play(current_user.id)
        if not can_play:
            print(f"❌ DEBUG /api/game/bet: User cannot play: {message}")
            return jsonify({'success': False, 'error': message})
        
        result = game_manager.place_bet(current_user.id, game_id, bet_amount)
        print(f"🌐 DEBUG /api/game/bet: Response - {result}")
        return jsonify(result)
    
    @app.route('/api/game/win', methods=['POST'])
    @login_required
    def record_win():
        """Record a game win"""
        print(f"🌐 DEBUG /api/game/win: Request from user {current_user.id}")
        data = request.get_json()
        
        if not data:
            print(f"❌ DEBUG /api/game/win: No data provided")
            return jsonify({'success': False, 'error': 'No data provided'})
        
        game_id = data.get('game_id')
        bet_amount = data.get('bet_amount')
        win_amount = data.get('win_amount')
        result_data = data.get('result_data')
        
        print(f"🌐 DEBUG /api/game/win: Data - Game: {game_id}, Bet: {bet_amount}, Win: {win_amount}")
        
        if not all([game_id, bet_amount, win_amount]):
            print(f"❌ DEBUG /api/game/win: Missing required fields")
            return jsonify({'success': False, 'error': 'Missing required fields'})
        
        try:
            bet_amount = float(bet_amount)
            win_amount = float(win_amount)
        except (ValueError, TypeError):
            print(f"❌ DEBUG /api/game/win: Invalid amount format")
            return jsonify({'success': False, 'error': 'Invalid amount format'})
        
        result = game_manager.record_win(current_user.id, game_id, bet_amount, win_amount, result_data)
        print(f"🌐 DEBUG /api/game/win: Response - {result}")
        return jsonify(result)
    
    @app.route('/api/game/lose', methods=['POST'])
    @login_required
    def record_loss():
        """Record a game loss"""
        print(f"🌐 DEBUG /api/game/lose: Request from user {current_user.id}")
        data = request.get_json()
        
        if not data:
            print(f"❌ DEBUG /api/game/lose: No data provided")
            return jsonify({'success': False, 'error': 'No data provided'})
        
        game_id = data.get('game_id')
        bet_amount = data.get('bet_amount')
        result_data = data.get('result_data')
        
        print(f"🌐 DEBUG /api/game/lose: Data - Game: {game_id}, Bet: {bet_amount}")
        
        if not all([game_id, bet_amount]):
            print(f"❌ DEBUG /api/game/lose: Missing required fields")
            return jsonify({'success': False, 'error': 'Missing required fields'})
        
        try:
            bet_amount = float(bet_amount)
        except (ValueError, TypeError):
            print(f"❌ DEBUG /api/game/lose: Invalid bet amount")
            return jsonify({'success': False, 'error': 'Invalid bet amount'})
        
        result = game_manager.record_loss(current_user.id, game_id, bet_amount, result_data)
        print(f"🌐 DEBUG /api/game/lose: Response - {result}")
        return jsonify(result)
    
    @app.route('/api/game/sessions', methods=['GET'])
    @login_required
    def get_sessions():
        """Get user's game session history"""
        game_id = request.args.get('game_id')
        limit = request.args.get('limit', 50, type=int)
        
        print(f"🌐 DEBUG /api/game/sessions: Request from user {current_user.id}, Game: {game_id}, Limit: {limit}")
        
        result = game_manager.get_game_session_history(current_user.id, game_id, limit)
        print(f"🌐 DEBUG /api/game/sessions: Response - Found {result.get('total_count', 0)} sessions")
        return jsonify(result)
    
    @app.route('/api/game/stats', methods=['GET'])
    @login_required
    def get_stats():
        """Get user's game statistics"""
        game_id = request.args.get('game_id')
        
        print(f"🌐 DEBUG /api/game/stats: Request from user {current_user.id}, Game: {game_id}")
        
        result = game_manager.get_user_stats(current_user.id, game_id)
        print(f"🌐 DEBUG /api/game/stats: Response - {result.get('success', False)}")
        return jsonify(result)
    
    @app.route('/api/game/validate_bet', methods=['POST'])
    @login_required
    def validate_bet():
        """Validate a bet amount against game limits"""
        print(f"🌐 DEBUG /api/game/validate_bet: Request from user {current_user.id}")
        data = request.get_json()
        
        if not data:
            print(f"❌ DEBUG /api/game/validate_bet: No data provided")
            return jsonify({'success': False, 'error': 'No data provided'})
        
        game_id = data.get('game_id')
        bet_amount = data.get('bet_amount')
        
        print(f"🌐 DEBUG /api/game/validate_bet: Data - Game: {game_id}, Bet: {bet_amount}")
        
        if not game_id or not bet_amount:
            print(f"❌ DEBUG /api/game/validate_bet: Missing game_id or bet_amount")
            return jsonify({'success': False, 'error': 'Missing game_id or bet_amount'})
        
        try:
            bet_amount = float(bet_amount)
        except (ValueError, TypeError):
            print(f"❌ DEBUG /api/game/validate_bet: Invalid bet amount")
            return jsonify({'success': False, 'error': 'Invalid bet amount'})
        
        is_valid, message = game_manager.validate_bet_limits(game_id, bet_amount)
        
        if is_valid:
            # Also check user balance
            balance_result = game_manager.get_user_balance(current_user.id)
            if balance_result['success']:
                can_afford = balance_result['balance'] >= bet_amount
                print(f"🌐 DEBUG /api/game/validate_bet: Validation result - Valid: {is_valid}, Can afford: {can_afford}")
                return jsonify({
                    'success': True,
                    'valid': is_valid and can_afford,
                    'message': 'Valid bet' if can_afford else 'Insufficient balance',
                    'can_afford': can_afford,
                    'current_balance': balance_result['balance']
                })
        
        print(f"🌐 DEBUG /api/game/validate_bet: Validation result - Valid: {is_valid}, Message: {message}")
        return jsonify({
            'success': True,
            'valid': is_valid,
            'message': message,
            'can_afford': False
        })