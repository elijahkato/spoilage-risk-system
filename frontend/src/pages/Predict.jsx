import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api, PRODUCE, produceLabel, RISK_STYLE } from '../api';
import { useAuth } from '../auth.jsx';
import RiskBadge from '../components/RiskBadge.jsx';

const empty = { produceType: 'tomato', temperature: '', humidity: '', storageDays: '', batchName: '', location: '' };

export function ResultCard({ p }) {
  const r = p.result;
  const s = RISK_STYLE[r.riskLevel];
  const probs = r.probabilities || {};
  // Borderline result: the two most likely levels are within 5 percentage points (UAT OBS-02).
  const ranked = Object.entries(probs).sort((a, b) => b[1] - a[1]);
  const borderline = ranked.length > 1 && ranked[0][1] - ranked[1][1] < 0.05 ? ranked[1][0] : null;
  return (
    <div className={`card border-2 ${s.soft}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm text-stone-500">
            {produceLabel(p.input.produceType)}
            {p.batchName ? ` · ${p.batchName}` : ''}
          </p>
          <h3 className={`mt-1 text-3xl font-bold ${s.text}`}>{r.riskLevel} risk</h3>
          <p className="text-sm font-medium text-stone-600">{s.status}</p>
        </div>
        <div className={`grid h-16 w-16 place-items-center rounded-full text-white ${s.bg}`}>
          <span className="text-lg font-bold">{Math.round(r.confidence * 100)}%</span>
        </div>
      </div>
      <p className="mt-4 rounded-lg bg-white/70 p-3 text-sm text-stone-700">{r.advice}</p>
      {borderline && (
        <p className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <b>Borderline result:</b> {r.riskLevel} and {borderline} are almost equally likely. Treat this batch as {['Low', 'Medium', 'High'].indexOf(borderline) > ['Low', 'Medium', 'High'].indexOf(r.riskLevel) ? borderline : r.riskLevel} risk to be safe, and check it again soon.
        </p>
      )}

      <div className="mt-4 space-y-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">Model probability</p>
        {['Low', 'Medium', 'High'].map((k) => (
          <div key={k} className="flex items-center gap-3 text-sm">
            <span className="w-16 text-stone-600">{k}</span>
            <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-stone-200">
              <div className={`h-full ${RISK_STYLE[k].bg}`} style={{ width: `${(probs[k] || 0) * 100}%` }} />
            </div>
            <span className="w-12 text-right tabular-nums text-stone-600">{Math.round((probs[k] || 0) * 100)}%</span>
          </div>
        ))}
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        {[
          ['Temperature', `${p.input.temperature} °C`],
          ['Humidity', `${p.input.humidity} %`],
          ['Days stored', p.input.storageDays],
          ['Heat-Moisture Index', r.hmi],
        ].map(([k, v]) => (
          <div key={k} className="rounded-lg bg-white/70 p-2.5">
            <dt className="text-xs text-stone-500">{k}</dt>
            <dd className="font-semibold tabular-nums">{v}</dd>
          </div>
        ))}
      </dl>
      {p.responseMs != null && <p className="mt-3 text-xs text-stone-400">Response time: {Math.round(p.responseMs)} ms</p>}
    </div>
  );
}

export default function Predict() {
  const { token } = useAuth();
  const [form, setForm] = useState(empty);
  const [fields, setFields] = useState({});
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const produce = PRODUCE.find((x) => x.value === form.produceType);

  async function submit(e) {
    e.preventDefault();
    setError('');
    setFields({});
    setBusy(true);
    try {
      const body = {
        ...form,
        temperature: form.temperature === '' ? '' : Number(form.temperature),
        humidity: form.humidity === '' ? '' : Number(form.humidity),
        storageDays: form.storageDays === '' ? '' : Number(form.storageDays),
      };
      const d = await api('/predictions', { method: 'POST', body, token });
      setResult(d.prediction);
    } catch (err) {
      setResult(null); // never leave an earlier batch's result on screen (UAT DEF-02)
      setError(err.message);
      setFields(err.fields || {});
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <form onSubmit={submit} className="card space-y-4" noValidate>
        <div>
          <h1 className="text-xl font-bold text-stone-900">Check a stored batch</h1>
          <p className="text-sm text-stone-500">Enter the current storage conditions to estimate spoilage risk.</p>
        </div>
        {error && <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

        <div>
          <span className="label">Produce type</span>
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-5">
            {PRODUCE.map((p) => (
              <button
                type="button"
                key={p.value}
                onClick={() => setForm({ ...form, produceType: p.value })}
                className={`rounded-lg border px-2 py-2 text-sm font-medium transition ${
                  form.produceType === p.value ? 'border-brand-500 bg-brand-50 text-brand-700' : 'border-stone-300 hover:bg-stone-50'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          <p className="mt-1.5 text-xs text-stone-500">Recommended storage: {produce?.ideal} (FAO, 2004)</p>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="label" htmlFor="t">Temperature (°C)</label>
            <input id="t" className="input" inputMode="decimal" type="number" step="0.1" value={form.temperature} onChange={set('temperature')} placeholder="e.g. 29" />
            {fields.temperature && <p className="field-error">{fields.temperature}</p>}
          </div>
          <div>
            <label className="label" htmlFor="h">Humidity (%)</label>
            <input id="h" className="input" inputMode="decimal" type="number" step="0.1" value={form.humidity} onChange={set('humidity')} placeholder="e.g. 78" />
            {fields.humidity && <p className="field-error">{fields.humidity}</p>}
          </div>
          <div>
            <label className="label" htmlFor="d">Days in storage</label>
            <input id="d" className="input" inputMode="numeric" type="number" step="1" value={form.storageDays} onChange={set('storageDays')} placeholder="e.g. 5" />
            {fields.storageDays && <p className="field-error">{fields.storageDays}</p>}
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="b">Batch name <span className="font-normal text-stone-400">(optional)</span></label>
            <input id="b" className="input" value={form.batchName} onChange={set('batchName')} placeholder="e.g. Tomato crates – Mile 12" />
          </div>
          <div>
            <label className="label" htmlFor="l">Location <span className="font-normal text-stone-400">(optional)</span></label>
            <input id="l" className="input" value={form.location} onChange={set('location')} placeholder="e.g. Warehouse B, Kaduna" />
          </div>
        </div>

        <div className="flex gap-3">
          <button className="btn flex-1" disabled={busy}>{busy ? 'Predicting…' : 'Predict spoilage risk'}</button>
          <button type="button" className="btn-ghost" onClick={() => { setForm(empty); setResult(null); setFields({}); setError(''); }}>
            Clear
          </button>
        </div>
      </form>

      <div>
        {result ? (
          <div className="space-y-3">
            <ResultCard p={result} />
            <Link to="/history" className="text-sm font-semibold text-brand-600 hover:underline">View all past checks →</Link>
          </div>
        ) : (
          <div className="card grid h-full min-h-64 place-items-center text-center text-stone-500">
            <div>
              <div className="mx-auto mb-3 flex w-fit gap-2">
                {['Low', 'Medium', 'High'].map((l) => <RiskBadge key={l} level={l} />)}
              </div>
              <p className="text-sm">Your result will appear here.</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
