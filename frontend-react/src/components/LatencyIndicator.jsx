import './LatencyIndicator.css';

/**
 * Real-time latency monitor showing WebSocket ping
 * Color-coded: Green (<100ms), Yellow (100-200ms), Red (>200ms)
 */
const LatencyIndicator = ({ latency, isConnected }) => {
    const getStatus = () => {
        if (!isConnected) return { color: 'gray', label: 'Disconnected', level: 'offline' };
        if (latency < 100) return { color: '#10b981', label: 'Excellent', level: 'excellent' };
        if (latency < 200) return { color: '#f59e0b', label: 'Good', level: 'good' };
        return { color: '#ef4444', label: 'Poor', level: 'poor' };
    };

    const status = getStatus();
    const isStale = latency > 500;

    return (
        <div className="latency-indicator">
            <div className="latency-dot" style={{ backgroundColor: status.color }}>
                {!isConnected && <div className="pulse-ring" />}
            </div>
            <div className="latency-info">
                <div className="latency-value" style={{ color: status.color }}>
                    {isConnected ? `${latency}ms` : '—'}
                </div>
                <div className="latency-label">{status.label}</div>
            </div>
            {isStale && isConnected && (
                <div className="stale-warning" title="Data may be stale">
                    ⚠️
                </div>
            )}
        </div>
    );
};

export default LatencyIndicator;
