const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(message, status, fields) {
    super(message);
    this.status = status;
    this.fields = fields || {};
  }
}

export async function api(path, { method = 'GET', body, token } = {}) {
  let res;
  try {
    res = await fetch(`${BASE}/api${path}`, {
      method,
      headers: {
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError('Cannot reach the server. Check your connection and try again.', 0);
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.error || `Request failed (${res.status})`, res.status, data.fields);
  return data;
}

export const PRODUCE = [
  { value: 'tomato', label: 'Tomato', ideal: '12.5–15 °C, 90–95 % RH' },
  { value: 'pepper', label: 'Pepper', ideal: '7–13 °C, 90–95 % RH' },
  { value: 'yam', label: 'Yam', ideal: '~16 °C, 70–80 % RH' },
  { value: 'onion', label: 'Onion', ideal: '0–5 °C, 65–70 % RH' },
  { value: 'potato', label: 'Irish potato', ideal: '4.5–13 °C, 90–95 % RH' },
];

export const produceLabel = (v) => PRODUCE.find((p) => p.value === v)?.label || v;

export const RISK_STYLE = {
  Low: { bg: 'bg-risk-low', text: 'text-risk-low', soft: 'bg-green-50 border-green-200', status: 'Safe', hex: '#2e9e5b' },
  Medium: { bg: 'bg-risk-medium', text: 'text-risk-medium', soft: 'bg-amber-50 border-amber-200', status: 'Warning', hex: '#d9971c' },
  High: { bg: 'bg-risk-high', text: 'text-risk-high', soft: 'bg-red-50 border-red-200', status: 'Red Alert', hex: '#d64545' },
};

export const fmtDate = (d) =>
  new Date(d).toLocaleString('en-NG', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
