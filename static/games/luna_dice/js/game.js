// SES/Endo-compatible dice game - CONVERTED FROM SLOTS WITH SAME GRAPHICS AND SOUNDS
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
    
    class DiceGame {
        constructor() {
            this.isRolling = false;
            this.rollDuration = 2000;
            this.currentBet = 10;
            this.balance = 0;
            this.diceValues = [1, 1, 1, 1, 1];
            this.diceElements = [];
            this.sounds = {};
            this.assetsLoaded = false;
            this.gameContainer = null;
            this.gameId = 'luna_dice';
            this.rollsCount = 0;
            this.lastWinRoll = 0;
            
            // Use the same symbol configuration for dice faces
            this.diceFaces = [
                { 
                    name: 'ONE', 
                    value: 1,
                    points: 1,
                    pitch: 0.8, 
                    image: 'symbol1.png', 
                    emoji: '⚀', 
                    color: '#FF6B6B'
                },
                { 
                    name: 'TWO', 
                    value: 2,
                    points: 2,
                    pitch: 1.0, 
                    image: 'symbol2.png', 
                    emoji: '⚁', 
                    color: '#FFD93D'
                },
                { 
                    name: 'THREE', 
                    value: 3,
                    points: 3,
                    pitch: 1.2, 
                    image: 'symbol3.png', 
                    emoji: '⚂', 
                    color: '#FF9F45'
                },
                { 
                    name: 'FOUR', 
                    value: 4,
                    points: 4,
                    pitch: 1.4, 
                    image: 'symbol4.png', 
                    emoji: '⚃', 
                    color: '#6B5B95'
                },
                { 
                    name: 'FIVE', 
                    value: 5,
                    points: 5,
                    pitch: 1.6, 
                    image: 'symbol5.png', 
                    emoji: '⚄', 
                    color: '#FFD700'
                },
                { 
                    name: 'SIX', 
                    value: 6,
                    points: 6,
                    pitch: 1.8, 
                    image: 'symbol6.png', 
                    emoji: '⚅', 
                    color: '#4ECDC4'
                }
            ];

            // Dice combinations (using same win structure)
            this.diceCombinations = [
                {
                    name: "YAHTZEE",
                    description: "5 of a kind",
                    pattern: "five_of_kind",
                    multiplier: 50,
                    points: 100
                },
                {
                    name: "FOUR OF A KIND",
                    description: "4 of a kind",
                    pattern: "four_of_kind",
                    multiplier: 10,
                    points: 50
                },
                {
                    name: "FULL HOUSE",
                    description: "3 of a kind + pair",
                    pattern: "full_house",
                    multiplier: 8,
                    points: 40
                },
                {
                    name: "STRAIGHT",
                    description: "1-2-3-4-5 or 2-3-4-5-6",
                    pattern: "straight",
                    multiplier: 6,
                    points: 30
                },
                {
                    name: "THREE OF A KIND",
                    description: "3 of a kind",
                    pattern: "three_of_kind",
                    multiplier: 4,
                    points: 20
                },
                {
                    name: "TWO PAIR",
                    description: "Two pairs",
                    pattern: "two_pair",
                    multiplier: 2,
                    points: 15
                },
                {
                    name: "ONE PAIR",
                    description: "One pair",
                    pattern: "one_pair",
                    multiplier: 1.5,
                    points: 10
                },
                {
                    name: "HIGH ROLL",
                    description: "Total 20+ points",
                    pattern: "high_roll",
                    multiplier: 1.2,
                    points: 5
                }
            ];

            // Progressive jackpot
            this.progressiveMultiplier = 1.0;
            this.lossStreak = 0;
            
            // Rolling physics
            this.rollStartTime = 0;
            this.rollSoundInterval = null;
            
            this.init();
        }

        async init() {
            try {
                this.gameContainer = document.getElementById('game-container');
                if (!this.gameContainer) {
                    throw new Error('Game container not found');
                }
                
                console.log('Creating enhanced DOM dice game...');
                
                // Load user's actual balance first
                await this.loadUserBalance();
                
                // Create enhanced DOM game interface
                this.createEnhancedGame();
                
                // Load assets
                await this.loadAssets();
                
                this.createDice();
                this.render();
                this.setupEventListeners();
                
                console.log('Enhanced dice game initialized successfully');
                
            } catch (error) {
                console.error('Failed to initialize game:', error);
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
                <div class="enhanced-dice">
                    <!-- Enhanced Header with Stats -->
                    <div class="enhanced-header">
                        <div class="balance-display">
                            <span class="balance-label">Balance:</span>
                            <span class="balance-value">${this.balance}</span>
                        </div>
                        <div class="stats-display">
                            <div class="stat">
                                <span class="stat-label">Rolls:</span>
                                <span class="stat-value" id="rolls-count">0</span>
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

                    <!-- Dice Combinations Display -->
                    <div class="combinations-display" id="combinations-display">
                        <div class="combinations-label">Dice Combinations:</div>
                        <div class="combinations-grid" id="combinations-grid"></div>
                    </div>

                    <!-- Dice Area -->
                    <div class="dice-area">
                        <div class="dice-container" id="dice-container">
                            <div class="dice" id="dice-0">
                                <div class="dice-face" id="dice-face-0"></div>
                            </div>
                            <div class="dice" id="dice-1">
                                <div class="dice-face" id="dice-face-1"></div>
                            </div>
                            <div class="dice" id="dice-2">
                                <div class="dice-face" id="dice-face-2"></div>
                            </div>
                            <div class="dice" id="dice-3">
                                <div class="dice-face" id="dice-face-3"></div>
                            </div>
                            <div class="dice" id="dice-4">
                                <div class="dice-face" id="dice-face-4"></div>
                            </div>
                        </div>
                    </div>

                    <button class="roll-btn-float" id="enhanced-roll-btn">
                        <div class="glow-effect"></div>
                        <!-- Floating particles -->
                        Roll!
                        <div class="particle" style="--tx: 15px; --ty: -25px;"></div>
                        <div class="particle" style="--tx: -15px; --ty: -25px;"></div>
                        <div class="particle" style="--tx: 20px; --ty: 15px;"></div>
                        <div class="particle" style="--tx: -20px; --ty: 15px;"></div>
                        <div class="particle" style="--tx: 25px; --ty: -15px;"></div>
                        <div class="particle" style="--tx: -25px; --ty: -15px;"></div>
                    </button>

                    <!-- Enhanced Status with Win Info -->
                    <div class="enhanced-status">
                        <div class="status-main" id="status-main">READY TO ROLL</div>
                        <div class="status-detail" id="status-detail">Place your bet and roll the dice!</div>
                    </div>
                </div>
            `;
            
            // Add enhanced styles
            this.addEnhancedStyles();
            
            // Store dice elements
            this.diceElements = [];
            for (let i = 0; i < 5; i++) {
                this.diceElements[i] = document.getElementById(`dice-${i}`);
            }

            // Create combinations grid
            this.createCombinationsGrid();
        }

        createCombinationsGrid() {
            const combinationsGrid = document.getElementById('combinations-grid');
            if (!combinationsGrid) return;

            combinationsGrid.innerHTML = this.diceCombinations.map(combo => `
                <div class="combo-item" data-combo="${combo.pattern}">
                    <span class="combo-name">${combo.name}</span>
                    <span class="combo-multiplier">${combo.multiplier}x</span>
                    <span class="combo-desc">${combo.description}</span>
                </div>
            `).join('');
        }

        addEnhancedStyles() {
            const styles = `
                .enhanced-dice {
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
                
                .combinations-display {
                    background: rgba(255, 215, 0, 0.1);
                    border: 1px solid #FFD700;
                    border-radius: 10px;
                    padding: 10px;
                    margin: 10px 0;
                }
                
                .combinations-label {
                    color: #FFD700;
                    font-weight: bold;
                    margin-bottom: 8px;
                    font-size: 14px;
                }
                
                .combinations-grid {
                    display: grid;
                    grid-template-columns: repeat(4, 1fr);
                    gap: 8px;
                }
                
                .combo-item {
                    display: flex;
                    flex-direction: column;
                    gap: 4px;
                    padding: 8px;
                    background: rgba(255, 255, 255, 0.1);
                    border-radius: 8px;
                    font-size: 11px;
                    text-align: center;
                }
                
                .combo-name {
                    color: #FFD700;
                    font-weight: bold;
                }
                
                .combo-multiplier {
                    color: #4ECDC4;
                    font-weight: bold;
                    font-size: 12px;
                }
                
                .combo-desc {
                    color: #FFFFFF;
                    opacity: 0.8;
                    font-size: 10px;
                }
                
                .dice-area {
                    display: flex;
                    justify-content: center;
                    margin: 20px 0;
                    position: relative;
                }
                
                .dice-container {
                    display: flex;
                    gap: 15px;
                    justify-content: center;
                    align-items: center;
                    flex-wrap: wrap;
                }
                
                .dice {
                    width: 80px;
                    height: 80px;
                    background: #002c838c;
                    border: 3px solid #ffee00ff;
                    border-radius: 12px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    position: relative;
                    transition: all 0.3s ease;
                }
                
                .dice.rolling {
                    animation: diceRoll 0.5s ease-in-out infinite;
                }
                
                .dice.win {
                    background: rgba(255, 215, 0, 0.5);
                    box-shadow: 0 0 25px gold;
                    animation: win-pulse 0.5s ease-in-out infinite;
                }
                
                .dice-face {
                    width: 100%;
                    height: 100%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 48px;
                    font-weight: bold;
                }
                
                .dice-img {
                    width: 60px !important;
                    height: 60px !important;
                    object-fit: contain;
                    filter: drop-shadow(2px 2px 4px rgba(0,0,0,0.5));
                }
                
                .roll-btn-float {
                    width: 200px;
                    height: 200px;
                    background: url('/static/games/luna_dice/assets/images/spin.png') center/contain no-repeat;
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

                .roll-btn-float::before {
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
                .roll-btn-float::after {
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

                .roll-btn-float:hover:not(:disabled) {
                    animation: floatHover 2s ease-in-out infinite;
                    filter: drop-shadow(0 0 30px rgba(255, 215, 0, 0.8)) brightness(1.2);
                    transform: scale(1.1);
                }

                .roll-btn-float:hover:not(:disabled)::before {
                    opacity: 1;
                }

                .roll-btn-float:hover:not(:disabled)::after {
                    transform: rotate(45deg) translateX(100%);
                }

                /* Enhanced glow effect on hover */
                .roll-btn-float:hover:not(:disabled) .glow-effect {
                    opacity: 1;
                    animation: glowPulse 1s ease-in-out infinite;
                }

                .roll-btn-float:active:not(:disabled) {
                    transform: scale(0.95);
                    filter: drop-shadow(0 0 15px rgba(255, 215, 0, 0.6));
                    animation: none;
                }

                .roll-btn-float.rolling {
                    background: url('/static/games/luna_dice/assets/images/spin.png') center/contain no-repeat;
                    opacity: 0.7;
                    animation: spinFloat 1s ease-in-out infinite, transparencyPulse 1.5s ease-in-out infinite;
                    filter: drop-shadow(0 0 25px rgba(255, 255, 255, 0.5)) brightness(1.3);
                    cursor: not-allowed;
                }

                .roll-btn-float.rolling::before {
                    opacity: 1;
                    background: radial-gradient(circle, rgba(255, 255, 255, 0.3) 0%, rgba(255, 215, 0, 0.2) 50%, transparent 70%);
                    animation: glowPulse 1s ease-in-out infinite;
                }

                .roll-btn-float.rolling::after {
                    display: none; /* Hide shimmer during roll */
                }

                .roll-btn-float:disabled {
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

                @keyframes diceRoll {
                    0%, 100% {
                        transform: rotate(0deg) scale(1);
                    }
                    25% {
                        transform: rotate(90deg) scale(1.1);
                    }
                    50% {
                        transform: rotate(180deg) scale(1);
                    }
                    75% {
                        transform: rotate(270deg) scale(1.1);
                    }
                }

                @keyframes win-pulse {
                    0% { transform: scale(1); }
                    50% { transform: scale(1.1); }
                    100% { transform: scale(1); }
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

                .roll-btn-float:hover:not(:disabled) .particle {
                    animation: floatParticles 2s ease-in-out infinite;
                }

                .roll-btn-float .particle:nth-child(1) { top: 15%; left: 15%; animation-delay: 0s; }
                .roll-btn-float .particle:nth-child(2) { top: 15%; right: 15%; animation-delay: 0.2s; }
                .roll-btn-float .particle:nth-child(3) { bottom: 15%; left: 15%; animation-delay: 0.4s; }
                .roll-btn-float .particle:nth-child(4) { bottom: 15%; right: 15%; animation-delay: 0.6s; }
                .roll-btn-float .particle:nth-child(5) { top: 50%; left: 10%; animation-delay: 0.8s; }
                .roll-btn-float .particle:nth-child(6) { top: 50%; right: 10%; animation-delay: 1s; }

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
            `;
            
            const styleSheet = document.createElement('style');
            styleSheet.textContent = styles;
            document.head.appendChild(styleSheet);
        }

        async loadAssets() {
            try {
                console.log('Loading assets for enhanced dice game...');
                
                // Load dice face images
                this.diceImages = [];
                const loadPromises = this.diceFaces.map((face, index) => {
                    return new Promise((resolve) => {
                        const img = new Image();
                        img.onload = () => {
                            this.diceImages[index] = {
                                element: img,
                                emoji: face.emoji,
                                color: face.color
                            };
                            resolve(true);
                        };
                        img.onerror = () => {
                            this.diceImages[index] = {
                                emoji: face.emoji,
                                color: face.color
                            };
                            resolve(false);
                        };
                        img.src = `/static/games/luna_dice/assets/images/${face.image}`;
                    });
                });

                // Load the same sounds
                this.sounds = {
                    increase: new Audio('/static/games/luna_dice/assets/sounds/inc.wav'),
                    decrease: new Audio('/static/games/luna_dice/assets/sounds/dec.wav'),
                    win: new Audio('/static/games/luna_dice/assets/sounds/win.wav'),
                    lose: new Audio('/static/games/luna_dice/assets/sounds/lose.wav'),
                    diceRoll: new Audio('/static/games/luna_dice/assets/sounds/reel_stop.wav')
                };

                // Preload all spin sound variations for dice rolling
                for (let i = 1; i <= 9; i++) {
                    this.sounds[`roll${i}`] = new Audio(`/static/games/luna_dice/assets/sounds/spin - ${i}.wav`);
                }

                Object.values(this.sounds).forEach(sound => {
                    sound.volume = 0.6;
                });
                
                await Promise.all(loadPromises);
                this.assetsLoaded = true;
                console.log('Dice game assets loaded successfully');
                
            } catch (error) {
                console.error('Asset loading error:', error);
                this.assetsLoaded = true;
            }
        }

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

        playDiceSound(diceIndex) {
            if (!this.assetsLoaded) return;
            
            try {
                // Use different roll sounds for each dice
                const soundFile = `roll${(diceIndex % 9) + 1}.wav`;
                const soundPath = `/static/games/luna_dice/assets/sounds/${soundFile}`;
                
                const soundClone = new Audio(soundPath);
                soundClone.volume = 0.4;
                soundClone.play().catch(() => {});
            } catch (error) {
                console.log('Dice sound play error:', error);
            }
        }

        createDice() {
            this.diceValues = [1, 1, 1, 1, 1]; // Start with all ones
        }

        render() {
            this.diceValues.forEach((value, index) => {
                const diceElement = this.diceElements[index];
                const faceElement = document.getElementById(`dice-face-${index}`);
                
                if (!diceElement || !faceElement) return;
                
                const faceData = this.diceImages[value - 1]; // Convert 1-6 to 0-5 index
                
                faceElement.innerHTML = '';
                if (faceData && faceData.element) {
                    const img = faceData.element.cloneNode();
                    img.className = 'dice-img';
                    faceElement.appendChild(img);
                } else if (faceData) {
                    faceElement.textContent = faceData.emoji;
                    faceElement.style.fontSize = '48px';
                }
            });
            
            this.updateDisplay();
        }

        startRollingSounds() {
            // Play initial dice sounds
            this.diceValues.forEach((value, index) => {
                setTimeout(() => {
                    this.playDiceSound(index);
                }, index * 100);
            });
            
            // Continuous dice sounds during rolling
            this.rollSoundInterval = setInterval(() => {
                this.diceValues.forEach((value, index) => {
                    if (this.isRolling) {
                        this.playDiceSound(index);
                    }
                });
            }, 200);
        }

        stopRollingSounds() {
            if (this.rollSoundInterval) {
                clearInterval(this.rollSoundInterval);
                this.rollSoundInterval = null;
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

        calculateWin(diceValues) {
            let totalWin = 0;
            let winCombination = null;
            
            // Sort dice values for easier combination checking
            const sortedValues = [...diceValues].sort((a, b) => a - b);
            const valueCounts = {};
            sortedValues.forEach(value => {
                valueCounts[value] = (valueCounts[value] || 0) + 1;
            });
            
            const counts = Object.values(valueCounts).sort((a, b) => b - a);
            const totalPoints = diceValues.reduce((sum, value) => sum + value, 0);
            
            // Check combinations in order of value
            for (const combo of this.diceCombinations) {
                if (this.checkDiceCombination(sortedValues, counts, totalPoints, combo)) {
                    winCombination = combo;
                    const baseWin = this.currentBet * combo.multiplier;
                    totalWin = Math.floor(baseWin * this.progressiveMultiplier);
                    break;
                }
            }
            
            return {
                winAmount: totalWin,
                winCombination: winCombination,
                totalPoints: totalPoints
            };
        }

        checkDiceCombination(sortedValues, counts, totalPoints, combination) {
            switch (combination.pattern) {
                case "five_of_kind":
                    return counts[0] === 5;
                    
                case "four_of_kind":
                    return counts[0] === 4;
                    
                case "full_house":
                    return counts[0] === 3 && counts[1] === 2;
                    
                case "straight":
                    const straight1 = sortedValues.join('') === '12345';
                    const straight2 = sortedValues.join('') === '23456';
                    return straight1 || straight2;
                    
                case "three_of_kind":
                    return counts[0] === 3;
                    
                case "two_pair":
                    return counts[0] === 2 && counts[1] === 2;
                    
                case "one_pair":
                    return counts[0] === 2;
                    
                case "high_roll":
                    return totalPoints >= 20;
                    
                default:
                    return false;
            }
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
            const rollBtn = document.getElementById('enhanced-roll-btn');
            const increaseBtn = document.getElementById('increase-bet');
            const decreaseBtn = document.getElementById('decrease-bet');
            
            if (rollBtn) rollBtn.addEventListener('click', () => this.roll());
            if (increaseBtn) increaseBtn.addEventListener('click', () => this.increaseBet());
            if (decreaseBtn) decreaseBtn.addEventListener('click', () => this.decreaseBet());
        }

        async roll() {
            if (this.isRolling) return;

            if (!this.assetsLoaded) {
                this.updateStatus('Loading...', 'Please wait...', '#FF6B6B');
                return;
            }

            console.log('🎲 DEBUG roll: Starting roll process');
            console.log('💰 DEBUG roll: Current balance:', this.balance, 'Bet amount:', this.currentBet);

            // Check if user has sufficient balance
            if (this.balance < this.currentBet) {
                console.log('❌ DEBUG roll: Insufficient balance - Blocking roll');
                this.updateStatus('INSUFFICIENT BALANCE', 'Please add more chips', '#FF6B6B');
                this.playSound('lose');
                return;
            }

            // Use casino integration to place bet
            let betResult;
            if (window.casinoGame && typeof window.casinoGame.placeBet === 'function') {
                try {
                    console.log('🎯 DEBUG roll: Using casinoGame.placeBet()');
                    betResult = await window.casinoGame.placeBet(this.currentBet);
                    console.log('🎯 DEBUG roll: Bet result from casinoGame:', betResult);
                    
                    if (!betResult.success) {
                        console.log('❌ DEBUG roll: Bet failed:', betResult.error);
                        this.updateStatus('BET FAILED', betResult.error || 'Please try again', '#FF6B6B');
                        this.playSound('lose');
                        return;
                    }
                    
                    // Update balance from bet result
                    this.balance = betResult.balance;
                    console.log('✅ DEBUG roll: Bet successful, new balance:', this.balance);
                    
                } catch (error) {
                    console.error('❌ DEBUG roll: Error placing bet:', error);
                    this.updateStatus('BET ERROR', 'Please try again', '#FF6B6B');
                    this.playSound('lose');
                    return;
                }
            } else {
                // Fallback: simulate bet placement
                console.log('⚠️ DEBUG roll: Using fallback bet placement');
                this.balance -= this.currentBet;
                betResult = { success: true, balance: this.balance };
            }

            this.isRolling = true;
            this.rollsCount++;
            this.rollStartTime = Date.now();

            // Update UI for rolling state
            const rollBtn = document.getElementById('enhanced-roll-btn');
            if (rollBtn) rollBtn.classList.add('rolling');
            
            this.updateStatus('ROLLING...', 'Good luck!', '#FFD700');
            this.startRollingSounds();

            // Add rolling animation to dice
            this.diceElements.forEach(dice => {
                if (dice) dice.classList.add('rolling');
            });

            // Simulate dice rolling with physics
            const rollDuration = this.rollDuration;
            const startTime = Date.now();
            
            const rollDice = () => {
                const elapsed = Date.now() - startTime;
                const progress = Math.min(elapsed / rollDuration, 1);
                
                // Update dice values during roll
                this.diceValues = this.diceValues.map(() => 
                    Math.floor(Math.random() * 6) + 1
                );
                this.render();
                
                if (progress < 1) {
                    requestAnimationFrame(rollDice);
                } else {
                    this.finishRoll();
                }
            };
            
            requestAnimationFrame(rollDice);
        }

        async finishRoll() {
            console.log('🎲 DEBUG finishRoll: Finishing roll');
            
            // Stop rolling sounds
            this.stopRollingSounds();
            
            // Remove rolling animation
            this.diceElements.forEach(dice => {
                if (dice) dice.classList.remove('rolling');
            });
            
            // Generate final dice values
            this.diceValues = Array.from({length: 5}, () => Math.floor(Math.random() * 6) + 1);
            this.render();
            
            // Calculate win
            const result = this.calculateWin(this.diceValues);
            const winAmount = result.winAmount;
            const winCombination = result.winCombination;
            
            console.log('🎲 DEBUG finishRoll: Dice values:', this.diceValues);
            console.log('💰 DEBUG finishRoll: Win amount:', winAmount, 'Combination:', winCombination);
            
            // Process win through casino integration
            let finalBalance = this.balance;
            
            if (winAmount > 0) {
                if (window.casinoGame && typeof window.casinoGame.processWin === 'function') {
                    try {
                        console.log('🎯 DEBUG finishRoll: Processing win via casinoGame');
                        const winResult = await window.casinoGame.processWin(winAmount);
                        console.log('🎯 DEBUG finishRoll: Win result:', winResult);
                        
                        if (winResult.success) {
                            finalBalance = winResult.balance;
                            this.lastWinRoll = this.rollsCount;
                            this.lossStreak = 0;
                            console.log('✅ DEBUG finishRoll: Win processed successfully');
                        } else {
                            console.warn('⚠️ DEBUG finishRoll: Win processing failed:', winResult.error);
                        }
                    } catch (error) {
                        console.error('❌ DEBUG finishRoll: Error processing win:', error);
                    }
                } else {
                    // Fallback: simulate win
                    console.log('⚠️ DEBUG finishRoll: Using fallback win processing');
                    finalBalance += winAmount;
                    this.lastWinRoll = this.rollsCount;
                    this.lossStreak = 0;
                }
                
                // Play win sound and show celebration
                this.playSound('win');
                this.showWinCelebration(winAmount, winCombination);
                
            } else {
                // No win
                this.playSound('lose');
                this.lossStreak++;
                this.updateStatus('NO WIN', 'Better luck next time!', '#FF6B6B');
            }
            
            // Update progressive multiplier based on loss streak
            this.updateProgressiveMultiplier();
            
            // Update balance
            this.balance = finalBalance;
            console.log('💰 DEBUG finishRoll: Final balance:', this.balance);
            
            // Update UI
            this.updateDisplay();
            
            // Reset rolling state
            this.isRolling = false;
            const rollBtn = document.getElementById('enhanced-roll-btn');
            if (rollBtn) rollBtn.classList.remove('rolling');
            
            // Highlight winning dice
            if (winCombination) {
                this.highlightWinningDice();
            }
        }

        updateProgressiveMultiplier() {
            // Increase multiplier after consecutive losses
            const baseMultiplier = 1.0;
            const streakBonus = Math.min(this.lossStreak * 0.1, 2.0); // Cap at 3.0x
            this.progressiveMultiplier = baseMultiplier + streakBonus;
            
            console.log('📈 DEBUG: Loss streak:', this.lossStreak, 'Multiplier:', this.progressiveMultiplier.toFixed(2));
        }

        showWinCelebration(winAmount, winCombination) {
            const statusColor = '#4ECDC4';
            let statusMessage = `WIN: ${winAmount}`;
            let statusDetail = winCombination ? `${winCombination.name}!` : 'Nice roll!';
            
            if (this.progressiveMultiplier > 1.0) {
                statusDetail += ` (${this.progressiveMultiplier.toFixed(2)}x Multiplier!)`;
            }
            
            this.updateStatus(statusMessage, statusDetail, statusColor);
            
            // Add win animation to dice
            this.diceElements.forEach(dice => {
                if (dice) dice.classList.add('win');
            });
            
            // Remove win animation after delay
            setTimeout(() => {
                this.diceElements.forEach(dice => {
                    if (dice) dice.classList.remove('win');
                });
            }, 2000);
        }

        highlightWinningDice() {
            // For now, highlight all dice on any win
            // In a more advanced version, you could highlight specific dice based on the combination
            this.diceElements.forEach(dice => {
                if (dice) dice.classList.add('win');
            });
            
            setTimeout(() => {
                this.diceElements.forEach(dice => {
                    if (dice) dice.classList.remove('win');
                });
            }, 1500);
        }

        updateDisplay() {
            // Update balance display
            const balanceElement = document.querySelector('.balance-value');
            if (balanceElement) {
                balanceElement.textContent = this.balance;
            }
            
            // Update bet display
            const betElement = document.querySelector('.bet-value');
            if (betElement) {
                betElement.textContent = this.currentBet;
            }
            
            // Update stats
            const rollsElement = document.getElementById('rolls-count');
            if (rollsElement) {
                rollsElement.textContent = this.rollsCount;
            }
            
            const multiplierElement = document.getElementById('progressive-multiplier');
            if (multiplierElement) {
                multiplierElement.textContent = `${this.progressiveMultiplier.toFixed(2)}x`;
            }
            
            // Update bet buttons state
            const decreaseBtn = document.getElementById('decrease-bet');
            const increaseBtn = document.getElementById('increase-bet');
            
            if (decreaseBtn) {
                decreaseBtn.disabled = this.currentBet <= 10;
            }
            
            if (increaseBtn) {
                increaseBtn.disabled = this.currentBet >= 100;
            }
            
            // Update roll button state
            const rollBtn = document.getElementById('enhanced-roll-btn');
            if (rollBtn) {
                rollBtn.disabled = this.balance < this.currentBet;
            }
        }
    }

    // Initialize game when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            window.diceGame = new DiceGame();
        });
    } else {
        window.diceGame = new DiceGame();
    }

})();