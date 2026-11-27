// HTTP client for the FastAPI ML microservice (non-blocking, with timeout).
function createMlClient({ baseUrl, serviceKey = '', timeoutMs = 10000 }) {
  return {
    async predict(payload) {
      const res = await fetch(`${baseUrl.replace(/\/$/, '')}/predict`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(serviceKey ? { 'X-Service-Key': serviceKey } : {}) },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (!res.ok) throw new Error(`ML service responded ${res.status}`);
      return res.json();
    },
    async health() {
      const res = await fetch(`${baseUrl.replace(/\/$/, '')}/health`, { signal: AbortSignal.timeout(timeoutMs) });
      return res.json();
    },
  };
}

module.exports = { createMlClient };
