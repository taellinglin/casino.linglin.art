class SlotsGame {
    constructor() {
        this.game = null;
        this.symbols = [];
        this.reels = [];
        this.isSpinning = false;
        this.spinDuration = 3000; // 3 seconds
        this.currentBet = 10;
        this.balance = 1000;
        
        // Symbol configuration
        this.symbolConfig = [
            { name: 'CHERRY', value: 5, pitch: 0.8 },
            { name: 'LEMON', value: 10, pitch: 1.0 },
            { name: 'ORANGE', value: 15, pitch: 1.2 },
            { name: 'PLUM', value: 20, pitch: 1.4 },
            { name: 'BELL', value: 30, pitch: 1.6 },
            { name: 'BAR', value: 50, pitch: 1.8 },
            { name: '7', value: 100, pitch: 2.0 },
            { name: 'DIAMOND', value: 200, pitch: 2.2 },
            { name: 'WILD', value: 500, pitch: 2.4 }
        ];
        
        this.init();
    }

    init() {
        const config = {
            type: Phaser.AUTO,
            width: 600,
            height: 400,
            parent: 'game-container',
            backgroundColor: '#0a1429',
            scene: {
                preload: this.preload.bind(this),
                create: this.create.bind(this),
                update: this.update.bind(this)
            },
            scale: {
                mode: Phaser.Scale.FIT,
                autoCenter: Phaser.Scale.CENTER_BOTH
            }
        };

        this.game = new Phaser.Game(config);
    }

    preload() {
        // Load symbol images
        for (let i = 0; i < 9; i++) {
            this.game.load.image(`symbol${i}`, `/static/games/luna_slots/assets/images/symbol${i + 1}.png`);
        }
        
        // Load sound
        this.game.load.audio('spinSound', '/static/games/luna_slots/assets/sounds/spin.wav');
    }

    create() {
        this.createReels();
        this.createUI();
        this.setupAudio();
        this.updateDisplay();
    }

    createReels() {
        this.reels = [];
        const reelWidth = 120;
        const symbolHeight = 80;
        const reelsX = 100;
        const reelsY = 50;

        // Create 5 reels
        for (let reelIndex = 0; reelIndex < 5; reelIndex++) {
            const reel = {
                symbols: [],
                x: reelsX + (reelIndex * reelWidth),
                y: reelsY,
                isSpinning: false,
                spinSpeed: 0,
                targetY: 0,
                currentSymbols: []
            };

            // Create 9 symbols per reel (3 visible + 6 buffer)
            for (let row = 0; row < 9; row++) {
                // Create random symbol order for each reel
                const symbolIndex = Phaser.Math.Between(0, 8);
                const symbol = this.game.add.sprite(
                    reel.x,
                    reel.y + (row * symbolHeight),
                    `symbol${symbolIndex}`
                );

                symbol.setScale(0.8);
                symbol.setOrigin(0.5);
                symbol.reelIndex = reelIndex;
                symbol.rowIndex = row;
                symbol.symbolType = symbolIndex;

                reel.symbols.push(symbol);
                reel.currentSymbols[row] = symbolIndex;
            }

            this.reels.push(reel);
        }
    }

    createUI() {
        // Create reel borders
        for (let i = 0; i < 5; i++) {
            const graphics = this.game.add.graphics();
            graphics.lineStyle(2, 0x2a4a8c);
            graphics.strokeRect(80 + (i * 120), 45, 100, 240);
        }

        // Create winning line indicators
        const lineGraphics = this.game.add.graphics();
        lineGraphics.lineStyle(3, 0xFFD700, 0.5);
        
        // Middle line
        lineGraphics.lineBetween(80, 165, 580, 165);
        
        // Top line
        lineGraphics.lineBetween(80, 85, 580, 85);
        
        // Bottom line
        lineGraphics.lineBetween(80, 245, 580, 245);
    }

    setupAudio() {
        this.spinSound = this.game.sound.add('spinSound');
        this.lastSoundTime = 0;
        this.soundCooldown = 100; // ms between sounds
    }

    async spin() {
        if (this.isSpinning) return;

        // Use casino integration if available
        if (window.casinoGame) {
            const betResult = await window.casinoGame.placeBet(this.currentBet);
            if (!betResult.success) {
                alert(betResult.error);
                return;
            }
        } else {
            // Fallback: deduct from local balance
            if (this.balance < this.currentBet) {
                alert('Insufficient balance!');
                return;
            }
            this.balance -= this.currentBet;
            this.updateDisplay();
        }

        this.isSpinning = true;
        document.getElementById('spinButton').disabled = true;
        document.getElementById('winMessage').textContent = '';

        // Set final positions for each reel
        const finalSymbols = [];
        for (let reelIndex = 0; reelIndex < 5; reelIndex++) {
            const finalReelSymbols = [];
            for (let row = 0; row < 3; row++) {
                finalReelSymbols.push(Phaser.Math.Between(0, 8));
            }
            finalSymbols.push(finalReelSymbols);
        }

        // Start spinning animation
        this.startSpinning(finalSymbols);
    }

    startSpinning(finalSymbols) {
        const spinStartTime = this.game.time.now;
        const symbolHeight = 80;

        this.reels.forEach((reel, reelIndex) => {
            reel.isSpinning = true;
            reel.spinSpeed = 50; // Start fast
            reel.targetSymbols = finalSymbols[reelIndex];
            
            // Stagger reel stops
            reel.stopTime = spinStartTime + 1000 + (reelIndex * 400);
        });

        // Update loop for spinning
        this.game.events.on('update', () => {
            const currentTime = this.game.time.now;
            const elapsed = currentTime - spinStartTime;
            const progress = Math.min(elapsed / this.spinDuration, 1);

            this.reels.forEach((reel, reelIndex) => {
                if (!reel.isSpinning) return;

                // Slow down over time
                reel.spinSpeed = Phaser.Math.Linear(50, 0, progress);
                
                // Move symbols
                reel.symbols.forEach((symbol, symbolIndex) => {
                    symbol.y += reel.spinSpeed;
                    
                    // Wrap around
                    if (symbol.y > 50 + (9 * symbolHeight)) {
                        symbol.y = 50 - symbolHeight;
                        
                        // Assign new random symbol when wrapping
                        const newSymbolType = Phaser.Math.Between(0, 8);
                        symbol.setTexture(`symbol${newSymbolType}`);
                        symbol.symbolType = newSymbolType;
                        reel.currentSymbols[symbolIndex] = newSymbolType;
                        
                        // Play sound for symbol crossing midline
                        this.playSymbolSound(newSymbolType);
                    }
                });

                // Stop reel at designated time
                if (currentTime >= reel.stopTime) {
                    this.stopReel(reel, reelIndex, finalSymbols[reelIndex]);
                }
            });

            // Check if all reels have stopped
            if (this.reels.every(reel => !reel.isSpinning)) {
                this.game.events.off('update');
                this.onSpinComplete(finalSymbols);
            }
        });
    }

    stopReel(reel, reelIndex, targetSymbols) {
        reel.isSpinning = false;
        reel.spinSpeed = 0;

        // Align symbols to show target combination
        const symbolHeight = 80;
        const targetY = 50 + (3 * symbolHeight); // Middle position

        // Set final positions
        targetSymbols.forEach((symbolType, rowIndex) => {
            const symbolIndex = rowIndex + 3; // Show rows 3-5 (middle section)
            if (reel.symbols[symbolIndex]) {
                reel.symbols[symbolIndex].y = targetY + (rowIndex * symbolHeight);
                reel.symbols[symbolIndex].setTexture(`symbol${symbolType}`);
                reel.symbols[symbolIndex].symbolType = symbolType;
                reel.currentSymbols[symbolIndex] = symbolType;
            }
        });
    }

    playSymbolSound(symbolType) {
        const now = this.game.time.now;
        if (now - this.lastSoundTime < this.soundCooldown) return;

        const config = this.symbolConfig[symbolType];
        if (config && this.spinSound) {
            // Create new sound instance with pitch variation
            const sound = this.game.sound.add('spinSound', {
                rate: config.pitch,
                volume: 0.3
            });
            sound.play();
            this.lastSoundTime = now;
        }
    }

    async onSpinComplete(finalSymbols) {
        this.isSpinning = false;
        document.getElementById('spinButton').disabled = false;

        // Calculate win
        const winAmount = this.calculateWin(finalSymbols);
        
        // Use casino integration if available
        if (window.casinoGame) {
            if (winAmount > 0) {
                const result = await window.casinoGame.recordWin(this.currentBet, winAmount, {
                    symbols: finalSymbols,
                    winAmount: winAmount
                });
                if (result.success) {
                    this.updateDisplay();
                }
            } else {
                const result = await window.casinoGame.recordLoss(this.currentBet, {
                    symbols: finalSymbols
                });
                if (result.success) {
                    this.updateDisplay();
                }
            }
        } else {
            // Fallback: update local balance
            if (winAmount > 0) {
                this.balance += winAmount;
                document.getElementById('winMessage').textContent = `WINNER! ${winAmount} chips!`;
            } else {
                document.getElementById('winMessage').textContent = 'TRY AGAIN!';
            }
            this.updateDisplay();
        }

        // Highlight winning lines
        this.highlightWinningLines(finalSymbols);
    }

    calculateWin(finalSymbols) {
        let totalWin = 0;
        
        // Check each row
        for (let row = 0; row < 3; row++) {
            const firstSymbol = finalSymbols[0][row];
            let isWin = true;
            
            for (let reel = 1; reel < 5; reel++) {
                if (finalSymbols[reel][row] !== firstSymbol) {
                    isWin = false;
                    break;
                }
            }
            
            if (isWin) {
                const symbolConfig = this.symbolConfig[firstSymbol];
                if (symbolConfig) {
                    totalWin += this.currentBet * symbolConfig.value;
                }
            }
        }
        
        return totalWin;
    }

    highlightWinningLines(finalSymbols) {
        // This would add visual effects to winning lines
        // Implementation depends on your specific requirements
    }

    updateDisplay() {
        if (window.casinoGame) {
            // Balance will be updated via casino integration callbacks
            return;
        }
        
        document.getElementById('balance').textContent = this.balance;
        document.getElementById('betAmount').textContent = this.currentBet;
    }

    increaseBet() {
        this.currentBet = Math.min(100, this.currentBet + 10);
        this.updateDisplay();
    }

    decreaseBet() {
        this.currentBet = Math.max(10, this.currentBet - 10);
        this.updateDisplay();
    }

    maxBet() {
        this.currentBet = 100;
        this.updateDisplay();
    }

    resetGame() {
        this.balance = 1000;
        this.currentBet = 10;
        this.updateDisplay();
        document.getElementById('winMessage').textContent = '';
    }
}

// Initialize game when page loads
let slotsGame;

document.addEventListener('DOMContentLoaded', function() {
    slotsGame = new SlotsGame();
    
    // Setup event listeners
    document.getElementById('spinButton').addEventListener('click', () => slotsGame.spin());
    document.getElementById('increaseBet').addEventListener('click', () => slotsGame.increaseBet());
    document.getElementById('decreaseBet').addEventListener('click', () => slotsGame.decreaseBet());
    document.getElementById('maxBet').addEventListener('click', () => slotsGame.maxBet());
    document.getElementById('resetGame').addEventListener('click', () => slotsGame.resetGame());
    
    // Populate paytable
    const paytableList = document.getElementById('paytableList');
    slotsGame.symbolConfig.forEach((symbol, index) => {
        const li = document.createElement('li');
        li.innerHTML = `
            <div class="symbol-preview">
                <img src="/static/games/luna_slots/assets/images/symbol${index + 1}.png" 
                     alt="${symbol.name}" class="symbol-img"
                     onerror="this.style.display='none'">
                <span>${symbol.name}</span>
            </div>
            <span>x${symbol.value} Bet</span>
        `;
        paytableList.appendChild(li);
    });
});

// Casino integration callback
if (window.casinoGame) {
    document.addEventListener('casinoGameReady', function() {
        // Update balance from casino system
        window.casinoGame.getBalance().then(result => {
            if (result.success) {
                document.getElementById('balance').textContent = result.balance;
            }
        });
    });
}