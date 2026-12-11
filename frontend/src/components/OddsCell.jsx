import { useEffect, useState } from 'react';
import './OddsCell.css';

/**
 * Professional odds cell with red/green flash animations
 * Green flash = odds increased (drift), Red flash = odds decreased (shorten)
 */
const OddsCell = ({ value, flashState, showArrow = true }) => {
    // A new flashState restarts the flash; it switches itself off 500ms later.
    const [seenFlash, setSeenFlash] = useState(flashState);
    const [flashing, setFlashing] = useState(Boolean(flashState));
    if (flashState !== seenFlash) {
        setSeenFlash(flashState);
        setFlashing(Boolean(flashState));
    }

    useEffect(() => {
        if (!flashing) return;
        const timer = setTimeout(() => setFlashing(false), 500);
        return () => clearTimeout(timer);
    }, [flashing, flashState]);

    const animationClass = !flashing ? '' : flashState === 'increase' ? 'flash-green' : flashState === 'decrease' ? 'flash-red' : '';

    const getArrowIcon = () => {
        if (!showArrow || !flashState) return null;
        return flashState === 'increase' ? '↑' : '↓';
    };

    const getValueColor = () => {
        if (flashState === 'increase') return '#10b981'; // green-500
        if (flashState === 'decrease') return '#ef4444'; // red-500
        return '#e2e8f0'; // slate-200
    };

    return (
        <div className={`odds-cell ${animationClass}`}>
            <span className="odds-value" style={{ color: getValueColor() }}>
                {typeof value === 'number' ? value.toFixed(2) : value}
            </span>
            {showArrow && (
                <span className="odds-arrow">{getArrowIcon()}</span>
            )}
        </div>
    );
};

export default OddsCell;
