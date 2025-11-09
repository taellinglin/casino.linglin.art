# game_admin.py
from flask import render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from models import db, Game, GameStat, GameConfig
from datetime import datetime
import json
import os
import zipfile
import shutil
from werkzeug.utils import secure_filename

# Add these constants
UPLOAD_FOLDER = 'static/games'
ALLOWED_EXTENSIONS = {'zip'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_game_files(zip_path, game_id):
    """Extract game files from zip and organize them"""
    try:
        # Create game directory
        game_dir = os.path.join(UPLOAD_FOLDER, game_id)
        if os.path.exists(game_dir):
            shutil.rmtree(game_dir)
        os.makedirs(game_dir, exist_ok=True)
        
        # Extract zip file
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(game_dir)
        
        # Look for main files and organize
        html_file = find_main_html(game_dir)
        
        return {
            'success': True,
            'game_dir': game_dir,
            'html_file': html_file
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}

def find_main_html(game_dir):
    """Find the main HTML file in the extracted game files"""
    html_files = []
    for root, dirs, files in os.walk(game_dir):
        for file in files:
            if file.endswith('.html'):
                html_files.append(os.path.relpath(os.path.join(root, file), game_dir))
    
    # Priority order for main HTML file
    priority_files = ['index.html', 'game.html', 'main.html']
    for priority_file in priority_files:
        if priority_file in html_files:
            return priority_file
    
    # Return first HTML file found
    return html_files[0] if html_files else None
# Add this function to game_admin.py (place it near the top with other helper functions)
def create_game_integration_template(game_id, game_dir):
    """Create a JavaScript integration template for the game"""
    template = f"""
// Game Integration for {game_id}
const casinoGame = new CasinoGameIntegration('{game_id}');

// Initialize game with current balance
async function initGame() {{
    const balanceResult = await casinoGame.getBalance();
    if (balanceResult.success) {{
        updateBalanceDisplay(balanceResult.balance);
    }}
}}

// Example bet function
async function placeGameBet(amount) {{
    return await casinoGame.placeBet(amount);
}}

// Example win function  
async function recordGameWin(betAmount, winAmount, resultData) {{
    return await casinoGame.recordWin(betAmount, winAmount, resultData);
}}

// Example loss function
async function recordGameLoss(betAmount, resultData) {{
    return await casinoGame.recordLoss(betAmount, resultData);
}}

// Update balance display
function updateBalanceDisplay(balance) {{
    casinoGame.updateBalanceDisplay(balance);
}}

// Load integration when page loads
document.addEventListener('DOMContentLoaded', initGame);
"""
    
    # Save integration file
    integration_file = os.path.join(game_dir, 'casino-integration.js')
    with open(integration_file, 'w') as f:
        f.write(template)
    
    return integration_file

# Also add this helper function to inject the integration script into HTML files
def inject_integration_script(game_dir, html_file):
    """Inject the integration script into the main HTML file"""
    html_path = os.path.join(game_dir, html_file)
    
    try:
        with open(html_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Add the integration script before closing </body> tag
        integration_script = '''
    <!-- Casino Game Integration -->
    <script src="/static/js/game-integration.js"></script>
    <script src="casino-integration.js"></script>
</body>'''
        
        if '</body>' in content:
            updated_content = content.replace('</body>', integration_script)
        else:
            # If no body tag, append before closing html
            integration_script = integration_script.replace('</body>', '')
            if '</html>' in content:
                updated_content = content.replace('</html>', f'{integration_script}\n</html>')
            else:
                # Just append at the end
                updated_content = content + f'\n{integration_script}'
        
        # Write updated content back
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(updated_content)
        
        return True
    except Exception as e:
        print(f"Error injecting integration script: {e}")
        return False
def init_games_admin_routes(app):
    """Initialize game administration routes"""
    
    def admin_required(f):
        """Decorator to require admin privileges"""
        from functools import wraps
        
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated or not getattr(current_user, 'is_admin', False):
                flash('Administrator access required.', 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function

    @app.route('/admin/games')
    @login_required
    @admin_required
    def admin_games():
        """Game management page"""
        if not current_user.is_admin:
            return redirect(url_for('dashboard'))
        
        try:
            # Get all games
            games = Game.query.all()
            
            # Calculate statistics for the dashboard
            total_games = len(games)
            active_games = len([g for g in games if g.is_active])
            
            # Calculate total wagered from game stats
            total_wagered_result = db.session.query(db.func.sum(GameStat.total_wagered)).scalar()
            total_wagered = total_wagered_result if total_wagered_result else 0.0
            
            # Calculate average RTP
            total_rtp = sum(game.rtp for game in games if game.rtp) 
            average_rtp = total_rtp / len(games) if games else 0.0
            
            # Get game statistics with actual RTP calculations
            game_stats = db.session.query(
                GameStat.game_id,
                Game.name,
                Game.rtp,
                db.func.sum(GameStat.total_plays).label('total_plays'),
                db.func.sum(GameStat.total_wagered).label('total_wagered'),
                db.func.sum(GameStat.total_won).label('total_won')
            ).join(Game, GameStat.game_id == Game.id).group_by(
                GameStat.game_id, Game.name, Game.rtp
            ).all()
            
            # Format game stats for template
            formatted_game_stats = []
            for stat in game_stats:
                actual_rtp = (stat.total_won / stat.total_wagered * 100) if stat.total_wagered > 0 else 0
                formatted_game_stats.append({
                    'game_id': stat.game_id,
                    'name': stat.name,
                    'rtp': stat.rtp,
                    'total_plays': stat.total_plays,
                    'total_wagered': stat.total_wagered,
                    'total_won': stat.total_won,
                    'actual_rtp': actual_rtp
                })
            
            return render_template('admin/games.html',
                                games=games,
                                game_stats=formatted_game_stats,
                                total_games=total_games,
                                active_games=active_games,
                                total_wagered=total_wagered,
                                average_rtp=average_rtp)
                                
        except Exception as e:
            print(f"Error in admin_games route: {e}")
            # Fallback with safe defaults
            return render_template('admin/games.html',
                                games=[],
                                game_stats=[],
                                total_games=0,
                                active_games=0,
                                total_wagered=0.0,
                                average_rtp=0.0)

    

    # Now update the admin_add_game function:
    @app.route('/admin/games/add', methods=['GET', 'POST'])
    @login_required
    @admin_required
    def admin_add_game():
        """Add a new game with file upload"""
        if request.method == 'POST':
            try:
                # Get form data
                game_id = request.form.get('game_id', '').strip().lower().replace(' ', '_')
                name = request.form.get('name', '').strip()
                description = request.form.get('description', '').strip()
                icon = request.form.get('icon', '🎮')
                min_bet = float(request.form.get('min_bet', 5))
                max_bet = float(request.form.get('max_bet', 1000))
                rtp = float(request.form.get('rtp', 95.0))
                category = request.form.get('category', 'slots')
                version = request.form.get('version', '1.0.0')
                is_active = 'is_active' in request.form
                
                # Validate required fields
                if not game_id or not name:
                    flash('Game ID and Name are required.', 'error')
                    return redirect(request.url)
                
                # Check if game ID already exists
                existing_game = Game.query.filter_by(id=game_id).first()
                if existing_game:
                    flash('Game ID already exists. Please choose a different one.', 'error')
                    return redirect(request.url)
                
                # Handle file upload
                game_files_path = None
                template_file = None
                
                if 'game_files' in request.files:
                    file = request.files['game_files']
                    if file and file.filename != '' and allowed_file(file.filename):
                        if file.content_length > MAX_FILE_SIZE:
                            flash('File size too large. Maximum 16MB allowed.', 'error')
                            return redirect(request.url)
                        
                        # Save uploaded file
                        filename = secure_filename(f"{game_id}.zip")
                        upload_path = os.path.join(UPLOAD_FOLDER, 'uploads')
                        os.makedirs(upload_path, exist_ok=True)
                        file_path = os.path.join(upload_path, filename)
                        file.save(file_path)
                        
                        # Extract and process game files
                        extraction_result = extract_game_files(file_path, game_id)
                        if extraction_result['success']:
                            game_files_path = extraction_result['game_dir']
                            template_file = extraction_result['html_file']
                            
                            # ✅ ADDED: Create integration template and inject into game
                            try:
                                # Create the integration JavaScript file
                                integration_file = create_game_integration_template(game_id, game_files_path)
                                
                                # Inject the integration script into the main HTML file
                                if template_file:
                                    inject_integration_script(game_files_path, template_file)
                                    print(f"✅ Integration injected into {template_file}")
                                
                                print(f"✅ Game integration files created for {game_id}")
                            except Exception as integration_error:
                                print(f"⚠️ Integration setup warning: {integration_error}")
                                # Don't fail the upload if integration setup has issues
                            
                        else:
                            flash(f'Error extracting game files: {extraction_result["error"]}', 'error')
                            return redirect(request.url)
                        
                        # Clean up uploaded zip
                        os.remove(file_path)
                    elif file and file.filename != '':
                        flash('Only ZIP files are allowed.', 'error')
                        return redirect(request.url)
                
                # Create new game
                new_game = Game(
                    id=game_id,
                    name=name,
                    description=description,
                    icon=icon,
                    min_bet=min_bet,
                    max_bet=max_bet,
                    rtp=rtp,
                    category=category,
                    version=version,
                    is_active=is_active,
                    template_file=template_file,
                    game_files_path=game_files_path,
                    created_by=current_user.id,
                    created_at=datetime.utcnow()
                )
                
                db.session.add(new_game)
                db.session.commit()
                
                flash(f'Game "{name}" added successfully!', 'success')
                return redirect(url_for('admin_games'))
                
            except ValueError as e:
                flash('Invalid number format for bet amounts or RTP.', 'error')
                return redirect(request.url)
            except Exception as e:
                db.session.rollback()
                flash(f'Error adding game: {str(e)}', 'error')
                return redirect(request.url)
        
        # GET request - show add game form
        return render_template('admin/add_game.html', user=current_user)

    @app.route('/admin/games/edit/<game_id>', methods=['GET', 'POST'])
    @login_required
    @admin_required
    def admin_edit_game(game_id):
        """Edit an existing game"""
        game = Game.query.filter_by(id=game_id).first_or_404()
        
        if request.method == 'POST':
            try:
                # Get form data
                game.name = request.form.get('name', game.name).strip()
                game.description = request.form.get('description', game.description).strip()
                game.icon = request.form.get('icon', game.icon)
                game.min_bet = float(request.form.get('min_bet', game.min_bet))
                game.max_bet = float(request.form.get('max_bet', game.max_bet))
                game.rtp = float(request.form.get('rtp', game.rtp))
                game.category = request.form.get('category', game.category)
                game.version = request.form.get('version', game.version)
                game.is_active = 'is_active' in request.form
                game.updated_by = current_user.id
                game.updated_at = datetime.utcnow()
                
                # Handle file upload for update
                if 'game_files' in request.files:
                    file = request.files['game_files']
                    if file and file.filename != '' and allowed_file(file.filename):
                        if file.content_length > MAX_FILE_SIZE:
                            flash('File size too large. Maximum 16MB allowed.', 'error')
                            return redirect(request.url)
                        
                        # Save uploaded file
                        filename = secure_filename(f"{game_id}.zip")
                        upload_path = os.path.join(UPLOAD_FOLDER, 'uploads')
                        os.makedirs(upload_path, exist_ok=True)
                        file_path = os.path.join(upload_path, filename)
                        file.save(file_path)
                        
                        # Extract and process game files
                        extraction_result = extract_game_files(file_path, game_id)
                        if extraction_result['success']:
                            game.game_files_path = extraction_result['game_dir']
                            game.template_file = extraction_result['html_file']
                        else:
                            flash(f'Error extracting game files: {extraction_result["error"]}', 'error')
                            return redirect(request.url)
                        
                        # Clean up uploaded zip
                        os.remove(file_path)
                    elif file and file.filename != '':
                        flash('Only ZIP files are allowed.', 'error')
                        return redirect(request.url)
                
                db.session.commit()
                
                flash(f'Game "{game.name}" updated successfully!', 'success')
                return redirect(url_for('admin_games'))
                
            except ValueError as e:
                flash('Invalid number format for bet amounts or RTP.', 'error')
                return redirect(request.url)
            except Exception as e:
                db.session.rollback()
                flash(f'Error updating game: {str(e)}', 'error')
                return redirect(request.url)
        
        return render_template('admin/edit_game.html', game=game, user=current_user)

    @app.route('/admin/games/delete/<game_id>', methods=['POST'])
    @login_required
    @admin_required
    def admin_delete_game(game_id):
        """Delete a game"""
        try:
            game = Game.query.filter_by(id=game_id).first_or_404()
            game_name = game.name
            
            # Check if there are any game stats for this game
            stats_count = GameStat.query.filter_by(game_id=game_id).count()
            if stats_count > 0:
                return jsonify({
                    'success': False,
                    'error': f'Cannot delete game "{game_name}" because it has {stats_count} player statistics records. Archive the game instead.'
                })
            
            # Delete game files if they exist
            if game.game_files_path and os.path.exists(game.game_files_path):
                shutil.rmtree(game.game_files_path)
            
            db.session.delete(game)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': f'Game "{game_name}" deleted successfully!'
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({
                'success': False,
                'error': f'Error deleting game: {str(e)}'
            })

    @app.route('/admin/games/toggle/<game_id>', methods=['POST'])
    @login_required
    @admin_required
    def admin_toggle_game(game_id):
        """Toggle game active status"""
        try:
            game = Game.query.filter_by(id=game_id).first_or_404()
            game.is_active = not game.is_active
            game.updated_by = current_user.id
            game.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            status = "activated" if game.is_active else "deactivated"
            return jsonify({
                'success': True,
                'message': f'Game "{game.name}" {status} successfully!',
                'is_active': game.is_active
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({
                'success': False,
                'error': f'Error toggling game: {str(e)}'
            })

    @app.route('/admin/games/duplicate/<game_id>', methods=['POST'])
    @login_required
    @admin_required
    def admin_duplicate_game(game_id):
        """Duplicate an existing game"""
        try:
            original_game = Game.query.filter_by(id=game_id).first_or_404()
            
            # Create new game ID
            base_id = original_game.id
            counter = 1
            new_id = f"{base_id}_{counter}"
            
            while Game.query.filter_by(id=new_id).first():
                counter += 1
                new_id = f"{base_id}_{counter}"
            
            # Create duplicate game
            duplicate_game = Game(
                id=new_id,
                name=f"{original_game.name} (Copy)",
                description=original_game.description,
                icon=original_game.icon,
                min_bet=original_game.min_bet,
                max_bet=original_game.max_bet,
                rtp=original_game.rtp,
                category=original_game.category,
                is_active=False,  # Keep duplicate inactive by default
                template_file=original_game.template_file,
                game_files_path=None,  # Don't duplicate files
                created_by=current_user.id,
                created_at=datetime.utcnow()
            )
            
            db.session.add(duplicate_game)
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': f'Game "{original_game.name}" duplicated successfully!',
                'new_game_id': new_id
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({
                'success': False,
                'error': f'Error duplicating game: {str(e)}'
            })

    @app.route('/admin/games/bulk-action', methods=['POST'])
    @login_required
    @admin_required
    def admin_bulk_action():
        """Perform bulk actions on games"""
        try:
            data = request.get_json()
            action = data.get('action')
            game_ids = data.get('game_ids', [])
            
            if not game_ids:
                return jsonify({'success': False, 'error': 'No games selected'})
            
            games = Game.query.filter(Game.id.in_(game_ids)).all()
            
            if action == 'activate':
                for game in games:
                    game.is_active = True
                    game.updated_by = current_user.id
                    game.updated_at = datetime.utcnow()
                message = f'Activated {len(games)} games'
                
            elif action == 'deactivate':
                for game in games:
                    game.is_active = False
                    game.updated_by = current_user.id
                    game.updated_at = datetime.utcnow()
                message = f'Deactivated {len(games)} games'
                
            elif action == 'delete':
                # Check for game stats before deletion
                for game in games:
                    stats_count = GameStat.query.filter_by(game_id=game.id).count()
                    if stats_count > 0:
                        return jsonify({
                            'success': False,
                            'error': f'Cannot delete "{game.name}" - it has player statistics'
                        })
                
                for game in games:
                    # Delete game files if they exist
                    if game.game_files_path and os.path.exists(game.game_files_path):
                        shutil.rmtree(game.game_files_path)
                    db.session.delete(game)
                message = f'Deleted {len(games)} games'
                
            else:
                return jsonify({'success': False, 'error': 'Invalid action'})
            
            db.session.commit()
            return jsonify({'success': True, 'message': message})
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)})

    @app.route('/admin/games/export')
    @login_required
    @admin_required
    def admin_export_games():
        """Export games data as JSON"""
        try:
            games = Game.query.all()
            games_data = []
            
            for game in games:
                games_data.append({
                    'id': game.id,
                    'name': game.name,
                    'description': game.description,
                    'icon': game.icon,
                    'min_bet': game.min_bet,
                    'max_bet': game.max_bet,
                    'rtp': game.rtp,
                    'category': game.category,
                    'is_active': game.is_active,
                    'template_file': game.template_file,
                    'version': game.version,
                    'created_at': game.created_at.isoformat() if game.created_at else None,
                    'updated_at': game.updated_at.isoformat() if game.updated_at else None
                })
            
            return jsonify({
                'success': True,
                'games': games_data,
                'exported_at': datetime.utcnow().isoformat(),
                'total_games': len(games_data)
            })
            
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})
    # Add to game_admin.py
    @app.route('/admin/games/config/<game_id>', methods=['GET', 'POST'])
    @login_required
    @admin_required
    def admin_game_config(game_id):
        """Configure game settings and endpoints"""
        game = Game.query.filter_by(id=game_id).first_or_404()
        config = GameConfig.query.filter_by(game_id=game_id).first()
        
        if not config:
            # Create default config if it doesn't exist
            config = GameConfig(game_id=game_id)
            db.session.add(config)
            db.session.commit()
        
        if request.method == 'POST':
            try:
                # Update endpoints
                config.win_endpoint = request.form.get('win_endpoint', '/api/game/win')
                config.lose_endpoint = request.form.get('lose_endpoint', '/api/game/lose')
                config.spin_endpoint = request.form.get('spin_endpoint', '/api/game/spin')
                config.bet_endpoint = request.form.get('bet_endpoint', '/api/game/bet')
                
                # Update payout settings
                config.base_multiplier = float(request.form.get('base_multiplier', 1.0))
                config.max_win_multiplier = float(request.form.get('max_win_multiplier', 100.0))
                config.house_edge = float(request.form.get('house_edge', 0.05))
                
                # Game-specific config
                config_data = {}
                for key in request.form:
                    if key.startswith('config_'):
                        config_key = key.replace('config_', '')
                        config_data[config_key] = request.form[key]
                
                config.config_data = config_data
                config.updated_at = datetime.utcnow()
                
                db.session.commit()
                flash('Game configuration updated successfully!', 'success')
                
            except Exception as e:
                db.session.rollback()
                flash(f'Error updating configuration: {str(e)}', 'error')
        
        return render_template('admin/game_config.html', 
                            game=game, 
                            config=config,
                            user=current_user)
    @app.route('/admin/games/import', methods=['POST'])
    @login_required
    @admin_required
    def admin_import_games():
        """Import games data from JSON"""
        try:
            if 'file' not in request.files:
                return jsonify({'success': False, 'error': 'No file provided'})
            
            file = request.files['file']
            if file.filename == '':
                return jsonify({'success': False, 'error': 'No file selected'})
            
            if not file.filename.endswith('.json'):
                return jsonify({'success': False, 'error': 'File must be JSON'})
            
            data = json.load(file)
            games_data = data.get('games', [])
            
            imported = 0
            updated = 0
            errors = []
            
            for game_data in games_data:
                try:
                    existing_game = Game.query.filter_by(id=game_data['id']).first()
                    
                    if existing_game:
                        # Update existing game
                        existing_game.name = game_data.get('name', existing_game.name)
                        existing_game.description = game_data.get('description', existing_game.description)
                        existing_game.icon = game_data.get('icon', existing_game.icon)
                        existing_game.min_bet = game_data.get('min_bet', existing_game.min_bet)
                        existing_game.max_bet = game_data.get('max_bet', existing_game.max_bet)
                        existing_game.rtp = game_data.get('rtp', existing_game.rtp)
                        existing_game.category = game_data.get('category', existing_game.category)
                        existing_game.template_file = game_data.get('template_file', existing_game.template_file)
                        existing_game.version = game_data.get('version', existing_game.version)
                        existing_game.updated_by = current_user.id
                        existing_game.updated_at = datetime.utcnow()
                        updated += 1
                    else:
                        # Create new game
                        new_game = Game(
                            id=game_data['id'],
                            name=game_data['name'],
                            description=game_data.get('description', ''),
                            icon=game_data.get('icon', '🎮'),
                            min_bet=game_data.get('min_bet', 5),
                            max_bet=game_data.get('max_bet', 1000),
                            rtp=game_data.get('rtp', 95.0),
                            category=game_data.get('category', 'slots'),
                            version=game_data.get('version', '1.0.0'),
                            is_active=game_data.get('is_active', False),
                            template_file=game_data.get('template_file', f"{game_data['id']}.html"),
                            created_by=current_user.id,
                            created_at=datetime.utcnow()
                        )
                        db.session.add(new_game)
                        imported += 1
                        
                except Exception as e:
                    errors.append(f"Game {game_data.get('id', 'unknown')}: {str(e)}")
            
            db.session.commit()
            
            message = f'Imported {imported} new games, updated {updated} existing games'
            if errors:
                message += f'. {len(errors)} errors occurred.'
            
            return jsonify({
                'success': True,
                'message': message,
                'imported': imported,
                'updated': updated,
                'errors': errors
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'error': str(e)})

    # Add file management routes
    @app.route('/admin/games/files/<game_id>')
    @login_required
    @admin_required
    def admin_game_files(game_id):
        """View game files"""
        game = Game.query.filter_by(id=game_id).first_or_404()
        
        files = []
        if game.game_files_path and os.path.exists(game.game_files_path):
            for root, dirs, file_list in os.walk(game.game_files_path):
                for file in file_list:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, game.game_files_path)
                    files.append({
                        'name': file,
                        'path': relative_path,
                        'size': os.path.getsize(file_path),
                        'type': 'directory' if os.path.isdir(file_path) else 'file'
                    })
        
        return render_template('admin/game_files.html', 
                                game=game, 
                                files=files,
                                user=current_user)

    @app.route('/admin/games/delete-files/<game_id>', methods=['POST'])
    @login_required
    @admin_required
    def admin_delete_game_files(game_id):
        """Delete game files and reset to default"""
        try:
            game = Game.query.filter_by(id=game_id).first_or_404()
            
            if game.game_files_path and os.path.exists(game.game_files_path):
                shutil.rmtree(game.game_files_path)
            
            game.game_files_path = None
            game.template_file = None
            game.updated_by = current_user.id
            game.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': 'Game files deleted successfully!'
            })
            
        except Exception as e:
            db.session.rollback()
            return jsonify({
                'success': False,
                'error': f'Error deleting files: {str(e)}'
            })

    # Add admin user check helper
    @app.context_processor
    def inject_admin_status():
        """Inject admin status into all templates"""
        return dict(is_admin=getattr(current_user, 'is_admin', False) if current_user.is_authenticated else False)

    print("✅ Game admin routes initialized successfully")

# Make sure the UPLOAD_FOLDER exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'uploads'), exist_ok=True)