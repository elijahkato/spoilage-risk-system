import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../auth.jsx';
import { Logo } from '../components/Layout.jsx';

export default function AuthPage({ mode }) {
  const isLogin = mode === 'login';
  const { login, register } = useAuth();
  const [form, setForm] = useState({ name: '', email: '', password: '', organisation: '' });
  const [error, setError] = useState('');
  const [fields, setFields] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  // Clear messages when switching between Sign in and Create account (UAT DEF-01).
  useEffect(() => {
    setError('');
    setFields({});
  }, [mode]);

  async function submit(e) {
    e.preventDefault();
    setError('');
    setFields({});
    setBusy(true);
    try {
      if (isLogin) await login(form.email, form.password);
      else await register(form);
    } catch (err) {
      setError(err.message);
      setFields(err.fields || {});
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen md:grid-cols-2">
      <aside className="hidden flex-col justify-between bg-brand-700 p-10 text-white md:flex">
        <Logo light />
        <div>
          <h1 className="max-w-md text-3xl font-bold leading-tight">Know which stored produce is at risk before it spoils.</h1>
          <p className="mt-4 max-w-md text-brand-100">
            Enter storage temperature, humidity and how long a batch has been stored. A Random Forest model trained on published storage data
            estimates its spoilage risk.
          </p>
        </div>
        <div className="flex gap-3 text-sm">
          {['Low', 'Medium', 'High'].map((l, i) => (
            <span key={l} className="flex items-center gap-2 rounded-full bg-white/10 px-3 py-1">
              <span className={`h-2.5 w-2.5 rounded-full ${['bg-risk-low', 'bg-risk-medium', 'bg-risk-high'][i]}`} />
              {l} risk
            </span>
          ))}
        </div>
      </aside>

      <section className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-4" noValidate>
          <div className="mb-6 md:hidden">
            <Logo />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-stone-900">{isLogin ? 'Sign in' : 'Create an account'}</h2>
            <p className="mt-1 text-sm text-stone-500">
              {isLogin ? 'Welcome back. Sign in to check your stored batches.' : 'Storage managers and farmers can keep a history of every batch.'}
            </p>
          </div>

          {error && <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

          {!isLogin && (
            <div>
              <label className="label" htmlFor="name">Full name</label>
              <input id="name" className="input" value={form.name} onChange={set('name')} autoComplete="name" />
              {fields.name && <p className="field-error">{fields.name}</p>}
            </div>
          )}
          <div>
            <label className="label" htmlFor="email">Email</label>
            <input id="email" type="email" className="input" value={form.email} onChange={set('email')} autoComplete="email" />
            {fields.email && <p className="field-error">{fields.email}</p>}
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <input id="password" type="password" className="input" value={form.password} onChange={set('password')} autoComplete={isLogin ? 'current-password' : 'new-password'} />
            {fields.password && <p className="field-error">{fields.password}</p>}
          </div>
          {!isLogin && (
            <div>
              <label className="label" htmlFor="org">Farm / store / organisation <span className="font-normal text-stone-400">(optional)</span></label>
              <input id="org" className="input" value={form.organisation} onChange={set('organisation')} />
            </div>
          )}
          <button className="btn w-full" disabled={busy}>{busy ? 'Please wait…' : isLogin ? 'Sign in' : 'Create account'}</button>
          <p className="text-center text-sm text-stone-500">
            {isLogin ? 'New here? ' : 'Already have an account? '}
            <Link className="font-semibold text-brand-600 hover:underline" to={isLogin ? '/register' : '/login'}>
              {isLogin ? 'Create an account' : 'Sign in'}
            </Link>
          </p>
        </form>
      </section>
    </div>
  );
}
