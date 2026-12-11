import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './PerformanceAnalytics.css';

function PerformanceAnalytics() {
    const [period, setPeriod] = useState('day'); // 'day', 'week', 'month'
    const [selectedDate, setSelectedDate] = useState(new Date().toISOString().split('T')[0]);
    const [report, setReport] = useState(null);
    const [autoBets, setAutoBets] = useState([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        fetchReport();
        fetchAutoBets();
    }, [selectedDate, period]);

    const fetchReport = async () => {
        setLoading(true);
        try {
            const res = await axios.get(`/betting/daily-report${selectedDate ? `?date=${selectedDate}` : ''}`);
            setReport(res.data);
        } catch (error) {
            console.error('Failed to fetch report:', error);
        } finally {
            setLoading(false);
        }
    };

    const fetchAutoBets = async () => {
        // Fetch recent auto-placed bets  
        try {
            const res = await axios.get('/betting/recent-bets?limit=20');
            setAutoBets(res.data || []);
        } catch (error) {
            console.error('Failed to fetch auto bets:', error);
        }
    };

    const runAutoBetting = async () => {
        if (!window.confirm('Run auto-betting engine for today\'s matches?')) return;

        setLoading(true);
        try {
            const res = await axios.post('/betting/auto-run');
            alert(`✅ Auto-betting complete!\nBets placed: ${res.data.bets_placed}\nTotal staked: $${res.data.total_staked}\nBankroll: $${res.data.bankroll_remaining}`);
            fetchReport();
            fetchAutoBets();
        } catch (error) {
            alert(`❌ Auto-betting failed: ${error.response?.data?.detail || error.message}`);
        } finally {
            setLoading(false);
        }
    };

    if (loading) {
        return <div className="analytics-container"><div className="loading">Loading...</div></div>;
    }

    return (
        <div className="analytics-container">
            <div className="analytics-header">
                <h1>🤖 Automated Betting Performance</h1>
                <button className="btn-primary" onClick={runAutoBetting} disabled={loading}>
                    Run Auto-Betting
                </button>
            </div>

            {/* Date selector */}
            <div className="date-selector">
                <label>Report Date:</label>
                <input
                    type="date"
                    value={selectedDate}
                    onChange={(e) => setSelectedDate(e.target.value)}
                    max={new Date().toISOString().split('T')[0]}
                />
            </div>

            {/* Key Metrics Cards */}
            <div className="metrics-grid">
                <div className="metric-card">
                    <div className="metric-label">Total Bets</div>
                    <div className="metric-value">{report?.total_bets || 0}</div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">Win Rate</div>
                    <div className="metric-value">{report?.win_rate || '0%'}</div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">ROI</div>
                    <div className="metric-value" style={{ color: parseFloat(report?.roi) > 0 ? '#22c55e' : '#ef4444' }}>
                        {report?.roi || '0%'}
                    </div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">Total Staked</div>
                    <div className="metric-value">${report?.total_staked?.toFixed(2) || '0.00'}</div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">Total Profit</div>
                    <div className="metric-value" style={{ color: report?.total_profit > 0 ? '#22c55e' : '#ef4444' }}>
                        ${report?.total_profit?.toFixed(2) || '0.00'}
                    </div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">Bankroll Change</div>
                    <div className="metric-value">
                        {report && report.bankroll_end !== undefined && report.bankroll_start !== undefined
                            ? `$${(report.bankroll_end - report.bankroll_start).toFixed(2)}`
                            : '$0.00'}
                    </div>
                </div>
            </div>

            {/* Recent Auto Bets Table */}
            <div className="bets-section">
                <h2>Recent Automated Bets</h2>
                {autoBets.length === 0 ? (
                    <div className="no-data">No automated bets placed yet. Click "Run Auto-Betting" to start!</div>
                ) : (
                    <table className="bets-table">
                        <thead>
                            <tr>
                                <th>Date</th>
                                <th>Match</th>
                                <th>Selection</th>
                                <th>Odds</th>
                                <th>Stake</th>
                                <th>Confidence</th>
                                <th>Edge</th>
                                <th>EV</th>
                                <th>Result</th>
                                <th>Profit</th>
                            </tr>
                        </thead>
                        <tbody>
                            {autoBets.map((bet, i) => (
                                <tr key={i}>
                                    <td>{new Date(bet.placed_at).toLocaleString()}</td>
                                    <td>{bet.match}</td>
                                    <td><span className={`selection-badge ${bet.selected_outcome}`}>{bet.selected_outcome}</span></td>
                                    <td>{bet.odds?.toFixed(2)}</td>
                                    <td>${bet.stake?.toFixed(2)}</td>
                                    <td>{(bet.confidence * 100).toFixed(1)}%</td>
                                    <td>{(bet.edge * 100).toFixed(1)}%</td>
                                    <td>{(bet.expected_value * 100).toFixed(1)}%</td>
                                    <td>
                                        <span className={`result-badge ${bet.result || 'PENDING'}`}>
                                            {bet.result || 'PENDING'}
                                        </span>
                                    </td>
                                    <td className={bet.profit > 0 ? 'profit-positive' : 'profit-negative'}>
                                        {bet.profit ? `$${bet.profit.toFixed(2)}` : '-'}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </div>

            {/* Daily Summary */}
            <div className="daily-summary">
                <h2>Daily Summary - {selectedDate}</h2>
                {!report || report.total_bets === 0 ? (
                    <div className="no-data">No bets placed on this date</div>
                ) : (
                    <div className="summary-stats">
                        <div className="stat-row">
                            <span>Total Bets:</span>
                            <strong>{report.total_bets}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Bets Won:</span>
                            <strong>{report.bets_won}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Bets Lost:</span>
                            <strong>{report.bets_lost}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Win Rate:</span>
                            <strong>{report.win_rate}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Average Odds:</span>
                            <strong>{report.avg_odds?.toFixed(2)}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Average Edge:</span>
                            <strong>{report.avg_edge}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Bankroll Start:</span>
                            <strong>${report.bankroll_start?.toFixed(2)}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Bankroll End:</span>
                            <strong>${report.bankroll_end?.toFixed(2)}</strong>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

export default PerformanceAnalytics;
