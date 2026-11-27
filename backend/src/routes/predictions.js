const express = require('express');
const { requireAuth } = require('../middleware/auth');
const { validatePredictionInput, PRODUCE_TYPES } = require('../validate');

const ALERT_FOR = { High: 'Red Alert', Medium: 'Warning', Low: 'Safe' };

module.exports = function predictionRoutes({ store, jwtSecret, mlClient }) {
  const router = express.Router();
  router.use(requireAuth(jwtSecret));

  // Run a new prediction: validate -> call ML service -> store -> respond.
  router.post('/', async (req, res, next) => {
    const t0 = process.hrtime.bigint();
    try {
      const { errors, value } = validatePredictionInput(req.body);
      if (Object.keys(errors).length) return res.status(400).json({ error: 'Validation failed', fields: errors });

      let ml;
      try {
        ml = await mlClient.predict({
          produce_type: value.produceType,
          temperature: value.temperature,
          humidity: value.humidity,
          storage_days: value.storageDays,
        });
      } catch (err) {
        return res.status(502).json({ error: 'Prediction service is unavailable. Please try again shortly.', detail: err.message });
      }

      const responseMs = Number(process.hrtime.bigint() - t0) / 1e6;
      const saved = await store.createPrediction({
        user: req.userId,
        batchName: value.batchName,
        location: value.location,
        input: {
          produceType: value.produceType,
          temperature: value.temperature,
          humidity: value.humidity,
          storageDays: value.storageDays,
        },
        result: {
          riskLevel: ml.risk_level,
          confidence: ml.confidence,
          timeRuleApplied: Boolean(ml.time_rule_applied),
          probabilities: ml.probabilities,
          hmi: ml.hmi,
          temporalDecay: ml.temporal_decay,
          advice: ml.advice,
          modelVersion: ml.model_version,
        },
        alert: { status: ALERT_FOR[ml.risk_level], acknowledged: ml.risk_level === 'Low' },
        responseMs: Math.round(responseMs * 100) / 100,
      });
      res.status(201).json({ prediction: saved });
    } catch (err) {
      next(err);
    }
  });

  // Prediction history with optional filters.
  router.get('/', async (req, res, next) => {
    try {
      const limit = Math.min(Math.max(parseInt(req.query.limit, 10) || 50, 1), 200);
      const skip = Math.max(parseInt(req.query.skip, 10) || 0, 0);
      const produceType = PRODUCE_TYPES.includes(req.query.produceType) ? req.query.produceType : undefined;
      const riskLevel = ['Low', 'Medium', 'High'].includes(req.query.riskLevel) ? req.query.riskLevel : undefined;
      const { items, total } = await store.listPredictions(req.userId, { limit, skip, produceType, riskLevel });
      res.json({ items, total, limit, skip });
    } catch (err) {
      next(err);
    }
  });

  // Dashboard summary + unacknowledged early-warning alerts.
  router.get('/summary', async (req, res, next) => {
    try {
      const { items } = await store.listPredictions(req.userId, { limit: 1000 });
      const counts = { Low: 0, Medium: 0, High: 0 };
      const byProduce = {};
      for (const p of items) {
        counts[p.result.riskLevel] += 1;
        const k = p.input.produceType;
        byProduce[k] = byProduce[k] || { Low: 0, Medium: 0, High: 0 };
        byProduce[k][p.result.riskLevel] += 1;
      }
      const alerts = items.filter((p) => p.result.riskLevel !== 'Low' && !p.alert?.acknowledged).slice(0, 20);
      res.json({ total: items.length, counts, byProduce, alerts, recent: items.slice(0, 30) });
    } catch (err) {
      next(err);
    }
  });

  router.get('/:id', async (req, res, next) => {
    try {
      const p = await store.getPrediction(req.userId, req.params.id);
      if (!p) return res.status(404).json({ error: 'Prediction not found' });
      res.json({ prediction: p });
    } catch (err) {
      next(err);
    }
  });

  router.patch('/:id/acknowledge', async (req, res, next) => {
    try {
      const p = await store.updatePrediction(req.userId, req.params.id, { 'alert.acknowledged': true });
      if (!p) return res.status(404).json({ error: 'Prediction not found' });
      res.json({ prediction: p });
    } catch (err) {
      next(err);
    }
  });

  router.delete('/:id', async (req, res, next) => {
    try {
      const ok = await store.deletePrediction(req.userId, req.params.id);
      if (!ok) return res.status(404).json({ error: 'Prediction not found' });
      res.status(204).end();
    } catch (err) {
      next(err);
    }
  });

  return router;
};
