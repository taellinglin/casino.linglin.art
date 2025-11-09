// static/js/game-integration.js
class CasinoGameIntegration {
    constructor(gameId) {
        this.gameId = gameId;
        this.baseUrl = '/api/game';
    }

    async getBalance() {
        try {
            const response = await fetch(`${this.baseUrl}/balance`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('Error getting balance:', error);
            return { success: false, error: 'Network error' };
        }
    }

    async placeBet(betAmount) {
        try {
            const response = await fetch(`${this.baseUrl}/bet`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    game_id: this.gameId,
                    bet_amount: betAmount
                })
            });
            return await response.json();
        } catch (error) {
            console.error('Error placing bet:', error);
            return { success: false, error: 'Network error' };
        }
    }

    async recordWin(betAmount, winAmount, resultData = null) {
        try {
            const response = await fetch(`${this.baseUrl}/win`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    game_id: this.gameId,
                    bet_amount: betAmount,
                    win_amount: winAmount,
                    result_data: resultData
                })
            });
            return await response.json();
        } catch (error) {
            console.error('Error recording win:', error);
            return { success: false, error: 'Network error' };
        }
    }

    async recordLoss(betAmount, resultData = null) {
        try {
            const response = await fetch(`${this.baseUrl}/lose`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    game_id: this.gameId,
                    bet_amount: betAmount,
                    result_data: resultData
                })
            });
            return await response.json();
        } catch (error) {
            console.error('Error recording loss:', error);
            return { success: false, error: 'Network error' };
        }
    }

    async spin(betAmount, winAmount, resultData = null) {
        try {
            const response = await fetch(`${this.baseUrl}/spin`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    game_id: this.gameId,
                    bet_amount: betAmount,
                    win_amount: winAmount,
                    result_data: resultData
                })
            });
            return await response.json();
        } catch (error) {
            console.error('Error processing spin:', error);
            return { success: false, error: 'Network error' };
        }
    }

    // Helper to update UI with new balance
    updateBalanceDisplay(newBalance) {
        const balanceElements = document.querySelectorAll('.balance-display, .chip-balance');
        balanceElements.forEach(element => {
            element.textContent = newBalance.toFixed(2);
        });
    }
}

// Global instance
window.CasinoGameIntegration = CasinoGameIntegration;