import { createContext, useContext, useState, useEffect } from 'react';
import { useWebSocket } from '../hooks/useWebSocket';
import api from '../services/api';

const WalletContext = createContext();

export const useWallet = () => {
    const context = useContext(WalletContext);
    if (!context) {
        throw new Error('useWallet must be used within WalletProvider');
    }
    return context;
};

export const WalletProvider = ({ children }) => {
    const [balance, setBalance] = useState(0);
    const [exposure, setExposure] = useState(0);
    const [maxExposure, setMaxExposure] = useState(0);
    const { subscribe, isConnected } = useWebSocket();

    // Fetch initial wallet data
    useEffect(() => {
        fetchWalletData();
    }, []);

    // Subscribe to real-time wallet updates
    useEffect(() => {
        if (!isConnected) return;

        const unsubscribe = subscribe('wallet_update', (data) => {
            setBalance(data.balance);
            if (data.exposure !== undefined) {
                setExposure(data.exposure);
            }
        });

        return unsubscribe;
    }, [isConnected, subscribe]);

    const fetchWalletData = async () => {
        try {
            const data = await api.getWallet();
            setBalance(data.balance || 0);

            // Calculate max exposure based on Kelly Criterion (typically 25% of bankroll)
            setMaxExposure(data.balance * 0.25);
        } catch (error) {
            console.error('Failed to fetch wallet data:', error);
        }
    };

    // Calculate exposure percentage for UI gauge
    const exposurePercentage = maxExposure > 0 ? (exposure / maxExposure) * 100 : 0;

    // Determine risk level based on exposure
    const riskLevel = exposurePercentage > 80 ? 'high' : exposurePercentage > 50 ? 'medium' : 'low';

    const value = {
        balance,
        exposure,
        maxExposure,
        exposurePercentage,
        riskLevel,
        refreshWallet: fetchWalletData,
    };

    return (
        <WalletContext.Provider value={value}>
            {children}
        </WalletContext.Provider>
    );
};
