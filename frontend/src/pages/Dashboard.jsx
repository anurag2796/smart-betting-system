import { useState, useEffect } from 'react';
import { useWallet } from '../context/useWallet';
import { useLiveOdds } from '../hooks/useLiveOdds';
import { useWebSocket } from '../hooks/useWebSocket';
import OddsCell from '../components/OddsCell';
import LiveChart from '../components/LiveChart';
import LatencyIndicator from '../components/LatencyIndicator';
import BetSlip from '../components/BetSlip';
import KillSwitch from '../components/KillSwitch';
import api from '../services/api';
import './Dashboard.css';

// Mock data for demonstration
const MOCK_MATCHES = [
    { match_id: 1, match: 'Arsenal vs Chelsea', home_odds: 2.05, draw_odds: 3.40, away_odds: 3.75, edge: 0.08, recommendation: 'BET HOME' },
    { match_id: 2, match: 'Man City vs Liverpool', home_odds: 1.85, draw_odds: 3.60, away_odds: 4.20, edge: 0.12, recommendation: 'BET HOME' },
    { match_id: 3, match: 'Barcelona vs Real Madrid', home_odds: 2.30, draw_odds: 3.20, away_odds: 3.10, edge: -0.02, recommendation: 'NO BET' },
    { match_id: 4, match: 'Bayern vs Dortmund', home_odds: 1.95, draw_odds: 3.50, away_odds: 3.90, edge: 0.05, recommendation: 'NO BET' },
    { match_id: 5, match: 'PSG vs Marseille', home_odds: 1.65, draw_odds: 4.00, away_odds: 5.50, edge: 0.15, recommendation: 'BET HOME' },
];

// Placeholder bankroll curve until the backend serves one
const makeMockBankrollHistory = () => Array.from({ length: 24 }, (_, i) => ({
    time: Math.floor(Date.now() / 1000) - (24 - i) * 3600,
    balance: 1000 + Math.random() * 200 - 100,
}));

/**
 * Main Trading Terminal Dashboard
 * Bloomberg Terminal-style interface with real-time data streaming
 */
const Dashboard = () => {
    const { balance } = useWallet();
    const { isConnected, latency } = useWebSocket();
    const { oddsData, flashStates } = useLiveOdds();

    const [selectedMatch, setSelectedMatch] = useState(null);
    const [stats, setStats] = useState({ total_bets: 0, win_rate: 0 });
    const [recentBets, setRecentBets] = useState([]);
    const [bankrollHistory, setBankrollHistory] = useState(makeMockBankrollHistory);
    const [botPaused, setBotPaused] = useState(false);

    // Use mock data if WebSocket isn't providing live data
    const displayData = oddsData.length > 0 ? oddsData : MOCK_MATCHES;

    const fetchStats = async () => {
        try {
            const data = await api.getStats();
            setStats(data);
        } catch (error) {
            console.error('Failed to fetch stats:', error);
        }
    };

    const fetchRecentBets = async () => {
        try {
            const data = await api.getBets(15);
            setRecentBets(data);
        } catch (error) {
            console.error('Failed to fetch bets:', error);
        }
    };

    const fetchBankrollHistory = async () => {
        // Mock data for now - in production, fetch from backend
        setBankrollHistory(makeMockBankrollHistory());
    };

    // Fetch initial data
    useEffect(() => {
        api.getStats().then(setStats).catch((error) => console.error('Failed to fetch stats:', error));
        api.getBets(15).then(setRecentBets).catch((error) => console.error('Failed to fetch bets:', error));
    }, []);

    const handleBetPlaced = () => {
        fetchStats();
        fetchRecentBets();
        fetchBankrollHistory();
    };

    return (
        <div className="dashboard">
            {/* Top Navigation Bar */}
            <nav className="navbar">
                <div className="navbar-left">
                    <div className="logo">
                        <div className="logo-icon">📈</div>
                        <h1>Smart Bets AI</h1>
                    </div>
                </div>

                <div className="navbar-center">
                    <LatencyIndicator latency={latency} isConnected={isConnected} />
                </div>

                <div className="navbar-right">
                    <div className="wallet-display">
                        <span className="wallet-label">Balance</span>
                        <span className="wallet-amount">${balance.toFixed(2)}</span>
                    </div>
                    <KillSwitch isActive={botPaused} onToggle={setBotPaused} />
                </div>
            </nav>

            {/* Main Content Grid */}
            <main className="main-grid">
                {/* LEFT: Live Market Table */}
                <div className="market-panel">
                    <div className="panel-header">
                        <h2>
                            <span className="live-indicator" />
                            Live Market Stream
                        </h2>
                        <span className="update-badge">Real-time</span>
                    </div>

                    <div className="market-table-container">
                        <table className="market-table">
                            <thead>
                                <tr>
                                    <th>Match</th>
                                    <th>Home</th>
                                    <th>Draw</th>
                                    <th>Away</th>
                                    <th>AI Edge</th>
                                    <th>Action</th>
                                </tr>
                            </thead>
                            <tbody>
                                {displayData.map((match, idx) => (
                                    <tr
                                        key={match.match_id || idx}
                                        onClick={() => setSelectedMatch(match)}
                                        className={selectedMatch?.match_id === match.match_id ? 'selected' : ''}
                                    >
                                        <td className="match-name">{match.match}</td>
                                        <td>
                                            <OddsCell
                                                value={match.home_odds}
                                                flashState={flashStates[`${match.match_id}_home`]}
                                            />
                                        </td>
                                        <td>
                                            <OddsCell
                                                value={match.draw_odds}
                                                flashState={flashStates[`${match.match_id}_draw`]}
                                            />
                                        </td>
                                        <td>
                                            <OddsCell
                                                value={match.away_odds}
                                                flashState={flashStates[`${match.match_id}_away`]}
                                            />
                                        </td>
                                        <td className="edge-cell">
                                            {match.edge ? (
                                                <span className={match.edge > 0 ? 'positive-edge' : 'negative-edge'}>
                                                    {match.edge > 0 ? '+' : ''}{(match.edge * 100).toFixed(1)}%
                                                </span>
                                            ) : '—'}
                                        </td>
                                        <td>
                                            <span className={`recommendation ${match.recommendation?.includes('BET') ? 'bet-rec' : ''}`}>
                                                {match.recommendation || 'NO BET'}
                                            </span>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                        {oddsData.length === 0 && (
                            <div className="mock-data-indicator">
                                📊 Displaying demo data - Connect to live stream for real odds
                            </div>
                        )}
                    </div>

                    {/* Bankroll Chart */}
                    <div className="chart-section">
                        <LiveChart data={bankrollHistory} title="Bankroll Over Time" />
                    </div>
                </div>

                {/* RIGHT: Sidebar with Stats & Bet Slip */}
                <div className="sidebar">
                    {/* KPI Cards */}
                    <div className="kpi-grid">
                        <div className="kpi-card">
                            <div className="kpi-label">Total Bets</div>
                            <div className="kpi-value">{stats.total_bets}</div>
                        </div>
                        <div className="kpi-card">
                            <div className="kpi-label">Win Rate</div>
                            <div className="kpi-value win-rate">
                                {(stats.win_rate * 100).toFixed(1)}%
                            </div>
                        </div>
                    </div>

                    {/* Bet Slip */}
                    <BetSlip selectedMatch={selectedMatch} onBetPlaced={handleBetPlaced} />

                    {/* Recent Activity */}
                    <div className="recent-activity">
                        <h3>Recent Activity</h3>
                        <div className="activity-list">
                            {recentBets.length === 0 ? (
                                <p className="no-activity">No recent bets</p>
                            ) : (
                                recentBets.map((bet) => (
                                    <div key={bet.id} className="activity-item">
                                        <div className="activity-match">{bet.match}</div>
                                        <div className="activity-details">
                                            <span className="activity-type">{bet.type}</span>
                                            <span className={`activity-profit ${bet.profit >= 0 ? 'positive' : 'negative'}`}>
                                                {bet.profit >= 0 ? '+' : ''}${bet.profit.toFixed(2)}
                                            </span>
                                        </div>
                                    </div>
                                ))
                            )}
                        </div>
                    </div>
                </div>
            </main>
        </div>
    );
};

export default Dashboard;
