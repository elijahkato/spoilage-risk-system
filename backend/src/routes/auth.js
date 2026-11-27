const express = require('express');
const bcrypt = require('bcryptjs');
const { signToken, requireAuth } = require('../middleware/auth');
const { validateRegister } = require('../validate');

const publicUser = (u) => ({ id: u.id, name: u.name, email: u.email, organisation: u.organisation });

module.exports = function authRoutes({ store, jwtSecret }) {
  const router = express.Router();

  router.post('/register', async (req, res, next) => {
    try {
      const errors = validateRegister(req.body);
      if (Object.keys(errors).length) return res.status(400).json({ error: 'Validation failed', fields: errors });
      const { name, email, password, organisation } = req.body;
      if (await store.findUserByEmail(email)) return res.status(409).json({ error: 'An account with this email already exists' });
      const passwordHash = await bcrypt.hash(password, 10);
      const user = await store.createUser({ name: name.trim(), email, passwordHash, organisation });
      res.status(201).json({ token: signToken(user, jwtSecret), user: publicUser(user) });
    } catch (err) {
      if (err.code === 11000) {
        const field = Object.keys(err.keyPattern || err.keyValue || {})[0];
        if (!field || field === 'email') return res.status(409).json({ error: 'An account with this email already exists' });
        // A unique index the app does not define (e.g. left over from another project in the same database).
        console.error(`Register failed: duplicate key on unexpected unique index "${field}":`, err.message);
        return res.status(500).json({ error: `Could not create account: the database has an unexpected unique index on "${field}".` });
      }
      next(err);
    }
  });

  router.post('/login', async (req, res, next) => {
    try {
      const { email, password } = req.body || {};
      if (!email || !password) return res.status(400).json({ error: 'Email and password are required' });
      const user = await store.findUserByEmail(String(email));
      if (!user || !(await bcrypt.compare(String(password), user.passwordHash)))
        return res.status(401).json({ error: 'Incorrect email or password' });
      res.json({ token: signToken(user, jwtSecret), user: publicUser(user) });
    } catch (err) {
      next(err);
    }
  });

  router.get('/me', requireAuth(jwtSecret), async (req, res, next) => {
    try {
      const user = await store.findUserById(req.userId);
      if (!user) return res.status(404).json({ error: 'User not found' });
      res.json({ user: publicUser(user) });
    } catch (err) {
      next(err);
    }
  });

  return router;
};
