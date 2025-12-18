import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Create axios instance with default config
const apiClient = axios.create({
    baseURL: API_BASE_URL,
    timeout: 10000,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Request interceptor (for future auth tokens)
apiClient.interceptors.request.use(
    (config) => {
        // Add auth token if available
        const token = localStorage.getItem('auth_token');
        if (token) {
            config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
    },
    (error) => Promise.reject(error)
);

// Response interceptor for error handling
apiClient.interceptors.response.use(
    (response) => response.data,
    (error) => {
        console.error('API Error:', error.response?.data || error.message);
        return Promise.reject(error);
    }
);

// API methods
const api = {
    // Wallet endpoints
    getWallet: () => apiClient.get('/wallet'),

    // Stats endpoints
    getStats: () => apiClient.get('/stats'),

    // Bets endpoints
    getBets: (limit = 50) => apiClient.get(`/bets?limit=${limit}`),

    // Matches endpoints
    getMatches: () => apiClient.get('/matches'),
    getLiveOdds: () => apiClient.get('/live-odds'),

    // Odds history
    getOddsHistory: (matchId) => apiClient.get(`/odds-history/${matchId}`),

    // Actions
    runSimulation: () => apiClient.post('/simulate'),
    trainModel: () => apiClient.post('/train'),
    resetDatabase: () => apiClient.post('/reset'),

    // Bot control
    pauseBot: () => apiClient.post('/bot/pause'),
    resumeBot: () => apiClient.post('/bot/resume'),
    stopBot: () => apiClient.post('/bot/stop'),
};

export default api;
