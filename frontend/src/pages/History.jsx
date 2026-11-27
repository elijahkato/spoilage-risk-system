import { useEffect, useState } from 'react';
import { api, fmtDate, PRODUCE, produceLabel } from '../api';
import { useAuth } from '../auth.jsx';
import RiskBadge from '../components/RiskBadge.jsx';
import { ResultCard } from './Predict.jsx';

export default function History() {
  const { token } = useAuth();
  const [filters, setFilters] = useState({ produceType: '', riskLevel: '' });
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    const q = new URLSearchParams({ limit: '100', ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)) });
    api(`/predictions?${q}`, { token }).then(setData).catch((e) => setError(e.message));
  }, [filters, token]);

  async function remove(id) {
    await api(`/predictions/${id}`, { method: 'DELETE', token });
    setData((d) => ({ ...d, items: d.items.filter((p) => p.id !== id), total: d.total - 1 }));
    if (selected?.id === id) setSelected(null);
  }

  function exportCsv() {
    const head = ['date', 'batch', 'location', 'produce', 'temperature_c', 'humidity_pct', 'storage_days', 'risk', 'confidence'];
    const rows = data.items.map((p) => [
      new Date(p.createdAt).toISOString(), p.batchName || '', p.location || '', p.input.produceType,
      p.input.temperature, p.input.humidity, p.input.storageDays, p.result.riskLevel, p.result.confidence,
    ]);
    const csv = [head, ...rows].map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    a.download = 'spoilage-predictions.csv';
    a.click();
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-stone-900">Prediction history</h1>
          <p className="text-sm text-stone-500">{data ? `${data.total} record${data.total === 1 ? '' : 's'}` : 'Loading…'}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select className="input w-auto py-2 text-sm" value={filters.produceType} onChange={(e) => setFilters({ ...filters, produceType: e.target.value })} aria-label="Filter by produce">
            <option value="">All produce</option>
            {PRODUCE.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
          </select>
          <select className="input w-auto py-2 text-sm" value={filters.riskLevel} onChange={(e) => setFilters({ ...filters, riskLevel: e.target.value })} aria-label="Filter by risk">
            <option value="">All risk levels</option>
            {['Low', 'Medium', 'High'].map((r) => <option key={r}>{r}</option>)}
          </select>
          <button className="btn-ghost" onClick={exportCsv} disabled={!data?.items?.length}>Export CSV</button>
        </div>
      </div>

      {error && <div className="card text-red-700">{error}</div>}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="card overflow-x-auto p-0">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="border-b border-stone-200 bg-stone-50 text-xs uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Produce / batch</th>
                <th className="px-4 py-3 text-right">Temp</th>
                <th className="px-4 py-3 text-right">RH</th>
                <th className="px-4 py-3 text-right">Days</th>
                <th className="px-4 py-3">Risk</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {data?.items?.map((p) => (
                <tr key={p.id} onClick={() => setSelected(p)} className={`cursor-pointer hover:bg-stone-50 ${selected?.id === p.id ? 'bg-brand-50' : ''}`}>
                  <td className="whitespace-nowrap px-4 py-3 text-stone-500">{fmtDate(p.createdAt)}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{produceLabel(p.input.produceType)}</div>
                    {p.batchName && <div className="text-xs text-stone-500">{p.batchName}</div>}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{p.input.temperature}°</td>
                  <td className="px-4 py-3 text-right tabular-nums">{p.input.humidity}%</td>
                  <td className="px-4 py-3 text-right tabular-nums">{p.input.storageDays}</td>
                  <td className="px-4 py-3"><RiskBadge level={p.result.riskLevel} /></td>
                  <td className="px-4 py-3 text-right">
                    <button className="text-xs text-stone-400 hover:text-risk-high" onClick={(e) => { e.stopPropagation(); remove(p.id); }}>Delete</button>
                  </td>
                </tr>
              ))}
              {data?.items?.length === 0 && (
                <tr><td colSpan="7" className="px-4 py-10 text-center text-stone-500">No predictions match these filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div>{selected ? <ResultCard p={selected} /> : <div className="card text-sm text-stone-500">Select a row to see its full result.</div>}</div>
      </div>
    </div>
  );
}
