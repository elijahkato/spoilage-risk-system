// Data-access layer. Routes talk to this interface only, so the database can
// be swapped: MongoDB (via Mongoose) in production, an in-memory store for
// automated tests and offline demos (set MONGO_URI=memory).
const crypto = require('crypto');

function toPlain(doc) {
  if (!doc) return null;
  const o = typeof doc.toObject === 'function' ? doc.toObject({ flattenMaps: true }) : { ...doc };
  o.id = String(o._id);
  delete o._id;
  delete o.__v;
  return o;
}

function mongoStore() {
  const mongoose = require('mongoose');
  const { User, Prediction } = require('../models');
  return {
    kind: 'mongodb',
    async connect(uri) {
      await mongoose.connect(uri);
    },
    async disconnect() {
      await mongoose.disconnect();
    },
    async createUser(data) {
      return toPlain(await User.create(data));
    },
    async findUserByEmail(email) {
      return toPlain(await User.findOne({ email: email.toLowerCase() }));
    },
    async findUserById(id) {
      if (!mongoose.isValidObjectId(id)) return null;
      return toPlain(await User.findById(id));
    },
    async createPrediction(data) {
      return toPlain(await Prediction.create(data));
    },
    async listPredictions(userId, { limit = 50, skip = 0, produceType, riskLevel } = {}) {
      const q = { user: userId };
      if (produceType) q['input.produceType'] = produceType;
      if (riskLevel) q['result.riskLevel'] = riskLevel;
      const [items, total] = await Promise.all([
        Prediction.find(q).sort({ createdAt: -1 }).skip(skip).limit(limit),
        Prediction.countDocuments(q),
      ]);
      return { items: items.map(toPlain), total };
    },
    async getPrediction(userId, id) {
      if (!mongoose.isValidObjectId(id)) return null;
      return toPlain(await Prediction.findOne({ _id: id, user: userId }));
    },
    async updatePrediction(userId, id, patch) {
      if (!mongoose.isValidObjectId(id)) return null;
      return toPlain(await Prediction.findOneAndUpdate({ _id: id, user: userId }, { $set: patch }, { new: true }));
    },
    async deletePrediction(userId, id) {
      if (!mongoose.isValidObjectId(id)) return false;
      const r = await Prediction.deleteOne({ _id: id, user: userId });
      return r.deletedCount === 1;
    },
  };
}

function memoryStore() {
  let users = [];
  let predictions = [];
  const id = () => crypto.randomBytes(12).toString('hex');
  const clone = (o) => (o ? structuredClone(o) : null);
  return {
    kind: 'memory',
    async connect() {},
    async disconnect() {},
    reset() {
      users = [];
      predictions = [];
    },
    async createUser(data) {
      if (users.some((u) => u.email === data.email.toLowerCase())) {
        const e = new Error('duplicate');
        e.code = 11000;
        throw e;
      }
      const now = new Date();
      const u = { ...data, email: data.email.toLowerCase(), id: id(), createdAt: now, updatedAt: now };
      users.push(u);
      return clone(u);
    },
    async findUserByEmail(email) {
      return clone(users.find((u) => u.email === email.toLowerCase()));
    },
    async findUserById(uid) {
      return clone(users.find((u) => u.id === uid));
    },
    async createPrediction(data) {
      const now = new Date();
      const p = { ...data, user: String(data.user), id: id(), createdAt: now, updatedAt: now };
      predictions.push(p);
      return clone(p);
    },
    async listPredictions(userId, { limit = 50, skip = 0, produceType, riskLevel } = {}) {
      let list = predictions.filter((p) => p.user === String(userId));
      if (produceType) list = list.filter((p) => p.input.produceType === produceType);
      if (riskLevel) list = list.filter((p) => p.result.riskLevel === riskLevel);
      list = list.sort((a, b) => b.createdAt - a.createdAt);
      return { items: list.slice(skip, skip + limit).map(clone), total: list.length };
    },
    async getPrediction(userId, pid) {
      return clone(predictions.find((p) => p.id === pid && p.user === String(userId)));
    },
    async updatePrediction(userId, pid, patch) {
      const p = predictions.find((x) => x.id === pid && x.user === String(userId));
      if (!p) return null;
      for (const [k, v] of Object.entries(patch)) {
        const parts = k.split('.');
        let o = p;
        while (parts.length > 1) o = o[parts.shift()];
        o[parts[0]] = v;
      }
      p.updatedAt = new Date();
      return clone(p);
    },
    async deletePrediction(userId, pid) {
      const n = predictions.length;
      predictions = predictions.filter((p) => !(p.id === pid && p.user === String(userId)));
      return predictions.length < n;
    },
  };
}

function createStore(uri) {
  return uri === 'memory' ? memoryStore() : mongoStore();
}

module.exports = { createStore };
