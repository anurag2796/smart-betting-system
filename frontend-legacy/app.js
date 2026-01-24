const API_URL = 'http://localhost:8000';

// DOM Elements
const elWalletBalance = document.getElementById('wallet-balance');
const elStatTotalBets = document.getElementById('stat-total-bets');
const elStatWinRate = document.getElementById('stat-win-rate');
const elBetsBody = document.getElementById('bets-body');
const elLiveMarketBody = document.getElementById('live-market-body');
const elChartTitle = document.getElementById('chart-match-title');

// Buttons
const btnSimulate = document.getElementById('btn-simulate');
const btnTrain = document.getElementById('btn-train');
const btnReset = document.getElementById('btn-reset');

// Chart Instance
let oddsChart = null;

// Init
document.addEventListener('DOMContentLoaded', () => {
    fetchData();
    fetchLiveMarket(); // Initial load
    setInterval(fetchLiveMarket, 60000); // Poll every 60s
});

// Event Listeners
btnSimulate.addEventListener('click', async () => {
    setLoading(btnSimulate, true);
    await apiCall('/simulate', 'POST', 'Simulation Complete');
    await fetchData();
    setLoading(btnSimulate, false);
});

btnTrain.addEventListener('click', async () => {
    setLoading(btnTrain, true);
    await apiCall('/train', 'POST', 'Training Complete');
    setLoading(btnTrain, false);
});

async function apiCall(endpoint, method = 'GET', successMsg) {
    try {
        const res = await fetch(`${API_URL}${endpoint}`, { method });
        const data = await res.json();
        // Simple toast or log
        console.log(successMsg, data);
        if (successMsg) alert(successMsg); // Temp alert for simplicity in Phase 4
    } catch (e) {
        console.error(e);
        alert('Action Failed');
    }
}

// Data Fetching
async function fetchData() {
    await Promise.all([fetchWallet(), fetchStats(), fetchBets()]);
}

async function fetchWallet() {
    try {
        const res = await fetch(`${API_URL}/wallet`);
        const data = await res.json();
        elWalletBalance.textContent = `$${data.balance.toFixed(2)}`;
    } catch (e) { console.error(e); }
}

async function fetchStats() {
    try {
        const res = await fetch(`${API_URL}/stats`);
        const data = await res.json();
        elStatTotalBets.textContent = data.total_bets;
        elStatWinRate.textContent = `${(data.win_rate * 100).toFixed(1)}%`;
    } catch (e) { console.error(e); }
}

async function fetchBets() {
    try {
        const res = await fetch(`${API_URL}/bets?limit=15`);
        const data = await res.json();
        renderBets(data);
    } catch (e) { console.error(e); }
}

async function fetchLiveMarket() {
    try {
        const res = await fetch(`${API_URL}/live-odds`);
        const data = await res.json();
        renderLiveMarket(data);
    } catch (e) {
        console.error(e);
        elLiveMarketBody.innerHTML = '<tr><td colspan="5" class="p-4 text-center text-red-400">Error loading stream</td></tr>';
    }
}

// Renderers
function renderBets(bets) {
    elBetsBody.innerHTML = bets.map(bet => {
        const isWin = bet.status === 'WON';
        const isLoss = bet.status === 'LOST';
        const profitColor = isWin ? 'text-green-400' : (isLoss ? 'text-red-400' : 'text-slate-400');
        const profitSign = bet.profit > 0 ? '+' : '';

        return `
            <tr class="hover:bg-slate-700/30 transition">
                <td class="px-4 py-2 border-b border-slate-700/50">${bet.match}</td>
                <td class="px-4 py-2 border-b border-slate-700/50 font-mono text-blue-300">${bet.type}</td>
                <td class="px-4 py-2 border-b border-slate-700/50 text-right ${profitColor} font-bold">
                    ${profitSign}$${bet.profit.toFixed(2)}
                </td>
            </tr>
        `;
    }).join('');
}

function renderLiveMarket(matches) {
    if (matches.length === 0) {
        elLiveMarketBody.innerHTML = '<tr><td colspan="5" class="p-8 text-center text-slate-500">No live matches found.</td></tr>';
        return;
    }

    elLiveMarketBody.innerHTML = matches.map((m, index) => {
        const recClass = m.recommendation.includes('BET')
            ? 'bg-green-500/10 text-green-400 border border-green-500/20 px-2 py-1 rounded'
            : 'text-slate-500';

        // Assuming m.match contains "Home vs Away", we can assign an ID logic
        // For now, we pass the index to the click handler or we need to know the Match ID
        // The /live-odds endpoint returns 'match' string but not ID. 
        // We need Match ID to fetch history.
        // STOPGAP: Use a fake ID or update backend to return match_id.
        // Assuming we update backend later. For now let's just make the row clickable for demo comfort.

        return `
            <tr class="hover:bg-slate-700/50 transition cursor-pointer group" onclick="loadMatchChart('${m.match}', ${m.match_id})">
                <td class="px-5 py-3 border-b border-slate-700/50">
                    <div class="font-semibold text-white group-hover:text-blue-400 transition">${m.match}</div>
                </td>
                <td class="px-5 py-3 border-b border-slate-700/50 text-center font-mono text-slate-300">${m.odds}</td>
                <td class="px-5 py-3 border-b border-slate-700/50 text-center font-mono text-slate-400 text-xs">${m.ai_prob}</td>
                <td class="px-5 py-3 border-b border-slate-700/50 text-center font-mono text-slate-400 text-xs">${m.ev}</td>
                <td class="px-5 py-3 border-b border-slate-700/50 text-right font-bold text-xs">
                    <span class="${recClass}">${m.recommendation}</span>
                </td>
            </tr>
        `;
    }).join('');
}

// Charting Logic (Advanced)
async function loadMatchChart(matchName) {
    // We need match ID. Since /live-odds doesn't return ID yet, we might need to lookup or pass it.
    // For this Phase 4 demo, let's assuming we pass 1. 
    // REAL FIX: Update backend /live-odds to return match_id.
    // I will do that in next step.
    const match_id = 1; // Placeholder

    elChartTitle.textContent = matchName;

    try {
        const res = await fetch(`${API_URL}/odds-history/${match_id}`);
        const history = await res.json();

        // Render Chart
        renderChart(history);
    } catch (e) {
        console.error("Chart load failed", e);
    }
}

function renderChart(history) {
    const ctx = document.getElementById('oddsChart').getContext('2d');

    // Destroy previous
    if (oddsChart) oddsChart.destroy();

    const labels = history.map(h => new Date(h.timestamp).toLocaleTimeString());
    const dataHome = history.map(h => h.home_win);
    const dataAway = history.map(h => h.away_win);

    oddsChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Home Odds',
                    data: dataHome,
                    borderColor: '#3b82f6', // blue-500
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    tension: 0.4,
                    fill: true
                },
                {
                    label: 'Away Odds',
                    data: dataAway,
                    borderColor: '#ef4444', // red-500
                    borderDash: [5, 5],
                    tension: 0.4
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: 'index',
                intersect: false,
            },
            plugins: {
                legend: {
                    labels: { color: '#94a3b8' } // slate-400
                }
            },
            scales: {
                x: {
                    display: false, // Hide time labels for clean look
                    grid: { color: '#334155' }
                },
                y: {
                    grid: { color: '#334155' },
                    ticks: { color: '#94a3b8' }
                }
            }
        }
    });
}

function setLoading(btn, isLoading) {
    if (isLoading) {
        btn.dataset.text = btn.innerText;
        btn.innerText = '...';
        btn.disabled = true;
        btn.classList.add('opacity-50', 'cursor-not-allowed');
    } else {
        btn.innerText = btn.dataset.text;
        btn.disabled = false;
        btn.classList.remove('opacity-50', 'cursor-not-allowed');
    }
}
