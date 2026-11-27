// Input validation (Chapter 3.11): reject biologically or operationally
// implausible values before they reach the ML service.
const PRODUCE_TYPES = ['tomato', 'pepper', 'yam', 'onion', 'potato'];
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);

function validatePredictionInput(body = {}) {
  const errors = {};
  const produceType = String(body.produceType || '').toLowerCase();
  const temperature = Number(body.temperature);
  const humidity = Number(body.humidity);
  const storageDays = Number(body.storageDays);

  if (!PRODUCE_TYPES.includes(produceType)) errors.produceType = `Must be one of: ${PRODUCE_TYPES.join(', ')}`;
  if (body.temperature === '' || body.temperature == null || !isNum(temperature) || temperature < -5 || temperature > 50)
    errors.temperature = 'Temperature must be between -5 and 50 °C';
  if (body.humidity === '' || body.humidity == null || !isNum(humidity) || humidity < 0 || humidity > 100)
    errors.humidity = 'Relative humidity must be between 0 and 100 %';
  if (body.storageDays === '' || body.storageDays == null || !Number.isInteger(storageDays) || storageDays < 0 || storageDays > 365)
    errors.storageDays = 'Storage duration must be a whole number of days between 0 and 365';
  if (body.batchName && String(body.batchName).length > 80) errors.batchName = 'Batch name is too long (max 80)';
  if (body.location && String(body.location).length > 120) errors.location = 'Location is too long (max 120)';

  return {
    errors,
    value: {
      produceType,
      temperature,
      humidity,
      storageDays,
      batchName: body.batchName ? String(body.batchName).trim() : undefined,
      location: body.location ? String(body.location).trim() : undefined,
    },
  };
}

function validateRegister(body = {}) {
  const errors = {};
  if (!body.name || String(body.name).trim().length < 2) errors.name = 'Name is required';
  if (!EMAIL_RE.test(String(body.email || ''))) errors.email = 'A valid email is required';
  if (!body.password || String(body.password).length < 8) errors.password = 'Password must be at least 8 characters';
  return errors;
}

module.exports = { validatePredictionInput, validateRegister, PRODUCE_TYPES };
