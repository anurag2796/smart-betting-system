import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import './PerformanceAnalytics.css';

// Local calendar date as YYYY-MM-DD. toISOString() is UTC and gives tomorrow's date in the evening west of Greenwich.
const localToday = () => new Date().toLocaleDateString('en-CA');

function PerformanceAnalytics() {
    const [period] = useState('day'); // 'day', 'week', 'month'
    const [selectedDate, setSelectedDate] = useState(localToday());
    const [report, setReport] = useState(null);
    const [autoBets, setAutoBets] = useState([]);
    const [loading, setLoading] = useState(false);

    const fetchReport = useCallback(async () => {
        setLoading(true);
        try {
            const res = await axios.get(`/betting/daily-report${selectedDate ? `?date=${selectedDate}` : ''}`);
            setReport(res.data);
        } catch (error) {
            console.error('Failed to fetch report:', error);
        } finally {
            setLoading(false);
        }
    }, [selectedDate]);

    const fetchAutoBets = useCallback(async () => {
        // Fetch recent auto-placed bets  
        try {
            const res = await axios.get('/betting/recent-bets?limit=20');
            setAutoBets(res.data || []);
        } catch (error) {
            console.error('Failed to fetch auto bets:', error);
        }
    }, []);

    useEffect(() => {
        fetchReport();
        fetchAutoBets();
    }, [fetchReport, fetchAutoBets, period]);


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

    // /betting/daily-report returns only total_bets, bets_won, total_staked and total_profit,
    // so the rates are derived here instead of read from fields that are never sent.
    const totalBets = report?.total_bets || 0;
    const totalStaked = report?.total_staked || 0;
    const totalProfit = report?.total_profit || 0;
    const winRate = totalBets > 0 ? `${(100 * (report.bets_won || 0) / totalBets).toFixed(1)}%` : '0%';
    const roi = totalStaked > 0 ? (100 * totalProfit / totalStaked) : 0;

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
                    max={localToday()}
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
                    <div className="metric-value">{winRate}</div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">ROI</div>
                    <div className="metric-value" style={{ color: roi > 0 ? '#22c55e' : '#ef4444' }}>
                        {roi.toFixed(1)}%
                    </div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">Total Staked</div>
                    <div className="metric-value">${totalStaked.toFixed(2)}</div>
                </div>

                <div className="metric-card">
                    <div className="metric-label">Total Profit</div>
                    <div className="metric-value" style={{ color: totalProfit > 0 ? '#22c55e' : '#ef4444' }}>
                        {totalProfit < 0 ? '-' : ''}${Math.abs(totalProfit).toFixed(2)}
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
                            <span>Win Rate:</span>
                            <strong>{winRate}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Total Staked:</span>
                            <strong>${totalStaked.toFixed(2)}</strong>
                        </div>
                        <div className="stat-row">
                            <span>Total Profit:</span>
                            <strong>{totalProfit < 0 ? '-' : ''}${Math.abs(totalProfit).toFixed(2)}</strong>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

export default PerformanceAnalytics;
