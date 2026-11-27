const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const morgan = require('morgan');
const rateLimit = require('express-rate-limit');
const authRoutes = require('./routes/auth');
const predictionRoutes = require('./routes/predictions');

function createApp({ store, mlClient, jwtSecret, corsOrigin = '*', logRequests = true, frontendDist = '' }) {
  const app = express();
  app.set('trust proxy', 1);
  app.use(helmet({ contentSecurityPolicy: false, frameguard: false }));
  app.use(cors({ origin: corsOrigin === '*' ? true : corsOrigin.split(',').map((s) => s.trim()) }));
  app.use(express.json({ limit: '20kb' }));
  if (logRequests) app.use(morgan('dev'));

  app.get('/api/health', async (req, res) => {
    let ml = 'unreachable';
    try {
      ml = (await mlClient.health()).status;
    } catch {
      /* reported below */
    }
    res.json({ status: 'ok', database: store.kind, mlService: ml });
  });

  // Brute-force protection on login/register.
  app.use('/api/auth', rateLimit({ windowMs: 15 * 60 * 1000, limit: 100 }), authRoutes({ store, jwtSecret }));
  app.use('/api/predictions', predictionRoutes({ store, jwtSecret, mlClient }));

  // Optional: serve the built React app from the same port (used in Google
  // Colab and single-server deployments). Set FRONTEND_DIST to its folder.
  if (frontendDist) {
    const path = require('path');
    app.use(express.static(frontendDist));
    app.use((req, res, next) => (req.method === 'GET' && !req.path.startsWith('/api') ? res.sendFile(path.join(frontendDist, 'index.html')) : next()));
  }

  app.use((req, res) => res.status(404).json({ error: 'Not found' }));
  // eslint-disable-next-line no-unused-vars
  app.use((err, req, res, next) => {
    if (err.type === 'entity.parse.failed') return res.status(400).json({ error: 'Malformed JSON body' });
    console.error(err);
    res.status(500).json({ error: 'Internal server error' });
  });
  return app;
}

module.exports = { createApp };
