
import React, { useState, useEffect } from 'react';
import { MantineProvider, Container, Title, Tabs, Paper, Text, Grid, Card, Badge, Table, Button, ThemeIcon, Group, Modal, NumberInput, Radio, Stack, ActionIcon, Alert, Select } from '@mantine/core';
import { IconChartLine, IconHistory, IconBrain, IconRefresh, IconBallFootball, IconX, IconInfoCircle, IconFlask } from '@tabler/icons-react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, BarChart, Bar, Legend } from 'recharts';
import axios from 'axios';
import '@mantine/core/styles.css';
import BacktestPage from './pages/BacktestPage';
import PerformanceAnalytics from './pages/PerformanceAnalytics';
import ModelV2 from './pages/ModelV2';

// --- COMPONENTS ---

const DashboardHome = () => {
  const [stats, setStats] = useState(null);
  const [history, setHistory] = useState([]);
  const [wallet, setWallet] = useState({ balance: 0 });

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [statsRes, histRes, walletRes] = await Promise.all([
          axios.get('/stats'),
          axios.get('/stats/history?limit=3650'),
          axios.get('/wallet')
        ]);
        setStats(statsRes.data);
        setHistory(histRes.data);
        setWallet(walletRes.data);
      } catch (e) {
        console.error("Error fetching dashboard data", e);
      }
    };
    fetchData();
    const interval = setInterval(fetchData, 30000); // Poll every 30s
    return () => clearInterval(interval);
  }, []);

  if (!stats) return <Text>Loading stats...</Text>;

  // Each history row is one day: profit is that day's profit, roi and bankroll are running figures.
  const totalProfit = history.reduce((sum, d) => sum + (d.profit || 0), 0);

  return (
    <div style={{ paddingTop: 20 }}>
      {/* KPI CARDS */}
      <Grid gutter="md" mb={30}>
        <Grid.Col span={3}>
          <Paper p="md" shadow="sm" radius="md" withBorder>
            <Text size="xs" c="dimmed" tt="uppercase" fw={700}>Bankroll</Text>
            <Text fw={700} size="xl" c="blue">${wallet.balance.toFixed(2)}</Text>
          </Paper>
        </Grid.Col>
        <Grid.Col span={3}>
          <Paper p="md" shadow="sm" radius="md" withBorder>
            <Text size="xs" c="dimmed" tt="uppercase" fw={700}>Total Profit</Text>
            <Text fw={700} size="xl" c={totalProfit >= 0 ? "teal" : "red"}>
              {totalProfit < 0 ? '-' : ''}${Math.abs(totalProfit).toFixed(2)}
            </Text>
          </Paper>
        </Grid.Col>
        <Grid.Col span={3}>
          <Paper p="md" shadow="sm" radius="md" withBorder>
            <Text size="xs" c="dimmed" tt="uppercase" fw={700}>ROI</Text>
            <Text fw={700} size="xl" c={history.length > 0 && history[history.length - 1].roi >= 0 ? "teal" : "red"}>
              {history.length > 0 ? history[history.length - 1].roi.toFixed(1) : "0.0"}%
            </Text>
          </Paper>
        </Grid.Col>
        <Grid.Col span={3}>
          <Paper p="md" shadow="sm" radius="md" withBorder>
            <Text size="xs" c="dimmed" tt="uppercase" fw={700}>Active Bets</Text>
            <Text fw={700} size="xl">{stats.total_bets}</Text>
          </Paper>
        </Grid.Col>
      </Grid>

      {/* CHARTS */}
      <Grid gutter="md">
        <Grid.Col span={8}>
          <Paper p="md" shadow="sm" radius="md" withBorder>
            <Title order={4} mb="md">Daily Profit History</Title>
            <div style={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={history}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis dataKey="date" />
                  <YAxis />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#1A1B1E', borderColor: '#373A40', color: 'white' }}
                  />
                  <Area type="monotone" dataKey="bankroll" stroke="#228be6" fill="#228be6" fillOpacity={0.1} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Paper>
        </Grid.Col>
        <Grid.Col span={4}>
          <Paper p="md" shadow="sm" radius="md" withBorder>
            <Title order={4} mb="md">Performance Stats</Title>
            <Group justify="space-between" mb="xs">
              <Text>Win Rate</Text>
              <Badge color={stats.win_rate > 0.5 ? "teal" : "orange"}>{(stats.win_rate * 100).toFixed(1)}%</Badge>
            </Group>
            <Group justify="space-between" mb="xs">
              <Text>Avg CLV</Text>
              <Text fw={500}>{stats.avg_clv.toFixed(3)}</Text>
            </Group>
            <Group justify="space-between" mb="xs">
              <Text>Total Wins</Text>
              <Text fw={500}>{stats.wins}</Text>
            </Group>
            <Group justify="space-between" mb="xs">
              <Text>Total Losses</Text>
              <Text fw={500}>{stats.losses}</Text>
            </Group>
          </Paper>
        </Grid.Col>
      </Grid>
    </div>
  );
};

const BetHistory = ({ title, source }) => {
  const [bets, setBets] = useState([]);
  const [selectedBet, setSelectedBet] = useState(null);

  const fetchBets = () => {
    let url = '/bets?limit=50';
    if (source) url += `&source=${source}`;
    axios.get(url).then(res => setBets(res.data));
  };

  useEffect(() => {
    fetchBets();
  }, [source]);

  const handleAction = async (betId, action) => {
    try {
      await axios.post(`/bets/${betId}/${action}`);
      fetchBets(); // Refresh list
      // Also refresh wallet? Ideally lift state up or event bus.
    } catch (e) {
      console.error("Action failed", e);
      alert(`Failed to ${action} bet`);
    }
  };

  const rows = bets.map((bet) => (
    <Table.Tr
      key={bet.id}
      onClick={() => setSelectedBet(bet)}
      style={{ cursor: 'pointer', transition: 'background-color 0.2s' }}
    >
      <Table.Td>{new Date(bet.date).toLocaleDateString()}</Table.Td>
      <Table.Td>{bet.match}</Table.Td>
      <Table.Td><Badge variant="outline">{bet.type}</Badge></Table.Td>
      <Table.Td>{bet.odds.toFixed(2)}</Table.Td>
      <Table.Td>${bet.stake.toFixed(2)}</Table.Td>
      <Table.Td>
        <Badge color={bet.status === 'WON' ? 'teal' : bet.status === 'LOST' ? 'red' : 'gray'}>
          {bet.status}
        </Badge>
      </Table.Td>
      <Table.Td style={{ color: bet.profit > 0 ? 'var(--mantine-color-teal-6)' : bet.profit < 0 ? 'var(--mantine-color-red-6)' : 'inherit' }}>
        {bet.profit !== 0 ? `$${bet.profit.toFixed(2)}` : '-'}
      </Table.Td>
      {source === 'Manual' && bet.status === 'PENDING' && (
        <Table.Td>
          {new Date(bet.date) > new Date() ? (
            <Button size="xs" color="red" variant="subtle" onClick={() => handleAction(bet.id, 'cancel')}>
              Cancel
            </Button>
          ) : (
            <Button
              size="xs"
              color="orange"
              onClick={() => handleAction(bet.id, 'cashout')}
              disabled={!bet.cashout_value || bet.cashout_value <= 0}
            >
              Cashout ${bet.cashout_value ? bet.cashout_value.toFixed(2) : '0.00'}
            </Button>
          )}
        </Table.Td>
      )}
    </Table.Tr>
  ));

  return (
    <Paper p="md" shadow="sm" radius="md" mt={20} withBorder h="100%">
      <BetDetailModal bet={selectedBet} opened={!!selectedBet} onClose={() => setSelectedBet(null)} />
      <Group justify="space-between" mb="md">
        <Title order={3}>{title || "Recent Bets"}</Title>
        <Button variant="light" leftSection={<IconRefresh size={16} />} onClick={fetchBets}>Refresh</Button>
      </Group>
      <Table>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Date</Table.Th>
            <Table.Th>Match</Table.Th>
            <Table.Th>Selection</Table.Th>
            <Table.Th>Odds</Table.Th>
            <Table.Th>Stake</Table.Th>
            <Table.Th>Status</Table.Th>
            <Table.Th>Profit</Table.Th>
            {source === 'Manual' && <Table.Th>Action</Table.Th>}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>{rows}</Table.Tbody>
      </Table>
    </Paper>
  )
}

const Passbook = ({ source }) => {
  const [ledger, setLedger] = useState([]);

  useEffect(() => {
    // Determine owner from source
    const owner = source === "Manual" ? "User" : "System";
    axios.get(`/passbook?owner=${owner}`)
      .then(res => {
        if (Array.isArray(res.data)) {
          setLedger(res.data);
        } else {
          console.error("Passbook data is not an array:", res.data);
          setLedger([]);
        }
      })
      .catch(err => {
        console.error("Failed to load passbook:", err);
        setLedger([]);
      });
  }, [source]);

  return (
    <Paper p="md" shadow="sm" radius="md" withBorder mt={20}>
      <Title order={4} mb="md">{source === "Manual" ? "My Passbook" : "System Passbook"}</Title>
      <Table striped highlightOnHover>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Date</Table.Th>
            <Table.Th>Description</Table.Th>
            <Table.Th style={{ textAlign: 'right' }}>Debit</Table.Th>
            <Table.Th style={{ textAlign: 'right' }}>Credit</Table.Th>
            <Table.Th style={{ textAlign: 'right' }}>Balance</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {Array.isArray(ledger) && ledger.map((row, i) => (
            <Table.Tr key={i}>
              <Table.Td>{row.date ? new Date(row.date).toLocaleString() : '-'}</Table.Td>
              <Table.Td>{row.description || '-'}</Table.Td>
              <Table.Td style={{ textAlign: 'right', color: 'red' }}>
                {row.debit > 0 ? `-$${Number(row.debit).toFixed(2)}` : '-'}
              </Table.Td>
              <Table.Td style={{ textAlign: 'right', color: 'green' }}>
                {row.credit > 0 ? `+$${Number(row.credit).toFixed(2)}` : '-'}
              </Table.Td>
              <Table.Td style={{ textAlign: 'right', fontWeight: 700 }}>
                ${Number(row.balance).toFixed(2)}
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Paper>
  );
};

const BetDetailModal = ({ bet, opened, onClose }) => {
  if (!bet) return null;
  return (
    <Modal opened={opened} onClose={onClose} title="Bet Details" centered size="lg">
      <Stack gap="xs">
        <Group justify="space-between">
          <Text fw={500}>Match:</Text>
          <Text>{bet.match}</Text>
        </Group>
        <Group justify="space-between">
          <Text fw={500}>Selection:</Text>
          <Badge>{bet.type}</Badge>
        </Group>
        <Group justify="space-between">
          <Text fw={500}>Odds Taken:</Text>
          <Text>{bet.odds.toFixed(2)}</Text>
        </Group>
        <Group justify="space-between">
          <Text fw={500}>Stake:</Text>
          <Text>${bet.stake.toFixed(2)}</Text>
        </Group>
        <Group justify="space-between">
          <Text fw={500}>Status:</Text>
          <Badge color={bet.status === 'WON' ? 'teal' : bet.status === 'LOST' ? 'red' : 'gray'}>{bet.status}</Badge>
        </Group>
        <Group justify="space-between">
          <Text fw={500}>Profit/Loss:</Text>
          <Text c={bet.profit >= 0 ? 'teal' : 'red'}>${bet.profit.toFixed(2)}</Text>
        </Group>
        <Group justify="space-between">
          <Text fw={500}>Placed At:</Text>
          <Text size="sm">{new Date(bet.date).toLocaleString()}</Text>
        </Group>
        <Group justify="space-between">
          <Text fw={500}>CLV:</Text>
          <Text size="sm">{bet.clv ? bet.clv.toFixed(3) : 'N/A'}</Text>
        </Group>
        <Alert icon={<IconInfoCircle size={16} />} title="Transaction Info" color="blue" variant="light" mt="md">
          Reference ID: #{bet.id} <br />
          Source: {bet.source}
        </Alert>
      </Stack>
    </Modal>
  )
}

// --- MAIN APP ---

const Analytics = () => {
  const [features, setFeatures] = useState([]);
  const [model, setModel] = useState(null);
  const [roiData, setRoiData] = useState([]);
  const [oddsData, setOddsData] = useState([]);

  useEffect(() => {
    axios.get('/analytics/features').then(res => setFeatures(res.data));
    axios.get('/models/latest').then(res => setModel(res.data));
    axios.get('/analytics/roi-rolling?window=20').then(res => setRoiData(res.data));
    axios.get('/analytics/performance-by-odds').then(res => setOddsData(res.data));
  }, []);

  return (
    <div style={{ paddingTop: 20 }}>
      {model && model.type && (
        <Paper p="xl" radius="md" withBorder mb={30} bg="var(--mantine-color-dark-6)">
          <Group>
            <IconBrain size={32} color="var(--mantine-color-blue-4)" />
            <div>
              <Text size="xs" c="dimmed" tt="uppercase">Active Model</Text>
              <Title order={3} style={{ fontFamily: 'monospace' }}>{model.type.toUpperCase()}_V{model.id}</Title>
            </div>
          </Group>
          <Grid mt="md">
            <Grid.Col span={4}>
              <Text size="sm" c="dimmed">Log Loss</Text>
              <Text fw={700} siize="lg">{model.log_loss.toFixed(4)}</Text>
            </Grid.Col>
            <Grid.Col span={4}>
              <Text size="sm" c="dimmed">Training Size</Text>
              <Text fw={700} siize="lg">{model.training_size.toLocaleString()} Matches</Text>
            </Grid.Col>
            <Grid.Col span={4}>
              <Text size="sm" c="dimmed">Built At</Text>
              <Text fw={700} siize="lg">{new Date(model.created_at).toLocaleDateString()}</Text>
            </Grid.Col>
          </Grid>
        </Paper>
      )}

      <Grid gutter="md">
        <Grid.Col span={12}>
          <Paper p="md" shadow="sm" radius="md" withBorder>
            <Title order={4} mb="lg">Feature Importance</Title>
            <div style={{ height: 1200, overflowY: 'auto' }}>
              <ResponsiveContainer width="100%" height={1200}>
                <BarChart layout="vertical" data={features} margin={{ left: 20, right: 30 }}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis type="number" />
                  <YAxis dataKey="name" type="category" width={200} tick={{ fontSize: 11 }} interval={0} />
                  <Tooltip contentStyle={{ backgroundColor: '#1A1B1E', color: '#fff' }} cursor={{ fill: 'transparent' }} />
                  <Bar dataKey="score" fill="#228be6" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Paper>
        </Grid.Col>
        <Grid.Col span={12}>
          <Paper p="md" shadow="sm" radius="md" withBorder mb="md">
            <Title order={4} mb="lg">Rolling ROI (Last 20 Bets)</Title>
            <div style={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={roiData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis dataKey="date" hide />
                  <YAxis />
                  <Tooltip contentStyle={{ backgroundColor: '#1A1B1E', color: '#fff' }} />
                  <Area type="monotone" dataKey="roi" stroke="#40c057" fill="#40c057" fillOpacity={0.1} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Paper>
        </Grid.Col>
      </Grid>
    </div>
  )
}

const Matches = ({ title = "Upcoming Matches", dateRange = "upcoming" }) => {
  const [matches, setMatches] = useState([]);
  const [filteredMatches, setFilteredMatches] = useState([]);
  const [selectedLeague, setSelectedLeague] = useState('all');
  const [opened, setOpened] = useState(false);
  const [selectedMatch, setSelectedMatch] = useState(null);
  const [selectedOdds, setSelectedOdds] = useState(null);
  const [stake, setStake] = useState(10);
  const [wallet, setWallet] = useState(0);

  const LEAGUES = {
    39: { name: 'Premier League', flag: '🏴󠁧󠁢󠁥󠁮󠁧󠁿', color: 'violet' },
    140: { name: 'La Liga', flag: '🇪🇸', color: 'orange' },
    78: { name: 'Bundesliga', flag: '🇩🇪', color: 'red' },
    135: { name: 'Serie A', flag: '🇮🇹', color: 'blue' },
    61: { name: 'Ligue 1', flag: '🇫🇷', color: 'indigo' },
    2: { name: 'Champions League', flag: '🌍', color: 'cyan' },
  };

  const fetchMatches = () => {
    const endpoint = dateRange === 'today' ? '/matches/today' : '/matches/upcoming';
    axios.get(endpoint).then(res => {
      setMatches(res.data);
      setFilteredMatches(res.data);
    });
  };

  useEffect(() => {
    fetchMatches();
    axios.get('/wallet').then(res => setWallet(res.data.balance));
  }, [dateRange]);

  useEffect(() => {
    if (selectedLeague === 'all') {
      setFilteredMatches(matches);
    } else {
      setFilteredMatches(matches.filter(m => m.league_id === parseInt(selectedLeague)));
    }
  }, [selectedLeague, matches]);

  const openBetModal = (match, type, value) => {
    setSelectedMatch(match);
    setSelectedOdds({ type, value: value || 0 });
    setOpened(true);
  };

  const placeBet = async () => {
    // NumberInput reports '' when the field is cleared; the API would answer with a 422 whose detail is a list.
    if (typeof stake !== 'number' || !(stake > 0)) {
      alert("Enter a stake greater than 0");
      return;
    }
    try {
      await axios.post('/bets/manual', {
        match_id: selectedMatch.id,
        selection: selectedOdds.type,
        odds: selectedOdds.value,
        stake: stake
      });
      setOpened(false);
      alert("Bet Placed Successfully!");
      axios.get('/wallet').then(res => setWallet(res.data.balance));
    } catch (err) {
      const detail = err.response?.data?.detail;
      alert("Failed to place bet: " + (typeof detail === 'string' ? detail : err.message));
    }
  };

  function getSelectionName(type, match) {
    if (!match) return '';
    if (type === 'H') return match.home_team;
    if (type === 'A') return match.away_team;
    return 'Draw';
  }

  return (
    <div style={{ paddingTop: 20 }}>
      {opened && (
        <div style={{
          position: 'fixed',
          top: 0, left: 0, right: 0, bottom: 0,
          backgroundColor: 'rgba(0,0,0,0.85)',
          zIndex: 9999,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          backdropFilter: 'blur(4px)'
        }} onClick={() => setOpened(false)}>
          <div style={{
            width: '100%', maxWidth: 400,
            backgroundColor: '#1A1B1E',
            padding: 24, borderRadius: 12, border: '1px solid #373A40',
            boxShadow: '0 8px 32px rgba(0,0,0,0.4)'
          }} onClick={(e) => e.stopPropagation()}>
            <Group justify="space-between" mb="lg">
              <Text fw={700} size="lg">Place Manual Bet</Text>
              <ActionIcon onClick={() => setOpened(false)} variant="subtle" color="gray"><IconX size={20} /></ActionIcon>
            </Group>
            <Stack gap="md">
              <Alert variant="light" color="blue" title="Virtual Simulation" icon={<IconInfoCircle size={16} />}>This is a virtual bet using simulator funds.</Alert>
              <Paper p="md" withBorder bg="dark.6" radius="md">
                <Group justify="space-between" mb="xs">
                  <Text size="xs" c="dimmed" tt="uppercase" fw={700}>Match</Text>
                  <Text size="sm" fw={700}>{selectedMatch?.home_team || '-'} vs {selectedMatch?.away_team || '-'}</Text>
                </Group>
                <Group justify="space-between">
                  <Text size="xs" c="dimmed" tt="uppercase" fw={700}>Selection</Text>
                  <Text size="sm" fw={700} c="blue.4">{getSelectionName(selectedOdds?.type, selectedMatch)} @ {selectedOdds?.value?.toFixed(2) || '0.00'}</Text>
                </Group>
              </Paper>
              <NumberInput
                label="Stake Amount ($)"
                description={`Potential Profit: $${(stake * ((selectedOdds?.value || 1) - 1)).toFixed(2)}`}
                value={stake} min={1} max={wallet} onChange={(val) => setStake(val)}
                leftSection={<Text size="xs">$</Text>} size="md"
              />
              <Group justify="space-between"><Text size="xs" c="dimmed">Wallet Balance</Text><Text size="sm" fw={700}>${wallet?.toFixed(2) || '0.00'}</Text></Group>
              <Button onClick={placeBet} color="green" fullWidth mt="md" size="md">Confirm Bet</Button>
            </Stack>
          </div>
        </div>
      )}

      <Group justify="space-between" mb="xl">
        <Title order={3}>{title} <Text span size="sm" c="dimmed" fw={400}>({filteredMatches.length} matches)</Text></Title>
        <Group>
          <Select
            value={selectedLeague}
            onChange={(v) => setSelectedLeague(v || 'all')}
            data={[
              { value: 'all', label: '🌍 All Leagues' },
              { value: '39', label: '🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League' },
              { value: '140', label: '🇪🇸 La Liga' },
              { value: '78', label: '🇩🇪 Bundesliga' },
              { value: '135', label: '🇮🇹 Serie A' },
              { value: '61', label: '🇫🇷 Ligue 1' },
              { value: '2', label: '🌍 Champions League' },
            ]}
            placeholder="Filter by league"
            style={{ width: 200 }}
          />
          <Button variant="light" leftSection={<IconRefresh size={16} />} onClick={fetchMatches}>Refresh</Button>
        </Group>
      </Group>

      {filteredMatches.length === 0 && (
        <Paper p="xl" withBorder radius="md" style={{ textAlign: 'center' }}>
          <Text c="dimmed" size="lg">No matches available</Text>
          <Text c="dimmed" size="sm" mt="xs">Check back later for upcoming fixtures</Text>
        </Paper>
      )}

      <Grid gutter="lg">
        {filteredMatches.map(m => {
          const league = LEAGUES[m.league_id] || { name: 'Unknown', flag: '⚽', color: 'gray' };
          return (
            <Grid.Col span={{ base: 12, md: 6 }} key={m.id}>
              <Card shadow="sm" padding="lg" radius="md" withBorder>
                <Group justify="space-between" mb="xs">
                  <Badge color="gray" variant="light" size="xs">
                    {new Date(m.date).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })} • {new Date(m.date).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}
                  </Badge>
                  <Badge color={league.color} variant="filled" size="xs">
                    {league.flag} {league.name}
                  </Badge>
                </Group>
                <Group justify="space-between" align="center" mb="lg">
                  <Text fw={700} size="lg">{m.home_team}</Text>
                  <Text size="sm" c="dimmed">vs</Text>
                  <Text fw={700} size="lg">{m.away_team}</Text>
                </Group>
                <Grid gutter="xs">
                  {['H', 'D', 'A'].map(type => {
                    const oddsVal = type === 'H' ? m.odds.home : type === 'D' ? m.odds.draw : m.odds.away;
                    const label = type === 'H' ? 'HOME' : type === 'D' ? 'DRAW' : 'AWAY';
                    return (
                      <Grid.Col span={4} key={type}>
                        <Button fullWidth variant="light" color="gray" disabled={!oddsVal} onClick={() => openBetModal(m, type, oddsVal)} style={{ height: 50 }}>
                          <Stack gap={0} align="center"><Text size="xs" c="dimmed">{label}</Text><Text fw={700}>{oddsVal?.toFixed(2) || '-'}</Text></Stack>
                        </Button>
                      </Grid.Col>
                    );
                  })}
                </Grid>
              </Card>
            </Grid.Col>
          );
        })}
      </Grid>
    </div>
  );
};

function App() {
  const [activeTab, setActiveTab] = useState('model_v2');

  return (
    <MantineProvider defaultColorScheme="dark">
      <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh', background: 'var(--mantine-color-body)' }}>
        <Paper p="md" radius={0} style={{ borderBottom: '1px solid #373A40' }}>
          <Container size="xl">
            <Group justify="space-between">
              <Group>
                <ThemeIcon size="lg" variant="gradient" gradient={{ from: 'blue', to: 'cyan' }}>
                  <IconChartLine />
                </ThemeIcon>
                <Title order={3}>Smart Bets AI <Text span c="dimmed" size="sm" fw={400}>Terminal v2.0</Text></Title>
              </Group>
              <Badge variant="dot" color="green" size="lg">SYSTEM ONLINE</Badge>
            </Group>
          </Container>
        </Paper>

        <Container size="xl" style={{ flex: 1, paddingTop: 20 }}>
          <Tabs value={activeTab} onChange={setActiveTab} variant="pills" radius="md">
            <Tabs.List mb="lg">
              <Tabs.Tab value="model_v2" leftSection={<IconBrain size={16} />}>Model v2</Tabs.Tab>
              <Tabs.Tab value="dashboard" leftSection={<IconChartLine size={16} />}>Dashboard</Tabs.Tab>
              <Tabs.Tab value="today" leftSection={<IconBallFootball size={16} />}>Today's Matches</Tabs.Tab>
              <Tabs.Tab value="matches" leftSection={<IconBallFootball size={16} />}>Upcoming Matches</Tabs.Tab>
              <Tabs.Tab value="history" leftSection={<IconHistory size={16} />}>Betting History</Tabs.Tab>
              <Tabs.Tab value="passbook_user" leftSection={<IconHistory size={16} />}>My Passbook</Tabs.Tab>
              <Tabs.Tab value="passbook_system" leftSection={<IconHistory size={16} />}>System Passbook</Tabs.Tab>
              <Tabs.Tab value="analytics" leftSection={<IconBrain size={16} />}>Model Analytics</Tabs.Tab>
              <Tabs.Tab value="auto_betting" leftSection={<IconChartLine size={16} />}>Auto-Betting</Tabs.Tab>
              <Tabs.Tab value="backtest" leftSection={<IconFlask size={16} />}>Backtest Lab</Tabs.Tab>
            </Tabs.List>

            <Tabs.Panel value="model_v2"><ModelV2 /></Tabs.Panel>
            <Tabs.Panel value="dashboard"><DashboardHome /></Tabs.Panel>
            <Tabs.Panel value="today"><Matches title="Today's Matches" dateRange="today" /></Tabs.Panel>
            <Tabs.Panel value="matches"><Matches title="Upcoming Matches (Next 3 Days)" dateRange="upcoming" /></Tabs.Panel>
            <Tabs.Panel value="history">
              <Grid gutter="md">
                <Grid.Col span={6}><BetHistory title="System Recent Bets" source="System" /></Grid.Col>
                <Grid.Col span={6}><BetHistory title="My Virtual Bets" source="Manual" /></Grid.Col>
              </Grid>
            </Tabs.Panel>
            <Tabs.Panel value="passbook_user"><Passbook source="Manual" /></Tabs.Panel>
            <Tabs.Panel value="passbook_system"><Passbook source="System" /></Tabs.Panel>
            <Tabs.Panel value="analytics"><Analytics /></Tabs.Panel>
            <Tabs.Panel value="auto_betting"><PerformanceAnalytics /></Tabs.Panel>
            <Tabs.Panel value="backtest"><BacktestPage /></Tabs.Panel>
          </Tabs>
        </Container>
      </div>
    </MantineProvider>
  );
}

export default App;
