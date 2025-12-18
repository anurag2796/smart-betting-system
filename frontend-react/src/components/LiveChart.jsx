import { useEffect, useRef, useState } from 'react';
import './LiveChart.css';

/**
 * Simplified bankroll chart - temporarily disabled charting library
 * Shows placeholder until data is available
 */
const LiveChart = ({ data, title = 'Bankroll Over Time' }) => {
    return (
        <div className="live-chart">
            <h3 className="chart-title">{title}</h3>
            <div className="chart-placeholder">
                <div className="placeholder-content">
                    <svg className="chart-icon" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                        <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline>
                    </svg>
                    <p>Bankroll Chart</p>
                    <span className="placeholder-note">
                        {data && data.length > 0
                            ? `${data.length} data points available`
                            : 'No historical data yet'}
                    </span>
                </div>
            </div>
        </div>
    );
};

export default LiveChart;
