// Mongoose schemas for the data layer (Chapter 3.9).
const mongoose = require('mongoose');

const userSchema = new mongoose.Schema(
  {
    name: { type: String, required: true, trim: true, maxlength: 80 },
    email: { type: String, required: true, unique: true, lowercase: true, trim: true },
    passwordHash: { type: String, required: true },
    organisation: { type: String, trim: true, maxlength: 120 },
  },
  { timestamps: true }
);

const predictionSchema = new mongoose.Schema(
  {
    user: { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true, index: true },
    batchName: { type: String, trim: true, maxlength: 80 },
    location: { type: String, trim: true, maxlength: 120 },
    input: {
      produceType: { type: String, enum: ['tomato', 'pepper', 'yam', 'onion', 'potato'], required: true },
      temperature: { type: Number, min: -5, max: 50, required: true },
      humidity: { type: Number, min: 0, max: 100, required: true },
      storageDays: { type: Number, min: 0, max: 365, required: true },
    },
    result: {
      riskLevel: { type: String, enum: ['Low', 'Medium', 'High'], required: true },
      confidence: Number,
      timeRuleApplied: { type: Boolean, default: false },
      probabilities: { type: Map, of: Number },
      hmi: Number,
      temporalDecay: Number,
      advice: String,
      modelVersion: String,
    },
    alert: {
      status: { type: String, enum: ['Safe', 'Warning', 'Red Alert'] },
      acknowledged: { type: Boolean, default: false },
    },
    responseMs: Number,
  },
  { timestamps: true }
);

const User = mongoose.models.User || mongoose.model('User', userSchema);
const Prediction = mongoose.models.Prediction || mongoose.model('Prediction', predictionSchema);

module.exports = { User, Prediction };
