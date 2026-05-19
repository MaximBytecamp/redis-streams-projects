import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Activity,
  AlertTriangle,
  Check,
  Database,
  Play,
  Plus,
  RefreshCcw,
  RotateCcw,
  ShieldCheck,
  Skull,
  Trash2,
  Zap,
} from 'lucide-react';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';

async function api(path, options) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

function shortId(id) {
  if (!id) return 'none';
  return `...${id.slice(-8)}`;
}

function useLabState() {
  const [state, setState] = useState(null);
  const [notice, setNotice] = useState('Подключение к backend...');
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const next = await api('/api/state');
      setState(next);
      setNotice('Синхронизировано с Redis');
    } catch {
      setNotice('Backend недоступен');
    }
  }, []);

  const command = useCallback(
    async (path) => {
      setLoading(true);
      try {
        const result = await api(path, { method: 'POST' });
        setNotice(result.message);
        await refresh();
      } catch {
        setNotice('Команда не выполнена');
      } finally {
        setLoading(false);
      }
    },
    [refresh],
  );

  useEffect(() => {
    refresh();
    const timer = window.setInterval(refresh, 900);
    return () => window.clearInterval(timer);
  }, [refresh]);

  return { state, notice, loading, command, refresh };
}

function StatCard({ label, value, icon: Icon, tone }) {
  return (
    <section className={`stat-card ${tone}`}>
      <Icon size={18} />
      <div>
        <strong>{value}</strong>
        <span>{label}</span>
      </div>
    </section>
  );
}

function EntryRow({ entry }) {
  const status = entry.acked ? 'acked' : entry.pendingGroups.length ? 'pending' : 'unread';
  return (
    <article className={`entry-row ${status}`}>
      <div className="entry-id">{shortId(entry.id)}</div>
      <div className="entry-main">
        <strong>
          {entry.amount.toLocaleString('ru-RU')} {entry.currency}
        </strong>
        <span>
          uid:{entry.userId} · {entry.merchant}
        </span>
      </div>
      <div className="entry-groups">
        <span className={entry.billingAck ? 'done' : entry.pendingGroups.includes('billing') ? 'wait' : ''}>
          billing
        </span>
        <span className={entry.fraudAck ? 'done' : entry.pendingGroups.includes('fraud') ? 'wait' : ''}>
          fraud
        </span>
      </div>
    </article>
  );
}

function Worker({ worker }) {
  const Icon = worker.state === 'dead' ? Skull : worker.state === 'busy' ? Activity : Check;
  return (
    <div className={`worker ${worker.state}`}>
      <Icon size={15} />
      <span>{worker.name}</span>
      <strong>{worker.state === 'busy' ? shortId(worker.pendingId) : worker.state}</strong>
    </div>
  );
}

function GroupCard({ group, onRead, onCrash, onReplay, disabled }) {
  return (
    <section className="group-card">
      <div className="group-head">
        <div>
          <p>{group.label}</p>
          <h2>{group.name}</h2>
        </div>
        <div className="group-actions">
          <button className="icon-button primary" onClick={onRead} disabled={disabled} title="XREADGROUP">
            <Play size={17} />
          </button>
          <button className="icon-button" onClick={onCrash} disabled={disabled} title="Kill busy worker">
            <Skull size={17} />
          </button>
          <button className="icon-button" onClick={onReplay} disabled={disabled} title="Replay group">
            <RefreshCcw size={17} />
          </button>
        </div>
      </div>
      <div className="group-metrics">
        <span>pending {group.pending}</span>
        <span>last {shortId(group.lastDeliveredId)}</span>
      </div>
      <div className="workers">
        {group.workers.map((worker) => (
          <Worker key={worker.name} worker={worker} />
        ))}
      </div>
    </section>
  );
}

function OperationLog({ logs }) {
  return (
    <section className="terminal">
      {logs.length === 0 ? (
        <div className="log-line">Ждем первую команду...</div>
      ) : (
        logs.map((line, index) => (
          <div className={`log-line ${line.kind}`} key={`${line.ts}-${index}`}>
            <time>{new Date(line.ts).toLocaleTimeString('ru-RU')}</time>
            <span>{line.message}</span>
          </div>
        ))
      )}
    </section>
  );
}

function App() {
  const { state, notice, loading, command } = useLabState();
  const stats = state?.stats ?? { total: 0, acked: 0, pending: 0, dead: 0 };
  const entries = useMemo(() => state?.entries ?? [], [state]);

  return (
    <main className="app-shell">
      <header className="app-header">
        <div>
          <div className="eyebrow">
            <Database size={16} /> Redis Streams Lab
          </div>
          <h1>Payments stream вживую</h1>
          <p>Создавайте события, читайте их consumer groups, ломайте workers и возвращайте pending через XCLAIM.</p>
        </div>
        <div className="status-pill">
          <span className={notice.includes('недоступен') ? 'offline' : 'online'} />
          {notice}
        </div>
      </header>

      <section className="stats-grid">
        <StatCard label="в stream" value={stats.total} icon={Zap} tone="blue" />
        <StatCard label="полностью ACK" value={stats.acked} icon={Check} tone="green" />
        <StatCard label="pending" value={stats.pending} icon={AlertTriangle} tone="amber" />
        <StatCard label="dead workers" value={stats.dead} icon={Skull} tone="red" />
      </section>

      <section className="command-bar">
        <button onClick={() => command('/api/events')} disabled={loading}>
          <Plus size={17} /> XADD
        </button>
        <button onClick={() => command('/api/events/batch')} disabled={loading}>
          <Zap size={17} /> XADD x5
        </button>
        <button onClick={() => command('/api/workers/crash')} disabled={loading}>
          <Skull size={17} /> kill worker
        </button>
        <button onClick={() => command('/api/watchdog')} disabled={loading}>
          <ShieldCheck size={17} /> watchdog
        </button>
        <button onClick={() => command('/api/replay/billing')} disabled={loading}>
          <RefreshCcw size={17} /> replay billing
        </button>
        <button onClick={() => command('/api/replay/fraud')} disabled={loading}>
          <RefreshCcw size={17} /> replay fraud
        </button>
        <button className="ghost" onClick={() => command('/api/reset')} disabled={loading}>
          <Trash2 size={17} /> reset
        </button>
      </section>

      <section className="workspace">
        <div className="stream-panel">
          <div className="section-title">
            <div>
              <p>append-only log</p>
              <h2>{state?.stream ?? 'payments'}</h2>
            </div>
            <RotateCcw size={18} />
          </div>
          <div className="stream-list">
            {entries.length === 0 ? (
              <div className="empty">Stream пуст. Нажмите XADD.</div>
            ) : (
              entries.map((entry) => <EntryRow key={entry.id} entry={entry} />)
            )}
          </div>
        </div>

        <aside className="side-column">
          {(state?.groups ?? []).map((group) => (
            <GroupCard
              key={group.key}
              group={group}
              disabled={loading}
              onRead={() => command(`/api/groups/${group.key}/read`)}
              onCrash={() => command(`/api/groups/${group.key}/crash`)}
              onReplay={() => command(`/api/replay/${group.key}`)}
            />
          ))}
          <OperationLog logs={state?.logs ?? []} />
        </aside>
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
