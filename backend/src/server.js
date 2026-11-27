require('dotenv').config();
const { createApp } = require('./app');
const { createStore } = require('./store');
const { createMlClient } = require('./mlClient');

const {
  PORT = 5000,
  MONGO_URI = 'mongodb://127.0.0.1:27017/spoilage_risk',
  JWT_SECRET,
  ML_SERVICE_URL = 'http://127.0.0.1:8000',
  ML_SERVICE_KEY = '',
  CORS_ORIGIN = '*',
  FRONTEND_DIST = '',
} = process.env;

if (!JWT_SECRET) {
  console.error('JWT_SECRET is not set. Copy .env.example to .env and fill it in.');
  process.exit(1);
}

(async () => {
  const store = createStore(MONGO_URI);
  await store.connect(MONGO_URI);
  console.log(`Database connected (${store.kind})`);
  const mlClient = createMlClient({ baseUrl: ML_SERVICE_URL, serviceKey: ML_SERVICE_KEY });
  const app = createApp({ store, mlClient, jwtSecret: JWT_SECRET, corsOrigin: CORS_ORIGIN, frontendDist: FRONTEND_DIST });
  app.listen(PORT, () => console.log(`API gateway listening on http://localhost:${PORT}`));
})().catch((err) => {
  console.error('Failed to start:', err.message);
  process.exit(1);
});
