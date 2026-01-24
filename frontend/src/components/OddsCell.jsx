import { useEffect, useState } from 'react';
import './OddsCell.css';

/**
 * Professional odds cell with red/green flash animations
 * Green flash = odds increased (drift), Red flash = odds decreased (shorten)
 */
const OddsCell = ({ value, flashState, showArrow = true }) => {
    const [animationClass, setAnimationClass] = useState('');

    useEffect(() => {
        if (flashState === 'increase') {
            setAnimationClass('flash-green');
            const timer = setTimeout(() => setAnimationClass(''), 500);
            return () => clearTimeout(timer);
        } else if (flashState === 'decrease') {
            setAnimationClass('flash-red');
            const timer = setTimeout(() => setAnimationClass(''), 500);
            return () => clearTimeout(timer);
        }
    }, [flashState]);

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
