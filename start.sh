#!/bin/sh
# Starts the FastAPI ML service in the background, waits until the model is
# loaded, then starts the Node API gateway (which also serves the React app).
set -e
: "${MONGO_URI:=memory}"
: "${JWT_SECRET:=please-set-a-JWT_SECRET}"
export MONGO_URI JWT_SECRET
cd /app/ml-service 2>/dev/null || cd "$(dirname "$0")/ml-service"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
for i in $(seq 1 60); do
  if python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')" 2>/dev/null; then break; fi
  sleep 1
done
cd ../backend
exec node src/server.js
