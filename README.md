# Spoilage Risk Prediction System

Machine Learning-Based Spoilage Risk Prediction System for Stored Agricultural Produce
Elijah Osatufo Inetanbor (2023/B/SENG/0196), BSc Software Engineering, Miva Open University

A web application that estimates the spoilage risk (Low / Medium / High) of a stored batch of tomato, pepper, yam,
onion or Irish potato from its storage temperature, relative humidity and days in storage.

```
React (Vite) ──► Node.js / Express API gateway ──► FastAPI + Random Forest
   frontend/        backend/  (JWT, validation,      ml-service/
                    history, alerts)
                          │
                          ▼
                       MongoDB
```

## Project layout

| Folder | What it contains |
|---|---|
| `ml-service/training/` | `generate_dataset.py` (literature-based dataset), `train.py` (cleaning, features, grid search, evaluation) |
| `ml-service/app/` | FastAPI microservice (`/predict`, `/health`) and shared feature code |
| `ml-service/reports/` | `metrics.json`, model comparison, grid-search results, figures, performance test |
| `backend/` | Express API: auth, predictions, history, alerts; Mongoose models; Jest tests |
| `frontend/` | React dashboard: login/register, new check, dashboard with alerts, history with CSV export |
| `Spoilage_Risk_Prediction_System.ipynb` | Google Colab notebook that recreates and runs everything |
| `Dockerfile`, `start.sh` | Single-container build for hosting |

## Option A: Google Colab (submission)

Upload `Spoilage_Risk_Prediction_System.ipynb` to Colab and choose **Runtime → Run all**. Section 6 prints a link to
the running web app (works while the notebook is running).

## Option B: run on a laptop

Needs Python 3.10+ and Node.js 20.19+ (or 22).

```bash
# 1. ML service (terminal 1)
cd ml-service
pip install -r requirements.txt
python training/generate_dataset.py      # creates data/spoilage_dataset_raw.csv
python training/train.py                 # trains model, writes reports/
uvicorn app.main:app --port 8000

# 2. Backend (terminal 2)
cd backend
cp .env.example .env                     # set JWT_SECRET; MONGO_URI=memory works without MongoDB
npm install
npm start                                # http://localhost:5000

# 3. Frontend (terminal 3)
cd frontend
npm install
npm run dev                              # http://localhost:5173
```

Tests: `cd ml-service && pytest -q tests` and `cd backend && npm test`.

## Option C: host online for the presentation (Hugging Face Spaces, free)

1. **MongoDB Atlas** (free M0 cluster): create a cluster → *Database Access*: add a user and password →
   *Network Access*: allow `0.0.0.0/0` → *Connect → Drivers*: copy the `mongodb+srv://…` string and add the database
   name, e.g. `…mongodb.net/spoilage_risk?retryWrites=true&w=majority`.
2. **Hugging Face**: New Space → SDK **Docker** → Blank → Public.
3. Upload the project files (everything except `node_modules`, `frontend/dist`, `ml-service/data`) to the Space,
   including `Dockerfile` and `start.sh`. Add this header at the top of the Space's `README.md`:
   ```
   ---
   title: Spoilage Risk Prediction System
   sdk: docker
   app_port: 7860
   ---
   ```
4. Space **Settings → Variables and secrets**: add secrets `MONGO_URI` (from step 1) and `JWT_SECRET` (any long
   random string).
5. The Space builds (about 5 minutes) and the app appears at `https://<username>-<space-name>.hf.space`.

Open the link a few minutes before presenting so the Space is awake. Without `MONGO_URI` the app still works but
keeps data in memory only.

The same `Dockerfile` also works on Render (set the port to 7860 or let Render inject `PORT`).

## Data sources

- López Camelo, A. F. (2004). *Manual for the preparation and sale of fruits and vegetables: From field to market*
  (FAO Agricultural Services Bulletin 151). FAO.
- Kader, A. A. (Ed.). (2002). *Postharvest technology of horticultural crops* (3rd ed.). University of California ANR
  Publication 3311.

The dataset is synthetic: records are simulated from these published storage conditions. See the docstring in
`ml-service/training/generate_dataset.py` for every modelling assumption.

## Deploying on Vercel (free Hobby plan)

The whole system runs as one Vercel project:

| Part | Where it runs on Vercel |
|---|---|
| React frontend | Static site built from `frontend/` |
| Express API gateway | Node function `api/index.js` (all `/api/*` routes) |
| FastAPI ML service | Python function `api/ml.py` (`/api/ml/predict`, `/api/ml/health`) |
| Database | MongoDB Atlas (free M0 cluster) |

1. In MongoDB Atlas, open **Network Access** and allow `0.0.0.0/0` (Vercel has no fixed IP addresses).
2. In Vercel, **Add New → Project**, import this GitHub repository, keep the root directory as the repository root.
3. Add these **Environment Variables**, then **Deploy**:
   - `MONGO_URI`: the Atlas connection string, with the database name, e.g. `mongodb+srv://user:password@cluster0.xxxx.mongodb.net/spoilage_risk`
   - `JWT_SECRET`: any long random string
   - `ML_SERVICE_KEY`: any long random string (Express sends it; FastAPI checks it)
4. Open `https://<your-project>.vercel.app/api/health`: it should show `"database":"mongodb","mlService":"ok"`.

The first request after a quiet period can take a few seconds while Vercel starts the Python function and loads the model; after that predictions are fast.
