import React, { useEffect, useState, useCallback } from 'react';
import { Alert, Badge, Button, Card, Grid, Group, Paper, Stack, Table, Text, Title, Loader } from '@mantine/core';
import { IconInfoCircle, IconRefresh } from '@tabler/icons-react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts';
import axios from 'axios';

const pct = (x, digits = 1) => (x === null || x === undefined ? '–' : `${(100 * x).toFixed(digits)}%`);

const Stat = ({ label, value, hint, color }) => (
  <div>
    <Text size="xs" c="dimmed" tt="uppercase" fw={700}>{label}</Text>
    <Text size="lg" fw={700} c={color}>{value}</Text>
    {hint && <Text size="xs" c="dimmed">{hint}</Text>}
  </div>
);

const Split = ({ title, s }) => (
  <Stack gap={4}>
    <Text fw={600} size="sm">{title}</Text>
    {!s || !s.bets ? <Text size="sm" c="dimmed">No bets</Text> : (
      <Group gap="xl">
        <Stat label="Bets" value={s.bets.toLocaleString()} />
        <Stat label="ROI" value={pct(s.roi, 2)} hint={`95% CI ${pct(s.roi_ci95[0])} to ${pct(s.roi_ci95[1])}`}
          color={s.roi_ci95[0] > 0 ? 'green' : s.roi_ci95[1] < 0 ? 'red' : undefined} />
        <Stat label="Avg CLV" value={pct(s.avg_clv, 2)} color={s.avg_clv > 0 ? 'green' : 'red'} />
        <Stat label="Beat close" value={pct(s.beat_close_rate, 0)} />
      </Group>
    )}
  </Stack>
);

const StrategyCard = ({ name, st }) => {
  const curve = (st.test_kelly?.curve || []).map(([date, bank]) => ({ date, bank }));
  return (
    <Card withBorder radius="md" p="lg">
      <Group justify="space-between" mb="xs">
        <Title order={4}>{name === 'sharp' ? 'Sharp-price strategy' : 'Own-model strategy'}</Title>
        {st.rule.enabled
          ? <Badge color="green">ON · edge ≥ {pct(st.rule.min_edge, 0)} · price ≤ {st.rule.max_price}</Badge>
          : <Badge color="gray">OFF · no edge on validation</Badge>}
      </Group>
      <Text size="sm" c="dimmed" mb="md">{st.description}</Text>
      <Stack gap="md">
        <Split title="Validation 2010–2018 (rule chosen here)" s={st.validation} />
        <Split title="Test 2019 onward (never seen while choosing)" s={st.test} />
        {curve.length > 1 && (
          <div>
            <Text fw={600} size="sm" mb={4}>
              Test-period quarter-Kelly, virtual 1,000 → {st.test_kelly.end.toLocaleString()} (worst drop {pct(st.test_kelly.max_drawdown, 0)})
            </Text>
            <div style={{ height: 220 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={curve} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" minTickGap={40} tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} width={50} />
                  <Tooltip />
                  <ReferenceLine y={1000} stroke="#888" strokeDasharray="4 4" />
                  <Line type="monotone" dataKey="bank" stroke="#228be6" dot={false} strokeWidth={2} name="Virtual bank" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </Stack>
    </Card>
  );
};

const Upcoming = ({ fixtures }) => {
  if (!fixtures.length) {
    return <Text c="dimmed" size="sm">No upcoming fixtures in the feed yet. football-data.co.uk usually adds weekend games on Thursday or Friday; press “Update data” then.</Text>;
  }
  return (
    <Table striped highlightOnHover>
      <Table.Thead>
        <Table.Tr>
          <Table.Th>Kick-off</Table.Th><Table.Th>League</Table.Th><Table.Th>Match</Table.Th>
          <Table.Th>Model H / D / A</Table.Th><Table.Th>Odds H / D / A</Table.Th><Table.Th>Virtual bet</Table.Th>
        </Table.Tr>
      </Table.Thead>
      <Table.Tbody>
        {fixtures.map((f) => {
          const pick = [f.sharp_value, f.model_value].find((v) => v && v.bet);
          const team = pick && (pick.pick === 'home' ? f.home : pick.pick === 'away' ? f.away : 'Draw');
          return (
            <Table.Tr key={`${f.date}-${f.home}-${f.away}`}>
              <Table.Td>{f.date} {f.time}</Table.Td>
              <Table.Td>{f.league}</Table.Td>
              <Table.Td>{f.home} v {f.away}</Table.Td>
              <Table.Td>{pct(f.prob.home, 0)} / {pct(f.prob.draw, 0)} / {pct(f.prob.away, 0)}</Table.Td>
              <Table.Td>{f.odds.home} / {f.odds.draw} / {f.odds.away}</Table.Td>
              <Table.Td>{pick
                ? <Badge color="green">{team} @ {pick.price} · edge {pct(pick.ev)} · stake {pick.stake}</Badge>
                : <Text size="sm" c="dimmed">no bet</Text>}</Table.Td>
            </Table.Tr>
          );
        })}
      </Table.Tbody>
    </Table>
  );
};

export default function ModelV2() {
  const [report, setReport] = useState(null);
  const [preds, setPreds] = useState(null);
  const [wallet, setWallet] = useState(null);
  const [refresh, setRefresh] = useState({ running: false });
  const [error, setError] = useState(null);

  const load = useCallback(() => {
    Promise.all([axios.get('/api/v2/report'), axios.get('/api/v2/predictions'), axios.get('/api/v2/wallet')])
      .then(([r, p, w]) => { setReport(r.data); setPreds(p.data); setWallet(w.data); setError(null); })
      .catch((e) => setError(e.response?.data?.detail || e.message));
  }, []);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!refresh.running) return undefined;
    const t = setInterval(() => {
      axios.get('/api/v2/refresh/status').then((r) => {
        setRefresh(r.data);
        if (!r.data.running) load();
      });
    }, 3000);
    return () => clearInterval(t);
  }, [refresh.running, load]);

  const startRefresh = () => axios.post('/api/v2/refresh').then((r) => setRefresh(r.data));

  if (error) return <Alert color="red" title="Model not ready">{String(error)}</Alert>;
  if (!report || !preds) return <Loader />;

  const acc = report.accuracy.test;
  return (
    <Stack gap="lg">
      <Alert icon={<IconInfoCircle />} color="yellow" title="Virtual money only">
        Paper trading for research. A positive closing-line value is the best early sign of an edge, but the realised
        profit on the test seasons is not statistically above zero, and real bookmakers limit accounts that win.
      </Alert>

      <Paper withBorder p="lg" radius="md">
        <Group justify="space-between" align="flex-start">
          <Group gap="xl">
            <Stat label="Matches" value={report.data.matches.toLocaleString()} hint={`${report.data.leagues.length} leagues since ${report.data.first_season}/${String(report.data.first_season + 1).slice(2)}`} />
            <Stat label="Last result" value={report.data.last_match} hint={report.data.source} />
            <Stat label="Test log loss" value={acc.log_loss.model.toFixed(4)} hint={`market ${acc.log_loss.market.toFixed(4)} (lower is better)`}
              color={acc.log_loss.model < acc.log_loss.market ? 'green' : 'red'} />
            <Stat label="Test accuracy" value={pct(acc.accuracy.model)} hint={`market ${pct(acc.accuracy.market)}`} />
            {wallet && <Stat label="System wallet (virtual)" value={wallet.balance.toFixed(2)} hint={`${wallet.pending} pending · ${wallet.settled} settled`} />}
          </Group>
          <Stack gap={4} align="flex-end">
            <Button leftSection={<IconRefresh size={16} />} loading={refresh.running} onClick={startRefresh}>Update data</Button>
            <Text size="xs" c="dimmed">Model built {report.generated}</Text>
            {refresh.error && <Text size="xs" c="red">{refresh.error}</Text>}
          </Stack>
        </Group>
      </Paper>

      <Card withBorder radius="md" p="lg">
        <Title order={4} mb="sm">Upcoming fixtures</Title>
        <Upcoming fixtures={preds.fixtures} />
      </Card>

      <Grid>
        {Object.entries(report.strategies).map(([name, st]) => (
          <Grid.Col key={name} span={{ base: 12, lg: 6 }}><StrategyCard name={name} st={st} /></Grid.Col>
        ))}
      </Grid>
    </Stack>
  );
}
