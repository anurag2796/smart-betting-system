import { useState, useEffect } from 'react';
import './BacktestPage.css';

export default function BacktestPage() {
    const [results, setResults] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);

    useEffect(() => {
        fetch('http://localhost:8000/api/backtest-results')
            .then(res => {
                if (!res.ok) throw new Error('Results not found');
                return res.json();
            })
            .then(data => {
                setResults(data);
                setLoading(false);
            })
            .catch(err => {
                setError(err.message);
                setLoading(false);
            });
    }, []);

    if (loading) return <div className="backtest-page"><div className="loading">Loading backtest results...</div></div>;
    if (error) return <div className="backtest-page"><div className="error">Error: {error}. Run the backtest script first.</div></div>;
    if (!results) return <div className="backtest-page"><div className="error">No results available</div></div>;

    const improvement = {
        roi: results.enhanced.roi - results.baseline.roi,
        winRate: results.enhanced.win_rate - results.baseline.win_rate,
        profit: results.enhanced.profit - results.baseline.profit
    };

    const winner = improvement.roi > 0 ? 'enhanced' : 'baseline';

    return (
        <div className="backtest-page">
            <header className="page-header">
                <h1>🔬 Backtest Lab</h1>
                <p className="subtitle">Model Comparison: Baseline vs Cluster-Enhanced</p>
            </header>

            <div className="info-badge">
                <span>Test Period: <strong>{results.split_name}</strong></span>
                <span>Dataset Size: <strong>{results.dataset_size} matches</strong></span>
                <span>Generated: <strong>{new Date(results.generated_at).toLocaleString()}</strong></span>
            </div>

            <div className="comparison-grid">
                {/* Baseline Model Card */}
                <div className={`model-card ${winner === 'baseline' ? 'winner' : ''}`}>
                    <div className="card-header">
                        <h2>📊 Baseline Model</h2>
                        <p>Standard XGBoost (No Clustering)</p>
                    </div>
                    <div className="metrics">
                        <div className="metric">
                            <span className="label">ROI</span>
                            <span className={`value ${results.baseline.roi >= 0 ? 'positive' : 'negative'}`}>
                                {results.baseline.roi.toFixed(2)}%
                            </span>
                        </div>
                        <div className="metric">
                            <span className="label">Win Rate</span>
                            <span className="value">{results.baseline.win_rate.toFixed(2)}%</span>
                        </div>
                        <div className="metric">
                            <span className="label">Profit</span>
                            <span className={`value ${results.baseline.profit >= 0 ? 'positive' : 'negative'}`}>
                                ${results.baseline.profit.toFixed(2)}
                            </span>
                        </div>
                        <div className="metric">
                            <span className="label">Total Bets</span>
                            <span className="value">{results.baseline.bets}</span>
                        </div>
                    </div>
                </div>

                {/* Enhanced Model Card */}
                <div className={`model-card enhanced ${winner === 'enhanced' ? 'winner' : ''}`}>
                    <div className="card-header">
                        <h2>🔮 Cluster-Enhanced</h2>
                        <p>XGBoost + Match Style Features</p>
                    </div>
                    <div className="metrics">
                        <div className="metric">
                            <span className="label">ROI</span>
                            <span className={`value ${results.enhanced.roi >= 0 ? 'positive' : 'negative'}`}>
                                {results.enhanced.roi.toFixed(2)}%
                            </span>
                        </div>
                        <div className="metric">
                            <span className="label">Win Rate</span>
                            <span className="value">{results.enhanced.win_rate.toFixed(2)}%</span>
                        </div>
                        <div className="metric">
                            <span className="label">Profit</span>
                            <span className={`value ${results.enhanced.profit >= 0 ? 'positive' : 'negative'}`}>
                                ${results.enhanced.profit.toFixed(2)}
                            </span>
                        </div>
                        <div className="metric">
                            <span className="label">Total Bets</span>
                            <span className="value">{results.enhanced.bets}</span>
                        </div>
                    </div>
                </div>
            </div>

            {/* Improvement Summary */}
            <div className="improvement-summary">
                <h3>💡 Improvement Analysis</h3>
                <div className="improvement-grid">
                    <div className="improvement-metric">
                        <span className="label">ROI Improvement</span>
                        <span className={`value ${improvement.roi >= 0 ? 'positive' : 'negative'}`}>
                            {improvement.roi >= 0 ? '+' : ''}{improvement.roi.toFixed(2)}%
                        </span>
                    </div>
                    <div className="improvement-metric">
                        <span className="label">Win Rate Change</span>
                        <span className={`value ${improvement.winRate >= 0 ? 'positive' : 'negative'}`}>
                            {improvement.winRate >= 0 ? '+' : ''}{improvement.winRate.toFixed(2)}%
                        </span>
                    </div>
                    <div className="improvement-metric">
                        <span className="label">Profit Difference</span>
                        <span className={`value ${improvement.profit >= 0 ? 'positive' : 'negative'}`}>
                            {improvement.profit >= 0 ? '+' : ''}${improvement.profit.toFixed(2)}
                        </span>
                    </div>
                </div>
                <div className="conclusion">
                    {winner === 'enhanced' ? (
                        <p className="positive">✅ Cluster-Enhanced model shows measurable improvement!</p>
                    ) : (
                        <p className="negative">⚠️ Baseline model performed better on this test set.</p>
                    )}
                </div>
            </div>
        </div>
    );
}
