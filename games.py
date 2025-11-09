# games.py - FIXED IMPORTS
from flask import render_template, request, jsonify, session
from flask_login import login_required, current_user  # CORRECT IMPORT
from models import db, Game, GameSession, GameStat, CasinoWallet
import random
import time
from datetime import datetime
import os
import json
from bs4 import BeautifulSoup
import re
from flask import send_from_directory
def fix_game_asset_paths(game_dir, html_file, game_id):
    """Fix asset paths in the game HTML to use the game static route"""
    html_path = os.path.join(game_dir, html_file)
    
    try:
        with open(html_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Replace relative asset paths with game static routes
        patterns = [
            # CSS files
            (r'href="([^"/][^"]*\.css)"', f'href="/games/static/{game_id}/\\1"'),
            (r"href='([^'/][^']*\.css)'", f"href='/games/static/{game_id}/\\1'"),
            # JS files
            (r'src="([^"/][^"]*\.js)"', f'src="/games/static/{game_id}/\\1"'),
            (r"src='([^'/][^']*\.js)'", f"src='/games/static/{game_id}/\\1'"),
            # Images
            (r'src="([^"/][^"]*\.(png|jpg|jpeg|gif|svg|webp))"', f'src="/games/static/{game_id}/\\1"'),
            (r"src='([^'/][^']*\.(png|jpg|jpeg|gif|svg|webp))'", f"src='/games/static/{game_id}/\\1'"),
            # CSS background images
            (r'url\(([^)/][^)]*\.(png|jpg|jpeg|gif|svg|webp))\)', f'url(/games/static/{game_id}/\\1)'),
            (r"url\('([^)/][^)]*\.(png|jpg|jpeg|gif|svg|webp))'\)", f"url(/games/static/{game_id}/\\1)"),
            (r'url\("([^)/][^)]*\.(png|jpg|jpeg|gif|svg|webp))"\)', f'url(/games/static/{game_id}/\\1)')
        ]
        
        for pattern, replacement in patterns:
            content = re.sub(pattern, replacement, content)
        
        # Write updated content back
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return True
    except Exception as e:
        print(f"Error fixing asset paths: {e}")
        return False
def extract_assets_and_content(html_content, game_id):
        """Extract CSS, JS files and the main content from game HTML"""
        
        
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Extract CSS files
        css_files = []
        for link in soup.find_all('link', rel='stylesheet'):
            href = link.get('href')
            if href and not href.startswith(('http://', 'https://')):
                css_files.append(href)
        
        # Extract JS files
        js_files = []
        for script in soup.find_all('script'):
            src = script.get('src')
            if src and not src.startswith(('http://', 'https://')):
                js_files.append(src)
        
        # Remove existing CSS and JS tags from the content
        for tag in soup.find_all(['link', 'script']):
            if tag.get('src') or tag.get('href'):
                tag.decompose()
        
        # Also remove style and script tags with content
        for tag in soup.find_all(['style', 'script']):
            if not tag.get('src'):
                tag.decompose()
        
        # Get the clean content
        body_content = soup.find('body')
        if body_content:
            game_content = str(body_content)
        else:
            game_content = str(soup)
        
        return css_files, js_files, game_content
def inject_game_data(html_content, user, wallet, game):
        """Inject user data and game configuration into the game HTML"""
        
        # Create a JavaScript configuration object
        game_config = {
            'user': {
                'id': user.id,
                'username': user.username,
                'balance': wallet.casino_chips
            },
            'game': {
                'id': game.id,
                'name': game.name,
                'min_bet': game.min_bet,
                'max_bet': game.max_bet,
                'rtp': game.rtp
            },
            'api_endpoints': {
                'balance': '/api/game/balance',
                'bet': '/api/game/bet',
                'win': '/api/game/win',
                'lose': '/api/game/lose',
                'spin': '/api/game/spin'
            }
        }
        
        # Convert to JSON
        config_json = json.dumps(game_config)
        
        # Create injection script
        injection_script = f"""
        <!-- Casino Game Integration -->
        <script>
        window.casinoConfig = {config_json};
        
        // Casino Game Integration Class
        class CasinoGameIntegration {{
            constructor(gameId) {{
                this.gameId = gameId;
                this.baseUrl = '/api/game';
            }}

            async getBalance() {{
                try {{
                    const response = await fetch(`${{this.baseUrl}}/balance`);
                    const data = await response.json();
                    return data;
                }} catch (error) {{
                    console.error('Error getting balance:', error);
                    return {{ success: false, error: 'Network error' }};
                }}
            }}

            async placeBet(betAmount) {{
                try {{
                    const response = await fetch(`${{this.baseUrl}}/bet`, {{
                        method: 'POST',
                        headers: {{
                            'Content-Type': 'application/json',
                        }},
                        body: JSON.stringify({{
                            game_id: this.gameId,
                            bet_amount: betAmount
                        }})
                    }});
                    return await response.json();
                }} catch (error) {{
                    console.error('Error placing bet:', error);
                    return {{ success: false, error: 'Network error' }};
                }}
            }}

            async recordWin(betAmount, winAmount, resultData = null) {{
                try {{
                    const response = await fetch(`${{this.baseUrl}}/win`, {{
                        method: 'POST',
                        headers: {{
                            'Content-Type': 'application/json',
                        }},
                        body: JSON.stringify({{
                            game_id: this.gameId,
                            bet_amount: betAmount,
                            win_amount: winAmount,
                            result_data: resultData
                        }})
                    }});
                    return await response.json();
                }} catch (error) {{
                    console.error('Error recording win:', error);
                    return {{ success: false, error: 'Network error' }};
                }}
            }}

            async recordLoss(betAmount, resultData = null) {{
                try {{
                    const response = await fetch(`${{this.baseUrl}}/lose`, {{
                        method: 'POST',
                        headers: {{
                            'Content-Type': 'application/json',
                        }},
                        body: JSON.stringify({{
                            game_id: this.gameId,
                            bet_amount: betAmount,
                            result_data: resultData
                        }})
                    }});
                    return await response.json();
                }} catch (error) {{
                    console.error('Error recording loss:', error);
                    return {{ success: false, error: 'Network error' }};
                }}
            }}

            async spin(betAmount, winAmount, resultData = null) {{
                try {{
                    const response = await fetch(`${{this.baseUrl}}/spin`, {{
                        method: 'POST',
                        headers: {{
                            'Content-Type': 'application/json',
                        }},
                        body: JSON.stringify({{
                            game_id: this.gameId,
                            bet_amount: betAmount,
                            win_amount: winAmount,
                            result_data: resultData
                        }})
                    }});
                    return await response.json();
                }} catch (error) {{
                    console.error('Error processing spin:', error);
                    return {{ success: false, error: 'Network error' }};
                }}
            }}

            // Helper to update UI with new balance
            updateBalanceDisplay(newBalance) {{
                const balanceElements = document.querySelectorAll('.balance-display, .chip-balance, .user-balance, [data-balance]');
                balanceElements.forEach(element => {{
                    element.textContent = newBalance.toFixed(2);
                }});
            }}
        }}

        // Global instance
        window.casinoGame = new CasinoGameIntegration('{game.id}');
        
        // Initialize with current balance
        document.addEventListener('DOMContentLoaded', async function() {{
            const balanceResult = await window.casinoGame.getBalance();
            if (balanceResult.success) {{
                window.casinoGame.updateBalanceDisplay(balanceResult.balance);
            }}
            
            // Dispatch event that game is ready
            document.dispatchEvent(new Event('casinoGameReady'));
        }});
        </script>
        """
        
        # Inject the script before the closing </head> tag
        if '</head>' in html_content:
            return html_content.replace('</head>', injection_script + '</head>')
        else:
            # If no head tag, inject at the beginning
            return injection_script + html_content

def init_games_routes(app):
    """Initialize all game routes"""

    @app.route('/play/<game_id>')
    @login_required
    def play_game(game_id):
        """Game play page for uploaded games"""
        try:
            casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
            game = Game.query.filter_by(id=game_id, is_active=True).first()
            
            if not game:
                return render_template('game_error.html', error="Game not found")
            
            if not casino_wallet:
                return render_template('game_error.html', error="Wallet not found")
                
            if casino_wallet.casino_chips < game.min_bet:
                return render_template('game_error.html', 
                                    error=f"You need at least {game.min_bet} chips to play this game. You have {casino_wallet.casino_chips} chips.")
            
            # Check if this is an uploaded game with game files
            if game.game_files_path and game.template_file:
                # Serve the uploaded game from its directory
                game_dir = game.game_files_path
                main_file = game.template_file
                
                # Construct the full path to the game's main HTML file
                game_html_path = os.path.join(game_dir, main_file)
                
                if os.path.exists(game_html_path):
                    # Read the game HTML file
                    with open(game_html_path, 'r', encoding='utf-8') as f:
                        game_html = f.read()
                    
                    # Extract CSS and JS from the game HTML
                    css_files, js_files, game_content = extract_assets_and_content(game_html, game_id)
                    
                    # Render within base.html template
                    return render_template('game_wrapper.html',
                                        user=current_user,
                                        wallet=casino_wallet,
                                        game=game,
                                        game_content=game_content,
                                        css_files=css_files,
                                        js_files=js_files,
                                        game_id=game_id)
                else:
                    return render_template('game_error.html', 
                                        error=f"Game file not found: {main_file}")
            
            # Fallback to template system for built-in games
            template_path = f'games/{game.template_file}' if game.template_file else f'games/{game_id}.html'
            
            return render_template(template_path,
                                user=current_user,
                                wallet=casino_wallet,
                                game=game)
                                
        except Exception as e:
            print(f"Error in play_game route: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return render_template('game_error.html', error="Unable to load game")

    

    
    # === SLOTS GAME ===
    @app.route('/api/games/slots/spin', methods=['POST'])
    @login_required
    def slots_spin():
        """Handle slot machine spin"""
        try:
            data = request.get_json()
            bet_amount = float(data.get('bet', 10))
            
            casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
            if not casino_wallet:
                return jsonify({'success': False, 'error': 'Wallet not found'})
            
            if casino_wallet.casino_chips < bet_amount:
                return jsonify({'success': False, 'error': 'Insufficient chips'})
            
            # Deduct bet
            casino_wallet.casino_chips -= bet_amount
            
            # Generate random slots result
            symbols = ['🍒', '🍋', '🍊', '🍇', '🔔', '💎', '7️⃣', '🌟']
            reels = [
                random.choice(symbols),
                random.choice(symbols), 
                random.choice(symbols)
            ]
            
            # Calculate win
            win_multiplier = 0
            if reels[0] == reels[1] == reels[2]:
                # Three of a kind
                symbol_index = symbols.index(reels[0])
                win_multiplier = [2, 3, 4, 5, 10, 25, 50, 100][symbol_index]
            elif reels[0] == reels[1] or reels[1] == reels[2]:
                # Two of a kind
                win_multiplier = 1
            
            win_amount = bet_amount * win_multiplier
            casino_wallet.casino_chips += win_amount
            
            # Record game session
            game_session = GameSession(
                user_id=current_user.id,
                game_id='slots',
                bet_amount=bet_amount,
                win_amount=win_amount,
                result_data={'reels': reels, 'multiplier': win_multiplier}
            )
            db.session.add(game_session)
            
            # Update game stats
            update_game_stats(current_user.id, 'slots', bet_amount, win_amount, win_amount > 0)
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'reels': reels,
                'bet': bet_amount,
                'win': win_amount,
                'multiplier': win_multiplier,
                'new_balance': casino_wallet.casino_chips,
                'is_win': win_amount > 0
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)})

    # === DICE GAME ===
    @app.route('/api/games/dice/roll', methods=['POST'])
    @login_required
    def dice_roll():
        """Handle dice roll"""
        try:
            data = request.get_json()
            bet_amount = float(data.get('bet', 5))
            prediction = int(data.get('prediction', 7))  # Predict over/under 7
            
            casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
            if not casino_wallet:
                return jsonify({'success': False, 'error': 'Wallet not found'})
            
            if casino_wallet.casino_chips < bet_amount:
                return jsonify({'success': False, 'error': 'Insufficient chips'})
            
            # Deduct bet
            casino_wallet.casino_chips -= bet_amount
            
            # Roll two dice
            dice1 = random.randint(1, 6)
            dice2 = random.randint(1, 6)
            total = dice1 + dice2
            
            # Determine win
            is_win = False
            win_multiplier = 1.8  # Standard dice game multiplier
            
            if prediction >= 7 and total >= 7:
                is_win = True
            elif prediction < 7 and total < 7:
                is_win = True
            
            # Special win for doubles
            if dice1 == dice2:
                win_multiplier = 2.5
                is_win = True
            
            win_amount = bet_amount * win_multiplier if is_win else 0
            casino_wallet.casino_chips += win_amount
            
            # Record game session
            game_session = GameSession(
                user_id=current_user.id,
                game_id='dice',
                bet_amount=bet_amount,
                win_amount=win_amount,
                result_data={'dice': [dice1, dice2], 'total': total, 'prediction': prediction}
            )
            db.session.add(game_session)
            
            # Update game stats
            update_game_stats(current_user.id, 'dice', bet_amount, win_amount, is_win)
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'dice': [dice1, dice2],
                'total': total,
                'bet': bet_amount,
                'win': win_amount,
                'multiplier': win_multiplier,
                'new_balance': casino_wallet.casino_chips,
                'is_win': is_win,
                'prediction': prediction
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)})
    @app.route('/games/static/<game_id>/<path:filename>')
    def serve_game_static(game_id, filename):
        """Serve static files for uploaded games"""
        try:
            game = Game.query.filter_by(id=game_id).first()
            if not game or not game.game_files_path:
                return "File not found", 404
            
            # Security check: ensure the requested file is within the game directory
            game_dir = os.path.abspath(game.game_files_path)
            requested_path = os.path.abspath(os.path.join(game_dir, filename))
            
            if not requested_path.startswith(game_dir):
                return "Access denied", 403
            
            # Set appropriate cache headers
            response = send_from_directory(game_dir, filename)
            
            # Cache static assets for 1 hour
            if any(filename.endswith(ext) for ext in ['.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.svg']):
                response.headers['Cache-Control'] = 'public, max-age=3600'
            
            return response
        except Exception as e:
            print(f"Error serving game static file: {e}")
            return "File not found", 404
    # === BLACKJACK GAME ===
    @app.route('/api/games/blackjack/start', methods=['POST'])
    @login_required
    def blackjack_start():
        """Start a new Blackjack game"""
        try:
            bet_amount = float(request.get_json().get('bet', 25))
            
            casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
            if not casino_wallet:
                return jsonify({'success': False, 'error': 'Wallet not found'})
            
            if casino_wallet.casino_chips < bet_amount:
                return jsonify({'success': False, 'error': 'Insufficient chips'})
            
            # Deduct bet
            casino_wallet.casino_chips -= bet_amount
            
            # Initialize game state
            deck = create_deck()
            random.shuffle(deck)
            
            player_hand = [deck.pop(), deck.pop()]
            dealer_hand = [deck.pop(), deck.pop()]
            
            game_state = {
                'deck': deck,
                'player_hand': player_hand,
                'dealer_hand': dealer_hand,
                'player_score': calculate_hand_value(player_hand),
                'dealer_score': calculate_hand_value([dealer_hand[0]]),  # Only show first card
                'bet_amount': bet_amount,
                'game_over': False,
                'result': None
            }
            
            session['blackjack_game'] = game_state
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'game_state': sanitize_blackjack_state(game_state),
                'new_balance': casino_wallet.casino_chips
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)})

    @app.route('/api/games/blackjack/hit', methods=['POST'])
    @login_required
    def blackjack_hit():
        """Player hits in Blackjack"""
        try:
            game_state = session.get('blackjack_game')
            if not game_state:
                return jsonify({'success': False, 'error': 'No active game'})
            
            # Deal card to player
            card = game_state['deck'].pop()
            game_state['player_hand'].append(card)
            game_state['player_score'] = calculate_hand_value(game_state['player_hand'])
            
            # Check if player busts
            if game_state['player_score'] > 21:
                game_state['game_over'] = True
                game_state['result'] = 'dealer_win'
                
                # Record loss
                record_blackjack_result(game_state, 0)
            
            session['blackjack_game'] = game_state
            
            return jsonify({
                'success': True,
                'game_state': sanitize_blackjack_state(game_state),
                'new_card': card
            })
            
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})

    @app.route('/api/games/blackjack/stand', methods=['POST'])
    @login_required
    def blackjack_stand():
        """Player stands in Blackjack"""
        try:
            game_state = session.get('blackjack_game')
            if not game_state:
                return jsonify({'success': False, 'error': 'No active game'})
            
            # Dealer plays
            while calculate_hand_value(game_state['dealer_hand']) < 17:
                card = game_state['deck'].pop()
                game_state['dealer_hand'].append(card)
            
            game_state['dealer_score'] = calculate_hand_value(game_state['dealer_hand'])
            game_state['game_over'] = True
            
            # Determine winner
            player_score = game_state['player_score']
            dealer_score = game_state['dealer_score']
            
            if dealer_score > 21 or player_score > dealer_score:
                game_state['result'] = 'player_win'
                win_amount = game_state['bet_amount'] * 2  # Even money
                record_blackjack_result(game_state, win_amount)
            elif player_score < dealer_score:
                game_state['result'] = 'dealer_win'
                record_blackjack_result(game_state, 0)
            else:
                game_state['result'] = 'push'
                win_amount = game_state['bet_amount']  # Return bet
                record_blackjack_result(game_state, win_amount)
            
            session['blackjack_game'] = game_state
            
            return jsonify({
                'success': True,
                'game_state': sanitize_blackjack_state(game_state, show_all=True)
            })
            
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})

    # === HELPER FUNCTIONS ===
    def update_game_stats(user_id, game_id, bet_amount, win_amount, is_win):
        """Update game statistics for a user"""
        try:
            stats = GameStat.query.filter_by(user_id=user_id, game_id=game_id).first()
            
            if not stats:
                stats = GameStat(user_id=user_id, game_id=game_id)
                db.session.add(stats)
            
            stats.total_plays += 1
            stats.total_wagered += bet_amount
            stats.total_won += win_amount
            
            if is_win:
                stats.total_wins += 1
            
        except Exception as e:
            print(f"Error updating game stats: {e}")

    def create_deck():
        """Create a standard deck of cards"""
        suits = ['♥', '♦', '♣', '♠']
        ranks = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
        return [f"{rank}{suit}" for suit in suits for rank in ranks]

    def calculate_hand_value(hand):
        """Calculate the value of a blackjack hand"""
        value = 0
        aces = 0
        
        for card in hand:
            rank = card[:-1]  # Remove suit
            if rank in ['J', 'Q', 'K']:
                value += 10
            elif rank == 'A':
                value += 11
                aces += 1
            else:
                value += int(rank)
        
        # Adjust for aces
        while value > 21 and aces > 0:
            value -= 10
            aces -= 1
            
        return value

    def sanitize_blackjack_state(game_state, show_all=False):
        """Sanitize blackjack game state for client"""
        sanitized = game_state.copy()
        if not show_all:
            # Only show dealer's first card
            sanitized['dealer_hand'] = [game_state['dealer_hand'][0]] + ['🂠'] * (len(game_state['dealer_hand']) - 1)
            sanitized['dealer_score'] = calculate_hand_value([game_state['dealer_hand'][0]])
        return sanitized

    def record_blackjack_result(game_state, win_amount):
        """Record blackjack game result"""
        try:
            casino_wallet = CasinoWallet.query.filter_by(user_id=current_user.id).first()
            if casino_wallet:
                casino_wallet.casino_chips += win_amount
                
                # Record game session
                game_session = GameSession(
                    user_id=current_user.id,
                    game_id='blackjack',
                    bet_amount=game_state['bet_amount'],
                    win_amount=win_amount,
                    result_data=game_state
                )
                db.session.add(game_session)
                
                # Update game stats
                update_game_stats(current_user.id, 'blackjack', game_state['bet_amount'], win_amount, win_amount > 0)
                
                db.session.commit()
        except Exception as e:
            print(f"Error recording blackjack result: {e}")

    print("✅ Game routes initialized successfully")