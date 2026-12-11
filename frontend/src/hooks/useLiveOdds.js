import { useCallback, useEffect, useState, useRef } from 'react';
import { useWebSocket } from './useWebSocket';

/**
 * Hook for managing live odds data with flash animation triggers
 * Detects odds changes and triggers visual feedback (green for increase, red for decrease)
 * @returns {object} - Live odds data and flash states
 */
export const useLiveOdds = () => {
    const { subscribe, isConnected } = useWebSocket();
    const [oddsData, setOddsData] = useState([]);
    const [flashStates, setFlashStates] = useState({});
    const previousOddsRef = useRef({});
    const throttleTimerRef = useRef(null);
    const pendingUpdateRef = useRef(null);

    const processOddsUpdate = useCallback((newData) => {
        const newFlashStates = {};

        // Compare with previous odds to detect changes
        newData.forEach((match) => {
            const matchKey = match.match_id || match.match;
            const prevOdds = previousOddsRef.current[matchKey];

            if (prevOdds) {
                // Check home odds change
                if (match.home_odds > prevOdds.home_odds) {
                    newFlashStates[`${matchKey}_home`] = 'increase'; // Green flash
                } else if (match.home_odds < prevOdds.home_odds) {
                    newFlashStates[`${matchKey}_home`] = 'decrease'; // Red flash
                }

                // Check away odds change
                if (match.away_odds > prevOdds.away_odds) {
                    newFlashStates[`${matchKey}_away`] = 'increase';
                } else if (match.away_odds < prevOdds.away_odds) {
                    newFlashStates[`${matchKey}_away`] = 'decrease';
                }

                // Check draw odds change (if exists)
                if (match.draw_odds !== undefined && prevOdds.draw_odds !== undefined) {
                    if (match.draw_odds > prevOdds.draw_odds) {
                        newFlashStates[`${matchKey}_draw`] = 'increase';
                    } else if (match.draw_odds < prevOdds.draw_odds) {
                        newFlashStates[`${matchKey}_draw`] = 'decrease';
                    }
                }
            }

            // Update previous odds reference
            previousOddsRef.current[matchKey] = {
                home_odds: match.home_odds,
                away_odds: match.away_odds,
                draw_odds: match.draw_odds,
            };
        });

        // Update state
        setOddsData(newData);
        setFlashStates(newFlashStates);

        // Clear flash states after 500ms (animation duration)
        setTimeout(() => {
            setFlashStates({});
        }, 500);
    }, []);

    useEffect(() => {
        if (!isConnected) return;

        // Subscribe to odds updates
        const unsubscribe = subscribe('odds_update', (newData) => {
            // Throttle updates to max 5 per second (200ms interval)
            if (throttleTimerRef.current) {
                pendingUpdateRef.current = newData;
                return;
            }

            processOddsUpdate(newData);

            throttleTimerRef.current = setTimeout(() => {
                throttleTimerRef.current = null;

                // Process pending update if exists
                if (pendingUpdateRef.current) {
                    processOddsUpdate(pendingUpdateRef.current);
                    pendingUpdateRef.current = null;
                }
            }, 200); // 200ms = 5 updates per second max
        });

        return () => {
            unsubscribe?.();
            if (throttleTimerRef.current) {
                clearTimeout(throttleTimerRef.current);
            }
        };
    }, [isConnected, subscribe, processOddsUpdate]);

    return {
        oddsData,
        flashStates,
        isConnected,
    };
};
