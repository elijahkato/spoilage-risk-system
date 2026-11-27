const request = require('supertest');
const { createApp } = require('../src/app');
const { createStore } = require('../src/store');
const { Prediction, User } = require('../src/models');
const { validatePredictionInput } = require('../src/validate');

// Stub ML service so backend tests do not depend on Python running.
const mlClient = {
  calls: 0,
  fail: false,
  async predict(p) {
    this.calls += 1;
    if (this.fail) throw new Error('down');
    const risk = p.storage_days > 10 ? 'High' : p.storage_days > 5 ? 'Medium' : 'Low';
    return {
      risk_level: risk, confidence: 0.9, probabilities: { Low: 0.05, Medium: 0.05, High: 0.9 },
      hmi: p.temperature * p.humidity, temporal_decay: (p.storage_days * p.temperature * p.humidity) / 1000,
      advice: 'x', model_version: 'test', inference_ms: 5,
    };
  },
  async health() { return { status: 'ok' }; },
};

const store = createStore('memory');
const app = createApp({ store, mlClient, jwtSecret: 'test-secret', logRequests: false });
const valid = { produceType: 'tomato', temperature: 30, humidity: 85, storageDays: 4 };

async function registerAndLogin(email = 'ada@example.com') {
  const r = await request(app).post('/api/auth/register').send({ name: 'Ada Farmer', email, password: 'password123' });
  return r.body.token;
}

beforeEach(() => { store.reset(); mlClient.fail = false; mlClient.calls = 0; });

describe('Unit: input validation', () => {
  test('accepts valid input', () => {
    expect(validatePredictionInput(valid).errors).toEqual({});
  });
  test.each([
    [{ ...valid, produceType: 'banana' }, 'produceType'],
    [{ ...valid, temperature: 80 }, 'temperature'],
    [{ ...valid, humidity: -1 }, 'humidity'],
    [{ ...valid, humidity: '' }, 'humidity'],
    [{ ...valid, storageDays: 2.5 }, 'storageDays'],
    [{ ...valid, storageDays: 400 }, 'storageDays'],
  ])('rejects %o', (input, field) => {
    expect(validatePredictionInput(input).errors).toHaveProperty(field);
  });
});

describe('Unit: Mongoose schemas', () => {
  test('prediction schema enforces enums and ranges', async () => {
    const doc = new Prediction({ user: '507f1f77bcf86cd799439011', input: { produceType: 'banana', temperature: 99, humidity: 50, storageDays: 1 }, result: { riskLevel: 'Extreme' } });
    const err = await doc.validate().catch((e) => e);
    expect(Object.keys(err.errors)).toEqual(expect.arrayContaining(['input.produceType', 'input.temperature', 'result.riskLevel']));
  });
  test('user email is lower-cased', () => {
    expect(new User({ name: 'A', email: 'ADA@Example.com', passwordHash: 'h' }).email).toBe('ada@example.com');
  });
});

describe('Integration: authentication', () => {
  test('register, login and fetch profile', async () => {
    await registerAndLogin();
    const login = await request(app).post('/api/auth/login').send({ email: 'ADA@example.com', password: 'password123' });
    expect(login.status).toBe(200);
    const me = await request(app).get('/api/auth/me').set('Authorization', `Bearer ${login.body.token}`);
    expect(me.body.user.email).toBe('ada@example.com');
    expect(me.body.user.passwordHash).toBeUndefined();
  });
  test('rejects duplicate email, weak password, wrong password', async () => {
    await registerAndLogin();
    expect((await request(app).post('/api/auth/register').send({ name: 'Ada', email: 'ada@example.com', password: 'password123' })).status).toBe(409);
    expect((await request(app).post('/api/auth/register').send({ name: 'Bo', email: 'bo@example.com', password: 'short' })).status).toBe(400);
    expect((await request(app).post('/api/auth/login').send({ email: 'ada@example.com', password: 'wrongpass1' })).status).toBe(401);
  });
  test('protected routes need a valid token', async () => {
    expect((await request(app).get('/api/predictions')).status).toBe(401);
    expect((await request(app).get('/api/predictions').set('Authorization', 'Bearer nonsense')).status).toBe(401);
  });
});

describe('Integration: prediction workflow', () => {
  test('creates, stores and lists predictions with alert status', async () => {
    const token = await registerAndLogin();
    const auth = { Authorization: `Bearer ${token}` };
    const low = await request(app).post('/api/predictions').set(auth).send({ ...valid, batchName: 'Batch A' });
    expect(low.status).toBe(201);
    expect(low.body.prediction.alert.status).toBe('Safe');
    const high = await request(app).post('/api/predictions').set(auth).send({ ...valid, storageDays: 14 });
    expect(high.body.prediction.alert.status).toBe('Red Alert');

    const list = await request(app).get('/api/predictions').set(auth);
    expect(list.body.total).toBe(2);
    expect(list.body.items[0].result.riskLevel).toBe('High'); // newest first

    const summary = await request(app).get('/api/predictions/summary').set(auth);
    expect(summary.body.counts).toEqual({ Low: 1, Medium: 0, High: 1 });
    expect(summary.body.alerts).toHaveLength(1);

    const ack = await request(app).patch(`/api/predictions/${high.body.prediction.id}/acknowledge`).set(auth);
    expect(ack.body.prediction.alert.acknowledged).toBe(true);
    expect((await request(app).get('/api/predictions/summary').set(auth)).body.alerts).toHaveLength(0);
  });

  test('invalid input never reaches the ML service', async () => {
    const token = await registerAndLogin();
    const r = await request(app).post('/api/predictions').set('Authorization', `Bearer ${token}`).send({ ...valid, humidity: 140 });
    expect(r.status).toBe(400);
    expect(r.body.fields.humidity).toBeDefined();
    expect(mlClient.calls).toBe(0);
  });

  test('returns 502 when the ML service is down', async () => {
    const token = await registerAndLogin();
    mlClient.fail = true;
    const r = await request(app).post('/api/predictions').set('Authorization', `Bearer ${token}`).send(valid);
    expect(r.status).toBe(502);
  });

  test('users cannot see each other\'s history', async () => {
    const t1 = await registerAndLogin('a@example.com');
    const t2 = await registerAndLogin('b@example.com');
    const p = await request(app).post('/api/predictions').set('Authorization', `Bearer ${t1}`).send(valid);
    expect((await request(app).get('/api/predictions').set('Authorization', `Bearer ${t2}`)).body.total).toBe(0);
    expect((await request(app).get(`/api/predictions/${p.body.prediction.id}`).set('Authorization', `Bearer ${t2}`)).status).toBe(404);
  });
});
