// Vercel entry point for the Express API gateway (all /api/* routes except /api/ml).
// The database connection is opened once per instance and reused.
const { createApp } = require('../backend/src/app');
const { createStore } = require('../backend/src/store');
const { createMlClient } = require('../backend/src/mlClient');

const {
  MONGO_URI,
  JWT_SECRET,
  ML_SERVICE_KEY = '',
  ML_TIMEOUT_MS = '25000',
  CORS_ORIGIN = '*',
  VERCEL_PROJECT_PRODUCTION_URL,
} = process.env;

// The ML service is the Python function in this same project (api/ml.py).
const ML_SERVICE_URL = process.env.ML_SERVICE_URL
  || (VERCEL_PROJECT_PRODUCTION_URL ? `https://${VERCEL_PROJECT_PRODUCTION_URL}/api/ml` : 'http://127.0.0.1:8000');

let ready;
function init() {
  if (!ready) {
    ready = (async () => {
      if (!MONGO_URI || !JWT_SECRET) throw new Error('MONGO_URI and JWT_SECRET must be set in Vercel');
      const store = createStore(MONGO_URI);
      await store.connect(MONGO_URI);
      const mlClient = createMlClient({ baseUrl: ML_SERVICE_URL, serviceKey: ML_SERVICE_KEY, timeoutMs: Number(ML_TIMEOUT_MS) });
      return createApp({ store, mlClient, jwtSecret: JWT_SECRET, corsOrigin: CORS_ORIGIN });
    })().catch((err) => {
      ready = undefined; // retry on the next request
      throw err;
    });
  }
  return ready;
}

module.exports = async (req, res) => {
  try {
    const app = await init();
    return app(req, res);
  } catch (err) {
    console.error('Startup failed:', err.message);
    res.statusCode = 503;
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify({ error: 'Service is starting or misconfigured. Please try again shortly.' }));
  }
};
