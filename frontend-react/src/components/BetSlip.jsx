import { useState } from 'react';
import { useWallet } from '../context/WalletContext';
import api from '../services/api';
import './BetSlip.css';

/**
 * Professional bet execution panel with one-click betting toggle
 */
const BetSlip = ({ selectedMatch, onBetPlaced }) => {
    const { balance, exposure, exposurePercentage, riskLevel } = useWallet();
    const [oneClickMode, setOneClickMode] = useState(false);
    const [stake, setStake] = useState(10);
    const [isPlacingBet, setIsPlacingBet] = useState(false);

    const placeBet = async (betType) => {
        if (!selectedMatch) return;

        if (!oneClickMode) {
            // Show confirmation dialog
            const confirmed = window.confirm(
                `Place $${stake} bet on ${betType}?`
            );
            if (!confirmed) return;
        }

        setIsPlacingBet(true);
        try {
            await api.placeBet({
                match_id: selectedMatch.id,
                bet_type: betType,
                stake,
            });

            onBetPlaced?.();
            alert('Bet placed successfully!');
        } catch (error) {
            alert('Failed to place bet: ' + error.message);
        } finally {
            setIsPlacingBet(false);
        }
    };

    const getRiskColor = () => {
        if (riskLevel === 'high') return '#ef4444';
        if (riskLevel === 'medium') return '#f59e0b';
        return '#10b981';
    };

    return (
        <div className="bet-slip">
            <div className="bet-slip-header">
                <h3>Bet Slip</h3>
                <label className="one-click-toggle">
                    <input
                        type="checkbox"
                        checked={oneClickMode}
                        onChange={(e) => setOneClickMode(e.target.checked)}
                    />
                    <span>One-Click</span>
                </label>
            </div>

            {/* Exposure Gauge */}
            <div className="exposure-section">
                <div className="exposure-label">
                    <span>Current Exposure</span>
                    <span>${exposure.toFixed(2)} / ${(balance * 0.25).toFixed(2)}</span>
                </div>
                <div className="exposure-bar">
                    <div
                        className="exposure-fill"
                        style={{
                            width: `${Math.min(exposurePercentage, 100)}%`,
                            backgroundColor: getRiskColor(),
                        }}
                    />
                </div>
                <div className="risk-indicator" style={{ color: getRiskColor() }}>
                    Risk Level: {riskLevel.toUpperCase()}
                </div>
            </div>

            {/* Stake Input */}
            <div className="stake-section">
                <label>Stake Amount ($)</label>
                <input
                    type="number"
                    value={stake}
                    onChange={(e) => setStake(Number(e.target.value))}
                    min="1"
                    max={balance}
                    step="5"
                    className="stake-input"
                />
                <div className="quick-stakes">
                    {[10, 25, 50, 100].map(amount => (
                        <button
                            key={amount}
                            onClick={() => setStake(amount)}
                            className="quick-stake-btn"
                            disabled={amount > balance}
                        >
                            ${amount}
                        </button>
                    ))}
                </div>
            </div>

            {/* Selected Match Info */}
            {selectedMatch ? (
                <div className="selected-match">
                    <div className="match-name">{selectedMatch.match}</div>
                    <div className="match-odds">
                        <div className="odds-item">
                            <span>Home</span>
                            <span>{selectedMatch.home_odds?.toFixed(2)}</span>
                        </div>
                        <div className="odds-item">
                            <span>Draw</span>
                            <span>{selectedMatch.draw_odds?.toFixed(2)}</span>
                        </div>
                        <div className="odds-item">
                            <span>Away</span>
                            <span>{selectedMatch.away_odds?.toFixed(2)}</span>
                        </div>
                    </div>

                    {/* Bet Buttons */}
                    <div className="bet-actions">
                        <button
                            onClick={() => placeBet('HOME')}
                            disabled={isPlacingBet}
                            className="bet-btn home-btn"
                        >
                            {isPlacingBet ? '...' : `Bet Home (${selectedMatch.home_odds?.toFixed(2)})`}
                        </button>
                        <button
                            onClick={() => placeBet('DRAW')}
                            disabled={isPlacingBet}
                            className="bet-btn draw-btn"
                        >
                            {isPlacingBet ? '...' : `Bet Draw (${selectedMatch.draw_odds?.toFixed(2)})`}
                        </button>
                        <button
                            onClick={() => placeBet('AWAY')}
                            disabled={isPlacingBet}
                            className="bet-btn away-btn"
                        >
                            {isPlacingBet ? '...' : `Bet Away (${selectedMatch.away_odds?.toFixed(2)})`}
                        </button>
                    </div>
                </div>
            ) : (
                <div className="no-selection">
                    <p>Click a match to place a bet</p>
                </div>
            )}

            {oneClickMode && (
                <div className="one-click-notice">
                    ⚡ One-Click Mode Active - Bets execute immediately
                </div>
            )}
        </div>
    );
};

export default BetSlip;
