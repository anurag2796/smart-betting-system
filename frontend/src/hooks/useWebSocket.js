import { useEffect, useRef, useState, useCallback } from 'react';
import { io } from 'socket.io-client';

/**
 * Custom hook for managing WebSocket connections with auto-reconnect and latency monitoring
 * @param {string} url - WebSocket server URL
 * @param {object} options - Configuration options
 * @returns {object} - Socket instance, connection state, and latency
 */
export const useWebSocket = (url = 'http://localhost:8000', options = {}) => {
    const [isConnected, setIsConnected] = useState(false);
    const [latency, setLatency] = useState(0);
    const socketRef = useRef(null);
    const pingIntervalRef = useRef(null);
    const lastPingTimeRef = useRef(0);

    // Initialize WebSocket connection
    useEffect(() => {
        // Create socket instance
        socketRef.current = io(url, {
            transports: ['websocket', 'polling'],
            reconnection: true,
            reconnectionDelay: 1000,
            reconnectionAttempts: 10,
            ...options,
        });

        const socket = socketRef.current;

        // Latency monitoring via ping/pong
        const startLatencyMonitoring = () => {
            if (pingIntervalRef.current) return;

            pingIntervalRef.current = setInterval(() => {
                if (socketRef.current?.connected) {
                    lastPingTimeRef.current = Date.now();
                    socketRef.current.emit('ping');
                }
            }, 2000); // Ping every 2 seconds
        };

        const stopLatencyMonitoring = () => {
            if (pingIntervalRef.current) {
                clearInterval(pingIntervalRef.current);
                pingIntervalRef.current = null;
            }
        };

        // Connection event handlers
        socket.on('connect', () => {
            console.log('WebSocket connected');
            setIsConnected(true);
            startLatencyMonitoring();
        });

        socket.on('disconnect', () => {
            console.log('WebSocket disconnected');
            setIsConnected(false);
            stopLatencyMonitoring();
        });

        socket.on('connect_error', (error) => {
            console.error('WebSocket connection error:', error);
            setIsConnected(false);
        });

        // Pong response for latency calculation
        socket.on('pong', () => {
            const currentTime = Date.now();
            const roundTripTime = currentTime - lastPingTimeRef.current;
            setLatency(roundTripTime);
        });

        // Cleanup on unmount
        return () => {
            stopLatencyMonitoring();
            socket.disconnect();
        };
        // options is read once when the connection is made; a new object each render must not reconnect
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [url]);

    // Subscribe to a specific event
    const subscribe = useCallback((event, callback) => {
        if (socketRef.current) {
            socketRef.current.on(event, callback);

            // Return unsubscribe function
            return () => {
                socketRef.current?.off(event, callback);
            };
        }
    }, []);

    // Emit an event
    const emit = useCallback((event, data) => {
        if (socketRef.current?.connected) {
            socketRef.current.emit(event, data);
        } else {
            console.warn('Cannot emit: WebSocket not connected');
        }
    }, []);

    return {
        socket: socketRef.current,
        isConnected,
        latency,
        subscribe,
        emit,
    };
};
