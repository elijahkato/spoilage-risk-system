import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, fmtDate, produceLabel, RISK_STYLE } from '../api';
import { useAuth } from '../auth.jsx';
import RiskBadge from '../components/RiskBadge.jsx';

function Stat({ label, value, tone }) {
  return (
    <div className="card">
      <p className="text-sm text-stone-500">{label}</p>
      <p className={`mt-1 text-3xl font-bold tabular-nums ${tone || 'text-stone-900'}`}>{value}</p>
    </div>
  );
}

export default function Dashboard() {
  const { token, user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    api('/predictions/summary', { token }).then(setData).catch((e) => setError(e.message));
  }, [token]);
  useEffect(load, [load]);

  async function acknowledge(id) {
    await api(`/predictions/${id}/acknowledge`, { method: 'PATCH', token });
    load();
  }

  if (error) return <div className="card text-red-700">{error}</div>;
  if (!data) return <div className="text-stone-500">Loading dashboard…</div>;

  const chart = Object.entries(data.byProduce).map(([k, v]) => ({ name: produceLabel(k), ...v }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-stone-900">Hello, {user?.name?.split(' ')[0]}</h1>
          <p className="text-sm text-stone-500">Overview of your stored produce checks.</p>
        </div>
        <Link to="/predict" className="btn">+ New check</Link>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Total checks" value={data.total} />
        <Stat label="Low risk" value={data.counts.Low} tone={RISK_STYLE.Low.text} />
        <Stat label="Medium risk" value={data.counts.Medium} tone={RISK_STYLE.Medium.text} />
        <Stat label="High risk" value={data.counts.High} tone={RISK_STYLE.High.text} />
      </div>

      {data.total === 0 ? (
        <div className="card text-center text-stone-600">
          <p className="font-medium">No checks yet.</p>
          <p className="mt-1 text-sm">Run your first prediction to see alerts and trends here.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
          <div className="card">
            <h2 className="font-semibold text-stone-900">Risk by produce type</h2>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chart} margin={{ left: -20 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e7e5e4" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  {['Low', 'Medium', 'High'].map((k) => (
                    <Bar key={k} dataKey={k} stackId="a" fill={RISK_STYLE[k].hex} radius={k === 'High' ? [4, 4, 0, 0] : 0} />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card">
            <h2 className="flex items-center gap-2 font-semibold text-stone-900">
              Early-warning alerts
              {data.alerts.length > 0 && <span className="rounded-full bg-risk-high px-2 py-0.5 text-xs text-white">{data.alerts.length}</span>}
            </h2>
            {data.alerts.length === 0 ? (
              <p className="mt-4 text-sm text-stone-500">No open alerts. All checked batches are low risk or acknowledged.</p>
            ) : (
              <ul className="mt-3 divide-y divide-stone-100">
                {data.alerts.map((a) => (
                  <li key={a.id} className="flex items-center justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <RiskBadge level={a.result.riskLevel} withStatus />
                      </div>
                      <p className="mt-1 truncate text-sm font-medium">
                        {produceLabel(a.input.produceType)}
                        {a.batchName ? ` · ${a.batchName}` : ''}
                      </p>
                      <p className="text-xs text-stone-500">{fmtDate(a.createdAt)}</p>
                    </div>
                    <button className="btn-ghost shrink-0" onClick={() => acknowledge(a.id)}>Acknowledge</button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
