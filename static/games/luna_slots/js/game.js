// SES/Endo-compatible slots game - ENHANCED VERSION WITH ANALOG PHYSICS AND PENTATONIC SOUNDS
(function() {
    'use strict';
    
    // SES-safe polyfills
    if (typeof assert === 'undefined') {
        window.assert = function(condition, message) {
            if (!condition) {
                console.error('Assertion failed:', message);
            }
        };
    }
    
    if (typeof HandledPromise === 'undefined') {
        window.HandledPromise = Promise;
    }
    
    class SlotsGame {
        constructor() {
            this.isSpinning = false;
            this.spinDuration = 2000;
            this.currentBet = 10;
            this.balance = 0;
            this.reels = [];
            this.symbolImages = [];
            this.sounds = {};
            this.assetsLoaded = false;
            this.gameContainer = null;
            this.reelElements = [];
            this.gameId = 'luna_slots';
            this.spinsCount = 0;
            this.lastWinSpin = 0;
            this.useCanvas = true; // ADD THIS LINE
            
            // Pentatonic scale pitches (C, D, E, G, A - no F or B for pleasant sound)
            this.pentatonicPitches = [0.8, 1.0, 1.2, 1.4, 1.6];
            
            // Enhanced symbol configuration with points and frequencies
            this.symbolConfig = [
                { 
                    name: 'CHERRY', 
                    value: 5, 
                    points: 1,
                    pitch: 0.8, 
                    image: 'symbol1.png', 
                    emoji: '🍒', 
                    color: '#FF6B6B',
                    frequency: 0.15
                },
                { 
                    name: 'LEMON', 
                    value: 10, 
                    points: 2,
                    pitch: 1.0, 
                    image: 'symbol2.png', 
                    emoji: '🍋', 
                    color: '#FFD93D',
                    frequency: 0.14
                },
                { 
                    name: 'ORANGE', 
                    value: 15, 
                    points: 3,
                    pitch: 1.2, 
                    image: 'symbol3.png', 
                    emoji: '🍊', 
                    color: '#FF9F45',
                    frequency: 0.13
                },
                { 
                    name: 'PLUM', 
                    value: 20, 
                    points: 4,
                    pitch: 1.4, 
                    image: 'symbol4.png', 
                    emoji: '🍇', 
                    color: '#6B5B95',
                    frequency: 0.12
                },
                { 
                    name: 'BELL', 
                    value: 30, 
                    points: 5,
                    pitch: 1.6, 
                    image: 'symbol5.png', 
                    emoji: '🔔', 
                    color: '#FFD700',
                    frequency: 0.11
                },
                { 
                    name: 'BAR', 
                    value: 50, 
                    points: 6,
                    pitch: 1.8, 
                    image: 'symbol6.png', 
                    emoji: '📊', 
                    color: '#4ECDC4',
                    frequency: 0.10
                },
                { 
                    name: '7', 
                    value: 100, 
                    points: 8,
                    pitch: 2.0, 
                    image: 'symbol7.png', 
                    emoji: '7️⃣', 
                    color: '#FFFFFF',
                    frequency: 0.09
                },
                { 
                    name: 'DIAMOND', 
                    value: 200, 
                    points: 10,
                    pitch: 2.2, 
                    image: 'symbol8.png', 
                    emoji: '💎', 
                    color: '#00FFFF',
                    frequency: 0.08
                },
                { 
                    name: 'WILD', 
                    value: 500, 
                    points: 15,
                    pitch: 2.4, 
                    image: 'symbol9.png', 
                    emoji: '🎯', 
                    color: '#FF00FF',
                    frequency: 0.07
                }
            ];

            // Win combinations
            this.winCombinations = [
                {
                    name: "JACKPOT",
                    description: "5 WILDs",
                    pattern: [[8,8,8,8,8]],
                    multiplier: 50,
                    points: 100
                },
                {
                    name: "MAJOR WIN",
                    description: "5 of any symbol",
                    pattern: "any_five",
                    multiplier: 10,
                    points: 50
                },
                {
                    name: "BIG WIN",
                    description: "4 of any symbol",
                    pattern: "any_four", 
                    multiplier: 5,
                    points: 25
                },
                {
                    name: "GOOD WIN",
                    description: "3 of high value symbols",
                    pattern: [[6,6,6], [7,7,7], [8,8,8]],
                    multiplier: 3,
                    points: 15
                },
                {
                    name: "SMALL WIN",
                    description: "3 of any symbol",
                    pattern: "any_three",
                    multiplier: 2,
                    points: 10
                },
                {
                    name: "POINTS WIN",
                    description: "20+ total points",
                    pattern: "points",
                    multiplier: 1.5,
                    points: 5
                },
                {
                    name: "NEAR MISS",
                    description: "2 WILDs",
                    pattern: [[8,8]],
                    multiplier: 1.2,
                    points: 3
                }
            ];

            // Progressive jackpot
            this.progressiveMultiplier = 1.0;
            this.lossStreak = 0;
            
            // Analog physics properties
            this.reelStates = [];
            this.spinStartTime = 0;
            this.spinSoundInterval = null;
            
            this.init();
        }

        async init() {
            try {
                this.gameContainer = document.getElementById('game-container');
                if (!this.gameContainer) {
                    throw new Error('Game container not found');
                }

                console.log('Creating enhanced DOM game...');

                // Show loading screen
                this.showLoadingScreen();

                // Load user's actual balance first
                await this.loadUserBalance();

                // Create enhanced DOM game interface
                this.createEnhancedGame();

                // Load assets
                await this.loadAssets();

                // Hide loading screen and start game
                this.hideLoadingScreen();

                this.createReels();
                this.render();
                this.setupEventListeners();

                console.log('Enhanced game initialized successfully');

            } catch (error) {
                console.error('Failed to initialize game:', error);
                this.hideLoadingScreen();
            }
        }

        showLoadingScreen() {
            // Create loading screen if it doesn't exist
            if (!document.getElementById('loading-screen')) {
                const loadingScreen = document.createElement('div');
                loadingScreen.id = 'loading-screen';
                loadingScreen.innerHTML = `
                    <div class="loading-content">
                        <div class="loading-spinner"></div>
                        <div class="loading-text">Loading Luna Slots...</div>
                    </div>
                `;
                loadingScreen.style.cssText = `
                    position: fixed;
                    top: 0;
                    left: 0;
                    width: 100%;
                    height: 100%;
                    background: rgba(0, 0, 0, 0.8);
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    z-index: 9999;
                    color: #FFD700;
                    font-family: 'Courier New', monospace;
                `;
                document.body.appendChild(loadingScreen);

                // Add loading spinner styles
                const style = document.createElement('style');
                style.textContent = `
                    .loading-content {
                        text-align: center;
                    }
                    .loading-spinner {
                        width: 50px;
                        height: 50px;
                        border: 4px solid rgba(255, 215, 0, 0.3);
                        border-top: 4px solid #FFD700;
                        border-radius: 50%;
                        animation: spin 1s linear infinite;
                        margin: 0 auto 20px;
                    }
                    .loading-text {
                        font-size: 18px;
                        font-weight: bold;
                    }
                    @keyframes spin {
                        0% { transform: rotate(0deg); }
                        100% { transform: rotate(360deg); }
                    }
                `;
                document.head.appendChild(style);
            }

            const loadingScreen = document.getElementById('loading-screen');
            loadingScreen.style.display = 'flex';
        }

        hideLoadingScreen() {
            const loadingScreen = document.getElementById('loading-screen');
            if (loadingScreen) {
                loadingScreen.style.display = 'none';
            }
        }

        async loadUserBalance() {
            try {
                console.log('=== LOADING USER BALANCE ===');
                
                // Wait a moment to ensure casinoGame is fully initialized
                await new Promise(resolve => setTimeout(resolve, 100));
                
                // Use the casinoGame integration to get real balance
                if (window.casinoGame && typeof window.casinoGame.getBalance === 'function') {
                    console.log('Using casinoGame integration...');
                    const result = await window.casinoGame.getBalance();
                    console.log('Balance result from casinoGame:', result);
                    
                    if (result && result.success) {
                        this.balance = result.balance;
                        console.log('✅ Loaded user balance via casinoGame:', this.balance);
                        
                        // Also update the display through casinoGame to ensure consistency
                        if (window.casinoGame.updateBalanceDisplay) {
                            window.casinoGame.updateBalanceDisplay(this.balance);
                        }
                        return;
                    } else {
                        console.warn('❌ casinoGame.getBalance() failed:', result);
                    }
                } else {
                    console.warn('❌ casinoGame not available or getBalance not a function');
                    console.log('window.casinoGame:', window.casinoGame);
                }
                
                // Fallback: Try direct API call
                console.log('Trying direct API fallback...');
                const response = await fetch('/api/game/balance');
                if (response.ok) {
                    const data = await response.json();
                    console.log('Direct API response:', data);
                    
                    if (data.success) {
                        this.balance = data.balance;
                        console.log('✅ Loaded user balance via direct API:', this.balance);
                        return;
                    } else {
                        console.warn('❌ Direct API failed:', data);
                    }
                } else {
                    console.warn('❌ Direct API request failed with status:', response.status);
                }
                
                // Final fallback - use a default but this shouldn't happen
                this.balance = 9300;
                console.warn('⚠️ Using default balance - integration may not be working');
                
            } catch (error) {
                console.error('❌ Failed to load user balance:', error);
                this.balance = 9300; // Default fallback
            }
        }

        createEnhancedGame() {
            this.gameContainer.innerHTML = `
                <div class="enhanced-slots">
                    <!-- Enhanced Header with Stats -->
                    <div class="enhanced-header">
                        <div class="balance-display">
                            <span class="balance-label">Balance:</span>
                            <span class="balance-value">${this.balance}</span>
                        </div>
                        <div class="stats-display">
                            <div class="stat">
                                <span class="stat-label">Spins:</span>
                                <span class="stat-value" id="spins-count">0</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Multiplier:</span>
                                <span class="stat-value" id="progressive-multiplier">1.0x</span>
                            </div>
                        </div>
                        <div class="bet-controls">
                            <button class="bet-btn decrease-bet" id="decrease-bet">−</button>
                            <div class="bet-display">
                                <span class="bet-label">Bet:</span>
                                <span class="bet-value">${this.currentBet}</span>
                            </div>
                            <button class="bet-btn increase-bet" id="increase-bet">+</button>
                        </div>
                    </div>

                    <!-- Points Display with Images -->
                    <div class="points-display" id="points-display">
                        <div class="points-label">Legend Key:</div>
                        <div class="points-grid" id="points-grid"></div>
                    </div>

                    <!-- Enhanced Reels with Analog Physics -->
                    <div class="enhanced-reels">
                        <div class="reel-container" id="reel-container-0">
                            <div class="reel" id="reel-0">
                                <div class="symbol" id="reel-0-symbol-0"></div>
                                <div class="symbol" id="reel-0-symbol-1"></div>
                                <div class="symbol" id="reel-0-symbol-2"></div>
                                <div class="symbol" id="reel-0-symbol-3"></div>
                                <div class="symbol" id="reel-0-symbol-4"></div>
                            </div>
                        </div>
                        <div class="reel-container" id="reel-container-1">
                            <div class="reel" id="reel-1">
                                <div class="symbol" id="reel-1-symbol-0"></div>
                                <div class="symbol" id="reel-1-symbol-1"></div>
                                <div class="symbol" id="reel-1-symbol-2"></div>
                                <div class="symbol" id="reel-1-symbol-3"></div>
                                <div class="symbol" id="reel-1-symbol-4"></div>
                            </div>
                        </div>
                        <div class="reel-container" id="reel-container-2">
                            <div class="reel" id="reel-2">
                                <div class="symbol" id="reel-2-symbol-0"></div>
                                <div class="symbol" id="reel-2-symbol-1"></div>
                                <div class="symbol" id="reel-2-symbol-2"></div>
                                <div class="symbol" id="reel-2-symbol-3"></div>
                                <div class="symbol" id="reel-2-symbol-4"></div>
                            </div>
                        </div>
                        <div class="reel-container" id="reel-container-3">
                            <div class="reel" id="reel-3">
                                <div class="symbol" id="reel-3-symbol-0"></div>
                                <div class="symbol" id="reel-3-symbol-1"></div>
                                <div class="symbol" id="reel-3-symbol-2"></div>
                                <div class="symbol" id="reel-3-symbol-3"></div>
                                <div class="symbol" id="reel-3-symbol-4"></div>
                            </div>
                        </div>
                        <div class="reel-container" id="reel-container-4">
                            <div class="reel" id="reel-4">
                                <div class="symbol" id="reel-4-symbol-0"></div>
                                <div class="symbol" id="reel-4-symbol-1"></div>
                                <div class="symbol" id="reel-4-symbol-2"></div>
                                <div class="symbol" id="reel-4-symbol-3"></div>
                                <div class="symbol" id="reel-4-symbol-4"></div>
                            </div>
                        </div>
                    </div>

                    <!-- Middle Line Indicator -->
                    <div class="middle-line"></div>

                    <button class="spin-btn-float" id="enhanced-spin-btn">
                        <div class="glow-effect"></div>
                        <!-- Floating particles -->
                        Spin!
                        <div class="particle" style="--tx: 15px; --ty: -25px;"></div>
                        <div class="particle" style="--tx: -15px; --ty: -25px;"></div>
                        <div class="particle" style="--tx: 20px; --ty: 15px;"></div>
                        <div class="particle" style="--tx: -20px; --ty: 15px;"></div>
                        <div class="particle" style="--tx: 25px; --ty: -15px;"></div>
                        <div class="particle" style="--tx: -25px; --ty: -15px;"></div>
                    </button>

                    <!-- Enhanced Status with Win Info -->
                    <div class="enhanced-status">
                        <div class="status-main" id="status-main">READY TO SPIN</div>
                        <div class="status-detail" id="status-detail">Place your bet and spin!</div>
                    </div>
                </div>
            `;
            
            // Add enhanced styles
            this.addEnhancedStyles();
            
            // Store reel elements
            this.reelElements = [];
            for (let i = 0; i < 5; i++) {
                this.reelElements[i] = document.getElementById(`reel-${i}`);
            }

            // Create points grid with images
            this.createPointsGrid();
        }

        createPointsGrid() {
            const pointsGrid = document.getElementById('points-grid');
            if (!pointsGrid) return;

            pointsGrid.innerHTML = this.symbolConfig.map((symbol, index) => `
                <div class="point-item" data-symbol="${index}">
                    <img src="/static/games/luna_slots/assets/images/${symbol.image}" 
                         alt="${symbol.name}" 
                         class="point-image"
                         onerror="this.style.display='none'; this.nextElementSibling.style.display='inline'">
                    <span class="point-emoji" style="display: none">${symbol.emoji}</span>
                    <span class="point-value">${symbol.points} pts</span>
                </div>
            `).join('');
        }

        addEnhancedStyles() {
            const styles = `
                .enhanced-slots {
                    background: rgba(0, 0, 0, 0);
                    color: white;
                    padding: 20px;
                    border-radius: 15px;
                    text-align: center;
                    min-height: auto;
                    display: flex;
                    flex-direction: column;
                    gap: 15px;
                }
                
                .enhanced-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    padding: 0 10px;
                    font-family: 'Courier New', monospace;
                    flex-wrap: wrap;
                    gap: 15px;
                }
                
                .balance-display, .bet-display {
                    display: flex;
                    flex-direction: column;
                    gap: 5px;
                }
                
                .stats-display {
                    display: flex;
                    gap: 20px;
                }
                
                .stat {
                    display: flex;
                    flex-direction: column;
                    gap: 3px;
                }
                
                .stat-label, .balance-label, .bet-label {
                    color: #FFD700;
                    opacity: 0.8;
                    font-size: 12px;
                }
                
                .stat-value, .balance-value, .bet-value {
                    color: #FFD700;
                    font-weight: bold;
                    font-size: 14px;
                }
                
                .bet-controls {
                    display: flex;
                    align-items: center;
                    gap: 10px;
                }
                
                .bet-btn {
                    width: 35px;
                    height: 35px;
                    border: 2px solid #FFD700;
                    background: rgba(255, 215, 0, 0.1);
                    color: #FFD700;
                    border-radius: 8px;
                    font-size: 18px;
                    font-weight: bold;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    transition: all 0.2s ease;
                }
                
                .bet-btn:hover:not(:disabled) {
                    background: #FFD700;
                    color: #0A142A;
                    transform: scale(1.1);
                }
                
                .bet-btn:disabled {
                    opacity: 0.3;
                    cursor: not-allowed;
                }
                
                .points-display {
                    background: rgba(255, 215, 0, 0.1);
                    border: 1px solid #FFD700;
                    border-radius: 10px;
                    padding: 10px;
                    margin: 10px 0;
                }
                
                .points-label {
                    color: #FFD700;
                    font-weight: bold;
                    margin-bottom: 8px;
                    font-size: 14px;
                }
                
                .points-grid {
                    display: grid;
                    grid-template-columns: repeat(9, 1fr);
                    gap: 8px;
                }
                
                .point-item {
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    padding: 8px;
                    background: rgba(255, 255, 255, 0.1);
                    border-radius: 8px;
                    font-size: 12px;
                    justify-content: center;
                }
                
                .point-image {
                    width: 32px;
                    height: 32px;
                    object-fit: contain;
                    filter: drop-shadow(1px 1px 2px rgba(0,0,0,0.5));
                }
                
                .point-emoji {
                    font-size: 20px;
                }
                
                .point-value {
                    color: #FFD700;
                    font-weight: bold;
                    white-space: nowrap;
                }
                
                .enhanced-reels {
                    display: flex;
                    justify-content: center;
                    gap: 5px;
                    margin: 10px 0;
                    position: relative;
                    height: 450px;
                }
                
                .reel-container {
                    width: 120px;
                    height: 450px;
                    background: #002c838c;
                    border: 3px solid #ffee00ff;
                    border-radius: 12px;
                    overflow: hidden;
                    position: relative;
                    z-index: 1;
                }
                
                .reel {
                    position: absolute;
                    top: 0;
                    left: 0;
                    width: 100%;
                    transition: transform 0.1s linear;
                }
                
                .symbol {
                    width: 100%;
                    height: 90px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    border-bottom: 2px solid rgba(255,255,255,0.1);
                    background: rgba(255, 246, 206, 1);
                    position: relative;
                }
                
                .symbol:last-child {
                    border-bottom: none;
                }
                
                .symbol-img {
                    width: 80px !important;
                    height: 80px !important;
                    object-fit: contain;
                    filter: drop-shadow(2px 2px 4px rgba(0,0,0,0.5));
                }
                
                .middle-line {
                    position: absolute;
                    left: 50%;
                    transform: translateX(-50%);
                    width: 90%;
                    height: 4px;
                    background: linear-gradient(90deg, transparent, #FFD700, transparent);
                    top: 50%;
                    margin-top: -2px;
                    z-index: 10;
                    pointer-events: none;
                }
                
                .symbol.middle-line-pass {
                    background: rgba(255, 215, 0, 0.3);
                    box-shadow: 0 0 10px gold;
                }
                
                .symbol.win {
                    background: rgba(255, 215, 0, 0.5);
                    box-shadow: 0 0 25px gold;
                    animation: win-pulse 0.5s ease-in-out infinite;
                }
                
                .spin-section {
                    margin: 15px 0;
                }
                
                .spin-btn-float {
                    width: 200px;
                    height: 200px;
                    background: url('/static/games/luna_slots/assets/images/spin.png') center/contain no-repeat;
                    border: none;
                    border-radius: 50%;
                    cursor: pointer;
                    color: #ffffffff;
                    font-family: 'Font';
                    font-size: 36pt;
                    position: relative;
                    transition: all 0.4s ease;
                    animation: floatTilt 4s ease-in-out infinite;
                    filter: drop-shadow(1 1 1px rgba(0, 0, 0, 1));
                    /* Create clipping mask for shimmer */
                    overflow: hidden;
                    /* Text border effect */
                    text-shadow: 
                        -2px -2px 0 #000,
                        2px -2px 0 #000,
                        -2px 2px 0 #000,
                        2px 2px 0 #000,
                        -1px -1px 0 #000,
                        1px -1px 0 #000,
                        -1px 1px 0 #000,
                        1px 1px 0 #000,
                        0 0 4px #000;
                }

                .spin-btn-float::before {
                    content: '';
                    position: absolute;
                    top: 0;
                    left: 0;
                    right: 0;
                    bottom: 0;
                    background: radial-gradient(circle, rgba(255, 215, 0, 0) 0%, rgba(255, 215, 0, 0.1) 40%, transparent 70%);
                    border-radius: 50%;
                    opacity: 0;
                    transition: opacity 0.4s ease;
                    z-index: 1;
                    /* Ensure it stays within button bounds */
                    pointer-events: none;
                }

                /* Shimmer effect - properly masked */
                .spin-btn-float::after {
                    content: '';
                    position: absolute;
                    top: -50%;
                    left: -50%;
                    width: 200%;
                    height: 200%;
                    background: linear-gradient(
                        45deg,
                        transparent 0%,
                        rgba(255, 255, 255, 0.1) 50%,
                        transparent 100%
                    );
                    transform: rotate(45deg) translateX(-100%);
                    transition: transform 0.6s ease;
                    z-index: 1;
                    /* Clip to button shape */
                    border-radius: 50%;
                    pointer-events: none;
                }

                .spin-btn-float:hover:not(:disabled) {
                    animation: floatHover 2s ease-in-out infinite;
                    filter: drop-shadow(0 0 30px rgba(255, 215, 0, 0.8)) brightness(1.2);
                    transform: scale(1.1);
                }

                .spin-btn-float:hover:not(:disabled)::before {
                    opacity: 1;
                }

                .spin-btn-float:hover:not(:disabled)::after {
                    transform: rotate(45deg) translateX(100%);
                }

                /* Enhanced glow effect on hover */
                .spin-btn-float:hover:not(:disabled) .glow-effect {
                    opacity: 1;
                    animation: glowPulse 1s ease-in-out infinite;
                }

                .spin-btn-float:active:not(:disabled) {
                    transform: scale(0.95);
                    filter: drop-shadow(0 0 15px rgba(255, 215, 0, 0.6));
                    animation: none;
                }

                .spin-btn-float.spinning {
                    background: url('/static/games/luna_slots/assets/images/spin.png') center/contain no-repeat;
                    opacity: 0.7;
                    animation: spinFloat 1s ease-in-out infinite, transparencyPulse 1.5s ease-in-out infinite;
                    filter: drop-shadow(0 0 25px rgba(255, 255, 255, 0.5)) brightness(1.3);
                    cursor: not-allowed;
                }

                .spin-btn-float.spinning::before {
                    opacity: 1;
                    background: radial-gradient(circle, rgba(255, 255, 255, 0.3) 0%, rgba(255, 215, 0, 0.2) 50%, transparent 70%);
                    animation: glowPulse 1s ease-in-out infinite;
                }

                .spin-btn-float.spinning::after {
                    display: none; /* Hide shimmer during spin */
                }

                .spin-btn-float:disabled {
                    opacity: 0.5;
                    cursor: not-allowed;
                    animation: none;
                    filter: grayscale(0.5) drop-shadow(0 0 10px rgba(255, 215, 0, 0.2));
                }

                /* Additional glow layer */
                .glow-effect {
                    position: absolute;
                    top: -10px;
                    left: -10px;
                    right: -10px;
                    bottom: -10px;
                    background: radial-gradient(circle, rgba(255, 215, 0, 0.4) 0%, transparent 70%);
                    border-radius: 50%;
                    opacity: 0;
                    transition: opacity 0.4s ease;
                    z-index: -1;
                    pointer-events: none;
                }

                /* Animations */
                @keyframes floatTilt {
                    0%, 100% {
                        transform: translateY(0px) rotate(0deg) scale(1);
                    }
                    25% {
                        transform: translateY(-8px) rotate(-2deg) scale(1.02);
                    }
                    50% {
                        transform: translateY(-12px) rotate(0deg) scale(1.05);
                    }
                    75% {
                        transform: translateY(-8px) rotate(2deg) scale(1.02);
                    }
                }

                @keyframes floatHover {
                    0%, 100% {
                        transform: translateY(-5px) rotate(-1deg) scale(1.1);
                    }
                    50% {
                        transform: translateY(-15px) rotate(1deg) scale(1.1);
                    }
                }

                @keyframes spinFloat {
                    0%, 100% {
                        transform: translateY(-10px) rotate(0deg) scale(1.1);
                    }
                    25% {
                        transform: translateY(-20px) rotate(90deg) scale(1.15);
                    }
                    50% {
                        transform: translateY(-10px) rotate(180deg) scale(1.1);
                    }
                    75% {
                        transform: translateY(-20px) rotate(270deg) scale(1.15);
                    }
                }

                @keyframes transparencyPulse {
                    0%, 100% {
                        opacity: 0.6;
                    }
                    50% {
                        opacity: 0.9;
                    }
                }

                @keyframes glowPulse {
                    0%, 100% {
                        opacity: 0.6;
                        transform: scale(1);
                    }
                    50% {
                        opacity: 1;
                        transform: scale(1.1);
                    }
                }

                /* Floating particles */
                .particle {
                    position: absolute;
                    width: 4px;
                    height: 4px;
                    background: gold;
                    border-radius: 50%;
                    opacity: 0;
                    pointer-events: none;
                    z-index: 2;
                }

                .spin-btn-float:hover:not(:disabled) .particle {
                    animation: floatParticles 2s ease-in-out infinite;
                }

                .spin-btn-float .particle:nth-child(1) { top: 15%; left: 15%; animation-delay: 0s; }
                .spin-btn-float .particle:nth-child(2) { top: 15%; right: 15%; animation-delay: 0.2s; }
                .spin-btn-float .particle:nth-child(3) { bottom: 15%; left: 15%; animation-delay: 0.4s; }
                .spin-btn-float .particle:nth-child(4) { bottom: 15%; right: 15%; animation-delay: 0.6s; }
                .spin-btn-float .particle:nth-child(5) { top: 50%; left: 10%; animation-delay: 0.8s; }
                .spin-btn-float .particle:nth-child(6) { top: 50%; right: 10%; animation-delay: 1s; }

                @keyframes floatParticles {
                    0%, 100% {
                        transform: translate(0, 0) scale(0);
                        opacity: 0;
                    }
                    50% {
                        transform: translate(var(--tx, 10px), var(--ty, -20px)) scale(1);
                        opacity: 0.8;
                    }
                }

                .spin-text {
                    font-size: 36px;
                    font-weight: 900;
                    background: linear-gradient(to bottom, #FFF, #FFD700);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    background-clip: text;
                    position: relative;
                    z-index: 2;
                }

                .spin-arrow {
                    font-size: 40px;
                    transition: all 0.3s ease;
                    filter: drop-shadow(2px 2px 4px rgba(0, 0, 0, 0.5));
                    position: relative;
                    z-index: 2;
                }

                .big-spin-btn:hover:not(:disabled) .spin-arrow {
                    transform: translateX(8px) scale(1.2);
                }

                /* Special states */
                .big-spin-btn.spinning {
                    animation: dragonSpin 0.8s linear infinite, imperialGlow 0.5s ease-in-out infinite;
                    pointer-events: none;
                }

                .big-spin-btn.win {
                    animation: imperialWin 0.5s ease-in-out 3, imperialGlow 0.3s ease-in-out infinite;
                }

                .big-spin-btn.jackpot {
                    animation: dragonFire 0.2s ease-in-out infinite, imperialGlow 0.1s ease-in-out infinite;
                    border-color: #FF4500;
                }

                /* Chinese character decoration */
                .big-spin-btn .chinese-decoration {
                    position: absolute;
                    font-size: 18px;
                    opacity: 0.3;
                    color: #FFD700;
                    font-family: 'FontTitle', serif;
                }

                .big-spin-btn .decoration-1 { top: 10px; left: 20px; }
                .big-spin-btn .decoration-2 { top: 10px; right: 20px; }
                .big-spin-btn .decoration-3 { bottom: 10px; left: 20px; }
                .big-spin-btn .decoration-4 { bottom: 10px; right: 20px; }

                /* Animations */
                @keyframes imperialGlow {
                    0%, 100% {
                        background-position: 0% 50%;
                        box-shadow: 
                            0 10px 30px rgba(193, 14, 14, 0.6),
                            0 0 20px rgba(255, 215, 0, 0.4);
                    }
                    50% {
                        background-position: 100% 50%;
                        box-shadow: 
                            0 10px 40px rgba(193, 14, 14, 0.8),
                            0 0 30px rgba(255, 215, 0, 0.6);
                    }
                }

                @keyframes dragonSpin {
                    0% {
                        transform: rotate(0deg) scale(1);
                    }
                    25% {
                        transform: rotate(-3deg) scale(1.05);
                    }
                    50% {
                        transform: rotate(0deg) scale(1.1);
                    }
                    75% {
                        transform: rotate(3deg) scale(1.05);
                    }
                    100% {
                        transform: rotate(0deg) scale(1);
                    }
                }

                @keyframes imperialWin {
                    0%, 100% {
                        transform: scale(1);
                        background: linear-gradient(135deg, #C10E0E, #D4AF37, #FFD700, #B8860B);
                    }
                    50% {
                        transform: scale(1.15);
                        background: linear-gradient(135deg, #00FF00, #32CD32, #ADFF2F, #008000);
                    }
                }

                @keyframes dragonFire {
                    0%, 100% {
                        background: linear-gradient(135deg, #FF0000, #FF4500, #FFD700, #B8860B);
                        filter: hue-rotate(0deg);
                    }
                    25% {
                        background: linear-gradient(135deg, #FF8C00, #FFA500, #FFD700, #FF6347);
                        filter: hue-rotate(45deg);
                    }
                    50% {
                        background: linear-gradient(135deg, #FFD700, #FFFF00, #FFA500, #FF8C00);
                        filter: hue-rotate(90deg);
                    }
                    75% {
                        background: linear-gradient(135deg, #FFA500, #FF8C00, #FF4500, #FF0000);
                        filter: hue-rotate(135deg);
                    }
                }

                /* Add Chinese characters to HTML */
                
                .enhanced-status {
                    margin-top: 10px;
                }
                
                .status-main {
                    color: #FFD700;
                    font-size: 18px;
                    font-weight: bold;
                    margin-bottom: 5px;
                }
                
                .status-detail {
                    color: #FFD700;
                    opacity: 0.8;
                    font-size: 14px;
                }
                
                @keyframes win-pulse {
                    0% { transform: scale(1); }
                    50% { transform: scale(1.1); }
                    100% { transform: scale(1); }
                }
                
                @keyframes symbol-highlight {
                    0% { background: rgba(255, 215, 0, 0.3); }
                    50% { background: rgba(255, 215, 0, 0.7); }
                    100% { background: rgba(255, 215, 0, 0.3); }
                }
                
                /* Analog reel spinning effects */
                .reel.spinning-fast {
                    transition: transform 0.05s linear;
                }
                
                .reel.spinning-medium {
                    transition: transform 0.1s linear;
                }
                
                .reel.spinning-slow {
                    transition: transform 0.2s linear;
                }
                
                .reel.stopping {
                    transition: transform 0.3s cubic-bezier(0.2, 0.8, 0.3, 1);
                }
            `;
            
            const styleSheet = document.createElement('style');
            styleSheet.textContent = styles;
            document.head.appendChild(styleSheet);
        }

        // Update the loadAssets method to preload all spin sounds:
        async loadAssets() {
            try {
                console.log('Loading assets for enhanced game...');
                
                const loadPromises = this.symbolConfig.map((symbol, index) => {
                    return new Promise((resolve) => {
                        const img = new Image();
                        img.onload = () => {
                            this.symbolImages[index] = {
                                element: img,
                                emoji: symbol.emoji,
                                color: symbol.color,
                                pitch: symbol.pitch
                            };
                            resolve(true);
                        };
                        img.onerror = () => {
                            this.symbolImages[index] = {
                                emoji: symbol.emoji,
                                color: symbol.color,
                                pitch: symbol.pitch
                            };
                            resolve(false);
                        };
                        img.src = `/static/games/luna_slots/assets/images/${symbol.image}`;
                    });
                });

                // Load all spin sound variations (spin1.wav to spin9.wav)
                this.sounds = {
                    increase: new Audio('/static/games/luna_slots/assets/sounds/inc.wav'),
                    decrease: new Audio('/static/games/luna_slots/assets/sounds/dec.wav'),
                    win: new Audio('/static/games/luna_slots/assets/sounds/win.wav'),
                    lose: new Audio('/static/games/luna_slots/assets/sounds/lose.wav'),
                    reelStop: new Audio('/static/games/luna_slots/assets/sounds/reel_stop.wav')
                };

                // Preload all spin sound variations
                for (let i = 1; i <= 9; i++) {
                    this.sounds[`spin${i}`] = new Audio(`/static/games/luna_slots/assets/sounds/spin - ${i}.wav`);
                }

                Object.values(this.sounds).forEach(sound => {
                    sound.volume = 0.6;
                });
                
                await Promise.all(loadPromises);
                this.assetsLoaded = true;
                console.log('Assets loaded successfully');
                
            } catch (error) {
                console.error('Asset loading error:', error);
                this.assetsLoaded = true;
            }
        }


        // Also update the playSound method to handle the new spin sounds:
        playSound(soundName) {
            try {
                if (this.sounds[soundName]) {
                    const soundClone = new Audio(this.sounds[soundName].src);
                    soundClone.volume = this.sounds[soundName].volume;
                    soundClone.play().catch(() => {});
                }
            } catch (error) {
                console.log('Sound play error:', error);
            }
        }

        // Replace the playPentatonicSound method with this new version:
        playSymbolSound(symbolIndex) {
            if (!this.assetsLoaded) return;
            
            try {
                // Use different spin sounds for each symbol (spin1.wav to spin9.wav)
                const soundFile = `spin${(symbolIndex % 9) + 1}.wav`; // Cycle through spin1.wav to spin9.wav
                const soundPath = `/static/games/luna_slots/assets/sounds/${soundFile}`;
                
                const soundClone = new Audio(soundPath);
                soundClone.volume = 0.4;
                soundClone.play().catch(() => {});
            } catch (error) {
                console.log('Symbol sound play error:', error);
            }
        }

        
        getWeightedSymbol() {
            const rand = Math.random();
            let cumulative = 0;
            
            for (let i = 0; i < this.symbolConfig.length; i++) {
                cumulative += this.symbolConfig[i].frequency;
                if (rand <= cumulative) {
                    return i;
                }
            }
            
            return Math.floor(Math.random() * 6);
        }

        

        startAnalogSpinning(finalSymbols) {
            this.spinStartTime = Date.now();
            
            // Start continuous pentatonic spin sound
            this.startSpinSounds();
            
            // Initialize reel states with physics
            this.reels.forEach((reel, reelIndex) => {
                reel.isSpinning = true;
                reel.velocity = 20;
                reel.acceleration = 0.5;
                reel.stopTime = this.spinStartTime + 1000 + (reelIndex * 400);
                reel.spinClass = 'spinning-fast';
                
                // Start at position 0 - showing all 5 symbols properly
                reel.position = 0;
                
                // Create exactly 5 symbols for the visible area + buffer for looping
                reel.currentSymbols = [];
                for (let i = 0; i < 10; i++) {
                    reel.currentSymbols.push(this.getWeightedSymbol());
                }
                
                this.reelElements[reelIndex].className = 'reel spinning-fast';
            });

            const spinLoop = () => {
                if (!this.isSpinning) return;
                
                const currentTime = Date.now();
                
                let allStopped = true;
                
                this.reels.forEach((reel, reelIndex) => {
                    if (!reel.isSpinning) return;
                    
                    const timeToStop = reel.stopTime - currentTime;
                    
                    // Smooth physics-based movement
                    if (timeToStop > 600) {
                        reel.velocity = Math.min(25, reel.velocity + reel.acceleration);
                        reel.position -= reel.velocity;
                    } else if (timeToStop > 300) {
                        reel.position -= reel.velocity;
                    } else if (timeToStop > 0) {
                        reel.velocity = Math.max(3, reel.velocity * 0.92);
                        reel.position -= reel.velocity;
                    } else {
                        // Stop the reel - FIX: Use the exact final symbols
                        reel.isSpinning = false;
                        reel.currentSymbols = [...finalSymbols[reelIndex]];
                        reel.position = 0; // Show symbols 0,1,2,3,4
                        
                        setTimeout(() => {
                            this.playSound('reelStop');
                        }, reelIndex * 100);
                        
                        this.reelElements[reelIndex].className = 'reel stopping';
                        return;
                    }
                    
                    // Seamless looping - cycle symbols when we move one position
                    if (reel.position <= -90) {
                        reel.position += 90;
                        const firstSymbol = reel.currentSymbols.shift();
                        reel.currentSymbols.push(firstSymbol);
                    }
                    
                    // Update speed class
                    if (reel.velocity > 15) {
                        reel.spinClass = 'spinning-fast';
                    } else if (reel.velocity > 8) {
                        reel.spinClass = 'spinning-medium';
                    } else {
                        reel.spinClass = 'spinning-slow';
                    }
                    
                    this.reelElements[reelIndex].className = `reel ${reel.spinClass}`;
                    allStopped = false;
                });
                
                this.render();
                
                if (!allStopped) {
                    requestAnimationFrame(spinLoop);
                } else {
                    this.stopSpinSounds();
                    setTimeout(() => {
                        this.onSpinComplete(finalSymbols);
                    }, 500);
                }
            };
            
            spinLoop();
        }
        // Also update the createReels method to initialize with proper symbol strips:
        createReels() {
            this.reels = [];
            this.reelStates = [];
            
            for (let reelIndex = 0; reelIndex < 5; reelIndex++) {
                const reel = {
                    currentSymbols: [],
                    isSpinning: false,
                    position: 0,
                    velocity: 0,
                    targetPosition: 0,
                    stopTime: 0
                };

                // Initialize with extended symbol strip for smooth looping
                for (let row = 0; row < 8; row++) { // 8 symbols for smooth scrolling
                    const symbolIndex = this.getWeightedSymbol();
                    reel.currentSymbols[row] = symbolIndex;
                }

                this.reels[reelIndex] = reel;
                this.reelStates[reelIndex] = {
                    spinning: false,
                    position: 0
                };
            }
        }

        // Update the render method to handle the continuous strip properly:
        // Also update the render method to ensure all symbols are populated:
        // Also update the render method to ensure all symbols are populated:
        render() {
            this.reels.forEach((reel, reelIndex) => {
                const reelElement = this.reelElements[reelIndex];
                if (!reelElement) return;

                reelElement.style.transform = `translateY(${reel.position}px)`;

                // Make sure ALL 5 symbol positions are filled
                for (let row = 0; row < 5; row++) {
                    const symbolElement = document.getElementById(`reel-${reelIndex}-symbol-${row}`);
                    if (!symbolElement) continue;
                    
                    // Ensure we have a symbol for this position
                    if (row < reel.currentSymbols.length) {
                        const symbolIndex = reel.currentSymbols[row];
                        const symbolData = this.symbolImages[symbolIndex];
                        
                        symbolElement.innerHTML = '';
                        if (symbolData && symbolData.element) {
                            const img = symbolData.element.cloneNode();
                            img.className = 'symbol-img';
                            symbolElement.appendChild(img);
                        } else if (symbolData) {
                            symbolElement.textContent = symbolData.emoji;
                            symbolElement.style.fontSize = '48px';
                        }
                    } else {
                        // If no symbol exists, create a random one as fallback
                        const fallbackSymbol = this.getWeightedSymbol();
                        const symbolData = this.symbolImages[fallbackSymbol];
                        symbolElement.innerHTML = '';
                        if (symbolData && symbolData.element) {
                            const img = symbolData.element.cloneNode();
                            img.className = 'symbol-img';
                            symbolElement.appendChild(img);
                        } else if (symbolData) {
                            symbolElement.textContent = symbolData.emoji;
                            symbolElement.style.fontSize = '48px';
                        }
                    }
                }
            });
            
            this.updateDisplay();
        }

        // Replace the startSpinSounds method with this new version:
        startSpinSounds() {
            // Play initial symbol sounds for each reel
            this.reels.forEach((reel, reelIndex) => {
                setTimeout(() => {
                    if (reel.currentSymbols.length > 0) {
                        const symbolIndex = reel.currentSymbols[1]; // Use middle symbol for sound
                        this.playSymbolSound(symbolIndex);
                    }
                }, reelIndex * 100);
            });
            
            // Continuous symbol sounds during spinning
            this.spinSoundInterval = setInterval(() => {
                this.reels.forEach((reel, reelIndex) => {
                    if (reel.isSpinning && reel.currentSymbols.length > 0) {
                        // Play sound for a random symbol in the reel
                        const randomSymbolIndex = Math.floor(Math.random() * reel.currentSymbols.length);
                        const symbolIndex = reel.currentSymbols[randomSymbolIndex];
                        this.playSymbolSound(symbolIndex);
                    }
                });
            }, 200); // Faster interval for more frequent sounds
        }

        stopSpinSounds() {
            if (this.spinSoundInterval) {
                clearInterval(this.spinSoundInterval);
                this.spinSoundInterval = null;
            }
        }

        increaseBet() {
            if (this.currentBet < 100) {
                this.currentBet += 10;
                this.playSound('increase');
                this.updateDisplay();
            }
        }

        decreaseBet() {
            if (this.currentBet > 10) {
                this.currentBet -= 10;
                this.playSound('decrease');
                this.updateDisplay();
            }
        }

        calculateWin(finalSymbols) {
            const middleRow = finalSymbols.map(reel => reel[1]);
            let totalWin = 0;
            let winCombination = null;
            
            const totalPoints = middleRow.reduce((sum, symbolIndex) => {
                return sum + this.symbolConfig[symbolIndex].points;
            }, 0);
            
            for (const combo of this.winCombinations) {
                if (this.checkWinCombination(middleRow, combo)) {
                    winCombination = combo;
                    const baseWin = this.currentBet * combo.multiplier;
                    totalWin = Math.floor(baseWin * this.progressiveMultiplier);
                    break;
                }
            }
            
            if (!winCombination && totalPoints >= 20) {
                winCombination = this.winCombinations.find(w => w.pattern === "points");
                if (winCombination) {
                    const baseWin = this.currentBet * winCombination.multiplier;
                    totalWin = Math.floor(baseWin * this.progressiveMultiplier);
                }
            }
            
            return {
                winAmount: totalWin,
                winCombination: winCombination,
                totalPoints: totalPoints
            };
        }

        checkWinCombination(symbols, combination) {
            if (combination.pattern === "any_five") {
                return symbols.every(symbol => symbol === symbols[0]);
            }
            
            if (combination.pattern === "any_four") {
                for (let i = 0; i <= 1; i++) {
                    if (symbols.slice(i, i + 4).every(symbol => symbol === symbols[i])) {
                        return true;
                    }
                }
                return false;
            }
            
            if (combination.pattern === "any_three") {
                for (let i = 0; i <= 2; i++) {
                    if (symbols.slice(i, i + 3).every(symbol => symbol === symbols[i])) {
                        return true;
                    }
                }
                return false;
            }
            
            if (combination.pattern === "points") {
                const totalPoints = symbols.reduce((sum, symbolIndex) => {
                    return sum + this.symbolConfig[symbolIndex].points;
                }, 0);
                return totalPoints >= 20;
            }
            
            if (Array.isArray(combination.pattern)) {
                for (const pattern of combination.pattern) {
                    if (pattern.length === symbols.length) {
                        if (pattern.every((expected, index) => symbols[index] === expected)) {
                            return true;
                        }
                    } else {
                        for (let i = 0; i <= symbols.length - pattern.length; i++) {
                            if (pattern.every((expected, j) => symbols[i + j] === expected)) {
                                return true;
                            }
                        }
                    }
                }
            }
            
            return false;
        }

        updateStatus(message, detail = '', color = '#FFD700') {
            const statusElement = document.getElementById('status-main');
            const detailElement = document.getElementById('status-detail');
            
            if (statusElement) {
                statusElement.textContent = message;
                statusElement.style.color = color;
            }
            
            if (detailElement) {
                detailElement.textContent = detail;
            }
        }

        setupEventListeners() {
            const spinBtn = document.getElementById('enhanced-spin-btn');
            const increaseBtn = document.getElementById('increase-bet');
            const decreaseBtn = document.getElementById('decrease-bet');
            
            if (spinBtn) spinBtn.addEventListener('click', () => this.spin());
            if (increaseBtn) increaseBtn.addEventListener('click', () => this.increaseBet());
            if (decreaseBtn) decreaseBtn.addEventListener('click', () => this.decreaseBet());
        }

        async spin() {
            if (this.isSpinning) return;

            if (!this.assetsLoaded) {
                this.updateStatus('Loading...', 'Please wait...', '#FF6B6B');
                return;
            }

            console.log('🎰 DEBUG spin: Starting spin process');
            console.log('💰 DEBUG spin: Current balance:', this.balance, 'Bet amount:', this.currentBet);

            // Check if user has sufficient balance
            if (this.balance < this.currentBet) {
                console.log('❌ DEBUG spin: Insufficient balance - Blocking spin');
                this.updateStatus('INSUFFICIENT BALANCE', 'Please add more chips', '#FF6B6B');
                this.playSound('lose');
                return;
            }

            // Use casino integration to place bet and deduct from real balance
            let betResult;
            if (window.casinoGame && typeof window.casinoGame.placeBet === 'function') {
                try {
                    console.log('🎯 DEBUG spin: Using casinoGame.placeBet()');
                    betResult = await window.casinoGame.placeBet(this.currentBet);
                    console.log('🎯 DEBUG spin: Bet result from casinoGame:', betResult);
                    
                    if (!betResult.success) {
                        console.log('❌ DEBUG spin: Bet failed:', betResult.error);
                        this.updateStatus('BET FAILED', betResult.error, '#FF6B6B');
                        this.playSound('lose');
                        return;
                    }
                    
                    // Update balance from the API response
                    if (betResult.new_balance !== undefined) {
                        this.balance = betResult.new_balance;
                        console.log('✅ DEBUG spin: Updated balance from new_balance:', this.balance);
                    } else if (betResult.current_balance !== undefined) {
                        this.balance = betResult.current_balance;
                        console.log('✅ DEBUG spin: Updated balance from current_balance:', this.balance);
                    } else {
                        console.log('⚠️ DEBUG spin: No balance field found in bet response, checking all fields:', Object.keys(betResult));
                        // Try to find any balance field
                        for (let key in betResult) {
                            if (key.toLowerCase().includes('balance') && typeof betResult[key] === 'number') {
                                this.balance = betResult[key];
                                console.log('✅ DEBUG spin: Found balance in field', key, ':', this.balance);
                                break;
                            }
                        }
                    }
                    this.updateDisplay(); // Update the display with new balance
                    
                } catch (error) {
                    console.error('💥 DEBUG spin: Bet placement error:', error);
                    this.updateStatus('BET FAILED', 'Network error', '#FF6B6B');
                    this.playSound('lose');
                    return;
                }
            } else {
                // Fallback: Direct API call
                try {
                    console.log('🌐 DEBUG spin: Using direct API call to /api/game/bet');
                    const response = await fetch('/api/game/bet', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({
                            game_id: this.gameId,
                            bet_amount: this.currentBet
                        })
                    });
                    betResult = await response.json();
                    console.log('🌐 DEBUG spin: Direct API bet result:', betResult);
                    
                    if (!betResult.success) {
                        console.log('❌ DEBUG spin: Direct API bet failed:', betResult.error);
                        this.updateStatus('BET FAILED', betResult.error, '#FF6B6B');
                        this.playSound('lose');
                        return;
                    }
                    
                    // Update balance from API response
                    if (betResult.new_balance !== undefined) {
                        this.balance = betResult.new_balance;
                        console.log('✅ DEBUG spin: Updated balance from new_balance:', this.balance);
                    } else {
                        console.log('⚠️ DEBUG spin: No new_balance in direct API response, checking all fields:', Object.keys(betResult));
                    }
                    this.updateDisplay();
                    
                } catch (error) {
                    console.error('💥 DEBUG spin: Direct API error:', error);
                    this.updateStatus('BET FAILED', 'Network error', '#FF6B6B');
                    this.playSound('lose');
                    return;
                }
            }

            console.log('🎰 DEBUG spin: Bet successful, starting spin animation');
            this.isSpinning = true;
            this.spinsCount++;
            this.updateStatus('SPINNING...', 'Good luck!', '#FF6B6B');

            const finalSymbols = this.generateFinalSymbols();
            console.log('🎰 DEBUG spin: Generated final symbols:', finalSymbols);

            // Use analog spinning instead of the old method
            this.startAnalogSpinning(finalSymbols);
        }

        generateFinalSymbols() {
            const finalSymbols = [];
            const shouldForceWin = (this.spinsCount - this.lastWinSpin) >= 10 || Math.random() < 0.3;
            
            for (let reelIndex = 0; reelIndex < 5; reelIndex++) {
                const reelSymbols = [];
                
                if (shouldForceWin && reelIndex < 3) {
                    const winningSymbol = this.getWeightedSymbol();
                    reelSymbols.push(winningSymbol, winningSymbol, winningSymbol);
                } else {
                    for (let row = 0; row < 3; row++) {
                        reelSymbols.push(this.getWeightedSymbol());
                    }
                }
                
                finalSymbols.push(reelSymbols);
            }
            
            return finalSymbols;
        }

        async onSpinComplete(finalSymbols) {
            console.log('🎰 DEBUG onSpinComplete: Spin completed, processing results');
            this.isSpinning = false;

            // Reset reel positions and classes
            this.reels.forEach((reel, reelIndex) => {
                reel.position = 0;
                reel.currentSymbols = [...finalSymbols[reelIndex], ...finalSymbols[reelIndex].slice(0, 2)];
                this.reelElements[reelIndex].className = 'reel';
            });
            
            this.render();

            const winResult = this.calculateWin(finalSymbols);
            const resultData = {
                symbols: finalSymbols,
                win_amount: winResult.winAmount,
                bet_amount: this.currentBet,
                win_combination: winResult.winCombination?.name,
                total_points: winResult.totalPoints
            };

            console.log('💰 DEBUG onSpinComplete: Win calculation - Amount:', winResult.winAmount);

            try {
                if (winResult.winAmount > 0) {
                    console.log('🏆 DEBUG onSpinComplete: Recording WIN');
                    this.lastWinSpin = this.spinsCount;
                    this.lossStreak = 0;
                    this.progressiveMultiplier = 1.0;
                    
                    let winResultApi;
                    if (window.casinoGame && typeof window.casinoGame.recordWin === 'function') {
                        winResultApi = await window.casinoGame.recordWin(this.currentBet, winResult.winAmount, resultData);
                    } else {
                        const response = await fetch('/api/game/win', {
                            method: 'POST',
                            headers: {'Content-Type': 'application/json'},
                            body: JSON.stringify({
                                game_id: this.gameId,
                                bet_amount: this.currentBet,
                                win_amount: winResult.winAmount,
                                result_data: resultData
                            })
                        });
                        winResultApi = await response.json();
                    }

                    if (winResultApi.success) {
                        this.playSound('win');
                        this.updateStatus(
                            `${winResult.winCombination?.name || 'WIN'}! ${winResult.winAmount} CHIPS!`,
                            winResult.winCombination?.description || `${winResult.totalPoints} total points`,
                            '#4ECDC4'
                        );
                        
                        if (winResultApi.new_balance !== undefined) {
                            this.balance = winResultApi.new_balance;
                        }
                        
                        this.animateWin(finalSymbols.map(reel => reel[1]));
                    } else {
                        this.updateStatus('WIN RECORDING FAILED', winResultApi.error, '#FF6B6B');
                        this.playSound('lose');
                    }
                } else {
                    console.log('💔 DEBUG onSpinComplete: Recording LOSS');
                    this.lossStreak++;
                    
                    if (this.lossStreak >= 3) {
                        this.progressiveMultiplier = Math.min(2.0, 1.0 + (this.lossStreak * 0.1));
                    }
                    
                    let lossResult;
                    if (window.casinoGame && typeof window.casinoGame.recordLoss === 'function') {
                        lossResult = await window.casinoGame.recordLoss(this.currentBet, resultData);
                    } else {
                        const response = await fetch('/api/game/lose', {
                            method: 'POST',
                            headers: {'Content-Type': 'application/json'},
                            body: JSON.stringify({
                                game_id: this.gameId,
                                bet_amount: this.currentBet,
                                result_data: resultData
                            })
                        });
                        lossResult = await response.json();
                    }

                    if (lossResult.success) {
                        this.playSound('lose');
                        this.updateStatus(
                            'TRY AGAIN', 
                            `Loss streak: ${this.lossStreak} | Multiplier: ${this.progressiveMultiplier.toFixed(1)}x`,
                            '#FF6B6B'
                        );
                        
                        if (lossResult.new_balance !== undefined) {
                            this.balance = lossResult.new_balance;
                        }
                    } else {
                        this.updateStatus('LOSS RECORDING FAILED', lossResult.error, '#FF6B6B');
                        this.playSound('lose');
                    }
                }

                this.updateDisplay();
                console.log('🎰 DEBUG onSpinComplete: Final balance:', this.balance);

            } catch (error) {
                console.error('💥 DEBUG onSpinComplete: Result recording error:', error);
                this.updateStatus('SYSTEM ERROR', 'Please try again', '#FF6B6B');
                this.playSound('lose');
            }
        }

        animateWin(winningSymbols = []) {
            winningSymbols.forEach(symbolIndex => {
                const symbolElements = document.querySelectorAll(`[data-symbol="${symbolIndex}"]`);
                symbolElements.forEach(element => {
                    element.style.animation = 'symbol-highlight 1s ease-in-out';
                    setTimeout(() => {
                        element.style.animation = '';
                    }, 1000);
                });
            });
            
            this.reelElements.forEach(reel => {
                const middleSymbol = reel.querySelector('.symbol:nth-child(2)');
                if (middleSymbol) {
                    middleSymbol.classList.add('win-animation');
                    setTimeout(() => {
                        middleSymbol.classList.remove('win-animation');
                    }, 1500);
                }
            });
        }
        
        updateDisplay() {
            const spinsCountElement = document.getElementById('spins-count');
            const multiplierElement = document.getElementById('progressive-multiplier');
            const balanceValue = this.gameContainer.querySelector('.balance-value');
            const balanceLabel = this.gameContainer.querySelector('.balance-label');
            const betValue = this.gameContainer.querySelector('.bet-value');
            const betLabel = this.gameContainer.querySelector('.bet-label');
            const spinBtn = document.getElementById('enhanced-spin-btn');
            const increaseBtn = document.getElementById('increase-bet');
            const decreaseBtn = document.getElementById('decrease-bet');
            
            if (spinsCountElement) spinsCountElement.textContent = this.spinsCount;
            if (multiplierElement) {
                multiplierElement.textContent = `${this.progressiveMultiplier.toFixed(1)}x`;
                multiplierElement.style.color = this.progressiveMultiplier > 1.0 ? '#4ECDC4' : '#FFD700';
            }
            
            if (balanceValue) {
                balanceValue.textContent = this.balance;
                balanceValue.style.color = '#FFD700';
                balanceValue.style.fontWeight = 'bold';
            }
            if (balanceLabel) {
                balanceLabel.style.color = '#FFD700';
                balanceLabel.style.opacity = '0.8';
            }
            if (betValue) {
                betValue.textContent = this.currentBet;
                betValue.style.color = '#FFD700';
                betValue.style.fontWeight = 'bold';
            }
            if (betLabel) {
                betLabel.style.color = '#FFD700';
                betLabel.style.opacity = '0.8';
            }
            
            if (spinBtn) spinBtn.disabled = this.isSpinning || this.balance < this.currentBet;
            if (increaseBtn) increaseBtn.disabled = this.currentBet >= 100;
            if (decreaseBtn) decreaseBtn.disabled = this.currentBet <= 10;

            if (window.casinoGame && typeof window.casinoGame.updateBalanceDisplay === 'function') {
                window.casinoGame.updateBalanceDisplay(this.balance);
            }
        }
    }

    // Initialize when DOM is ready
    function initGame() {
        try {
            if (document.readyState === 'loading') {
                document.addEventListener('DOMContentLoaded', () => {
                    window.slotsGame = new SlotsGame();
                });
            } else {
                window.slotsGame = new SlotsGame();
            }
        } catch (error) {
            console.error('Game initialization failed:', error);
        }
    }
    function setupSpinButton() {
        const spinBtn = document.getElementById('enhanced-spin-btn');
        
        spinBtn.addEventListener('click', function() {
            // Add spinning class
            this.classList.add('spinning');
            this.disabled = true;
            
            // Simulate spin duration (replace with your actual game logic)
            setTimeout(() => {
                this.classList.remove('spinning');
                this.disabled = false;
            }, 3000); // 3 second spin duration
        });
    }

    // Initialize the button
    document.addEventListener('DOMContentLoaded', setupSpinButton);
        // Start the game
    initGame();

})();