import { useState } from 'react';
import api from '../services/api';
import './KillSwitch.css';

/**
 * Emergency stop button to halt all automated betting
 */
const KillSwitch = ({ isActive, onToggle }) => {
    const [isLoading, setIsLoading] = useState(false);

    const handleToggle = async () => {
        setIsLoading(true);
        try {
            if (isActive) {
                await api.resumeBot();
                onToggle(false);
            } else {
                await api.stopBot();
                onToggle(true);
            }
        } catch (error) {
            alert('Failed to toggle bot: ' + error.message);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="kill-switch-container">
            <button
                onClick={handleToggle}
                disabled={isLoading}
                className={`kill-switch ${isActive ? 'active' : ''}`}
                title={isActive ? 'Resume Trading' : 'Emergency Stop'}
            >
                <div className="kill-switch-icon">
                    {isActive ? '▶' : '■'}
                </div>
                <div className="kill-switch-label">
                    {isActive ? 'TRADING PAUSED' : 'KILL SWITCH'}
                </div>
            </button>

            {isActive && (
                <div className="emergency-overlay">
                    <div className="emergency-message">
                        <div className="emergency-icon">🚨</div>
                        <h2>TRADING HALTED</h2>
                        <p>All automated betting has been stopped</p>
                        <button onClick={handleToggle} className="resume-btn">
                            Resume Trading
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
};

export default KillSwitch;
