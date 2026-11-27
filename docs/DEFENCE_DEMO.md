# MERN demonstration for the defence

Covers the five points requested by the supervisor. Evidence from a recorded run is in `docs/MERN_DEMO_LOG.txt`.

## Option A: Google Colab (no installation)

Run the notebook top to bottom. Section 6 now installs and starts a real MongoDB 8 server inside Colab and points the
application at it (`MONGO_URI = "mongodb://127.0.0.1:27017/spoilage_risk"`). Section 6.1 has one cell per point below.

## Option B: your laptop

1. Install MongoDB Community Server (and MongoDB Compass to show the documents visually), or run
   `docker run -d -p 27017:27017 --name mongo mongo:8`.
2. Terminal 1, ML service: `cd ml-service && python -m uvicorn app.main:app --port 8000`
3. Terminal 2, gateway: `cd backend && cp .env.example .env` (set `JWT_SECRET`, keep `MONGO_URI=mongodb://127.0.0.1:27017/spoilage_risk`), then `npm start`
4. Terminal 3, website: `cd frontend && npm run dev` and open http://localhost:5173
5. Terminal 4, demo script: `pip install pymongo` then the commands below.

## The five points

| # | Supervisor asked | What to do | What to point at |
|---|---|---|---|
| 1 | Use an actual MongoDB database | `python tools/mern_demo.py create` (or make predictions in the website) | `/api/health` reports `"database": "mongodb"`; open Compass, database `spoilage_risk`, collections `users` and `predictions` |
| 2 | Explain Express to FastAPI communication | Show `backend/src/mlClient.js` and `backend/src/routes/predictions.js`, and the FastAPI terminal | Gateway validates input, sends `POST /predict` (JSON, snake_case, optional `X-Service-Key`, 10 s timeout); FastAPI returns risk, confidence, probabilities, advice; gateway saves to MongoDB and returns to React |
| 3 | Persisted and retrieved after restart | Stop all terminals (and MongoDB), start them again, `python tools/mern_demo.py retrieve` | Same record IDs and count as before the restart |
| 4 | How the model is loaded and reused | Show `lifespan()` in `ml-service/app/main.py`; the start-up line `Model loaded once from spoilage_rf.joblib in ... ms`; `GET http://127.0.0.1:8000/health` | Loaded once (~0.8 s) at start-up into memory; every request only runs inference (~30 ms) |
| 5 | ML service failure | Stop the ML terminal (Ctrl+C), `python tools/mern_demo.py failure`; restart it, `python tools/mern_demo.py recover` | Health shows `mlService: unreachable`; prediction returns HTTP 502 with a friendly message shown in the website; nothing is saved; history still loads; recovery needs no gateway restart |

## Talking points

- **Request flow:** React -> `POST /api/predictions` (JWT) -> Express validates -> `POST /predict` to FastAPI -> Random Forest
  (+ time-consistency rule) -> JSON back -> Express saves the document with Mongoose -> 201 response with the saved record.
- **Why the database is only touched by Express:** one owner of the data, the ML service stays stateless and can be
  restarted or replaced without affecting stored records.
- **Failure handling:** the ML call is wrapped in try/catch with a 10-second timeout; on failure the gateway returns 502
  and does not write a half-finished record; the health endpoint reports the ML service separately from the database.
- **Honest limitation:** there is no automatic retry or queue; a failed prediction must be re-submitted by the user.
