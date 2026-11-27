"""Build the Google Colab submission notebook from the project's source files.

Every application file is embedded as a %%writefile cell, so the notebook is
self-contained: running it top to bottom recreates the project, generates the
dataset, trains the model, runs the tests and launches the web app.
"""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
BASE = "/content/spoilage-risk-system"
nb = nbf.v4.new_notebook()
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))


def write_files(paths):
    for rel in paths:
        content = (ROOT / rel).read_text()
        code(f"%%writefile {BASE}/{rel}\n{content.rstrip()}\n")


md("""
# Machine Learning-Based Spoilage Risk Prediction System for Stored Agricultural Produce

**Elijah Osatufo Inetanbor (2023/B/SENG/0196)**
Department of Software Engineering, School of Computing, Miva Open University, Abuja
Supervisor: Dr. Deborah Olaniyan

This notebook contains the complete application described in Chapters Three and Four:

| Layer | Technology | Folder |
|---|---|---|
| Analytical layer | Python, scikit-learn Random Forest, FastAPI | `ml-service/` |
| Application layer (API gateway) | Node.js, Express.js, JWT authentication | `backend/` |
| Data layer | MongoDB (Mongoose); in-memory store for tests/demo | `backend/src/store` |
| Presentation layer | React.js (Vite), Tailwind CSS, Recharts | `frontend/` |

**How to run:** `Runtime -> Run all`. The notebook will

1. write every project file (Section 2),
2. generate the dataset (Section 3),
3. train, tune and evaluate the Random Forest model (Section 4),
4. run the automated tests (Section 5),
5. start a real MongoDB server, build the React frontend and launch the full web application with a clickable link,
   then run the MERN demonstration (Section 6),
6. run the performance test (Section 7),
7. re-run the computations and the validations on real data (Section 8).

Total run time on a standard Colab CPU runtime is roughly 15-20 minutes (model tuning and `npm install` take the longest).
""")

md("## 1. Environment setup")
code(f"""
import os, subprocess, sys
os.makedirs("{BASE}", exist_ok=True)
for d in ["ml-service/app", "ml-service/training", "ml-service/data", "ml-service/model", "ml-service/reports/figures",
          "ml-service/tests", "backend/src/routes", "backend/src/models", "backend/src/middleware", "backend/src/store",
          "backend/tests", "frontend/src/pages", "frontend/src/components", "frontend/public", "tools", "ml-service/external_validation"]:
    os.makedirs(os.path.join("{BASE}", d), exist_ok=True)
print("Python", sys.version.split()[0])
""")
code("""
# Python packages for the ML microservice
!pip -q install "scikit-learn>=1.5" "fastapi>=0.110" "uvicorn[standard]>=0.30" pandas numpy joblib matplotlib httpx pytest
""")
code("""
# Node.js 22 for the backend and frontend build (Vite needs Node >= 20.19)
import subprocess
def node_major():
    try:
        return int(subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip().lstrip("v").split(".")[0])
    except Exception:
        return 0
if node_major() < 22:
    !curl -fsSL https://deb.nodesource.com/setup_22.x | bash - > /dev/null 2>&1
    !apt-get install -y nodejs > /dev/null 2>&1
!node -v && npm -v
""")

md("""
## 2. Application source code

### 2.1 Machine learning microservice (`ml-service/`)

`features.py` is shared by training and the live API so the model always receives the same features.
`generate_dataset.py` documents the data sources and the spoilage model used to label records.
""")
write_files(["ml-service/requirements.txt", "ml-service/app/features.py", "ml-service/training/generate_dataset.py",
             "ml-service/training/train.py", "ml-service/app/main.py", "ml-service/tests/test_api.py"])

md("### 2.2 Backend API gateway (`backend/`)\n\nExpress.js server: JWT authentication, input validation, calls to the ML service, prediction history and early-warning alerts.")
write_files(["backend/package.json", "backend/src/models/index.js", "backend/src/store/index.js", "backend/src/middleware/auth.js",
             "backend/src/validate.js", "backend/src/mlClient.js", "backend/src/routes/auth.js", "backend/src/routes/predictions.js",
             "backend/src/app.js", "backend/src/server.js", "backend/tests/api.test.js", "backend/.env.example"])

md("### 2.3 Defence demonstration script (`tools/`)\n\nUsed in Section 6.1 to show MongoDB persistence, restart and ML-service failure handling.")
write_files(["tools/mern_demo.py"])

md("### 2.3 Frontend dashboard (`frontend/`)\n\nMobile-first React single-page application.")
write_files(["frontend/package.json", "frontend/vite.config.js", "frontend/index.html", "frontend/public/favicon.svg",
             "frontend/src/index.css", "frontend/src/main.jsx", "frontend/src/App.jsx", "frontend/src/api.js",
             "frontend/src/auth.jsx", "frontend/src/components/Layout.jsx", "frontend/src/components/RiskBadge.jsx",
             "frontend/src/pages/AuthPage.jsx", "frontend/src/pages/Predict.jsx", "frontend/src/pages/Dashboard.jsx",
             "frontend/src/pages/History.jsx"])

md("### 2.4 Deployment files\n\nSingle-container build used to host the system for presentation (Hugging Face Spaces / Render).")
write_files(["Dockerfile", "start.sh"])

md("""
## 3. Dataset generation

Labelled storage logs from Nigerian facilities are not publicly available, so the dataset is simulated from published
storage recommendations (FAO, 2004) and post-harvest physiology (Kader, 2002). See the docstring of
`generate_dataset.py` for every assumption. About 3% deliberately invalid records are injected to test the cleaning step.
""")
code(f"""
%cd {BASE}/ml-service
!python training/generate_dataset.py --n 5200 --seed 42
import pandas as pd
raw = pd.read_csv("data/spoilage_dataset_raw.csv")
display(raw.head(10))
display(raw.describe(include="all").T)
""")

md("## 4. Model training, tuning and evaluation\n\nCleaning -> feature engineering (HMI, temporal decay) -> 80/20 stratified split -> grid search with 5-fold cross-validation -> evaluation on the held-out test set -> comparison with baseline models.")
code(f"""
%cd {BASE}/ml-service
!python training/train.py
""")
code(f"""
import json, pandas as pd
from IPython.display import Image, display, Markdown
R = "{BASE}/ml-service/reports"
m = json.load(open(f"{{R}}/metrics.json"))
display(Markdown("**Data cleaning**"), pd.Series(m["cleaning"]).to_frame("records"))
display(Markdown("**Best hyperparameters** (grid search, 5-fold CV)"), pd.Series(m["grid_search"]["best_params"]).to_frame("value"))
display(Markdown("**Overall test-set performance**"), pd.Series(m["test_metrics"]).to_frame("score"))
display(Markdown("**Per-class performance**"), pd.DataFrame(m["per_class"]).T)
display(Markdown("**Model comparison**"), pd.read_csv(f"{{R}}/model_comparison.csv", index_col=0))
display(Markdown("**Accuracy by produce type**"), pd.Series(m["per_crop_accuracy"]).to_frame("accuracy"))
for f in ["class_distribution", "confusion_matrix", "feature_importance", "model_comparison"]:
    display(Image(f"{{R}}/figures/{{f}}.png", width=560))
""")

md("## 5. Automated testing\n\n### 5.1 ML microservice (unit + API tests)")
code(f"""
%cd {BASE}/ml-service
!python -m pytest -q tests
""")
md("### 5.2 Backend (unit + integration tests)")
code(f"""
%cd {BASE}/backend
!npm install --no-audit --no-fund --loglevel=error
!npm test 2>&1 | tail -n 40
""")

md("""
## 6. Launch the full web application

Builds the React app, starts the FastAPI model service and the Node.js API gateway (which also serves the website), then
prints a link. **Keep this notebook running while you use the link.**

Data is stored in a real **MongoDB** database. The first cell below downloads the MongoDB 8 server (from conda-forge)
and starts it inside the Colab runtime. To use MongoDB Atlas instead, paste your connection string into `MONGO_URI`.
""")
code(f"""
%cd {BASE}/frontend
!npm install --no-audit --no-fund --loglevel=error
!npm run build 2>&1 | tail -n 3
""")
code("""
# Install and start a local MongoDB server (about 100 MB, takes ~1 minute)
import os, subprocess, time, zipfile, tarfile, urllib.request, glob
MONGOD = "/content/mongodb/root/bin/mongod"
if not os.path.exists(MONGOD):
    subprocess.run("pip -q install zstandard pymongo", shell=True)
    import zstandard
    os.makedirs("/content/mongodb", exist_ok=True)
    urllib.request.urlretrieve("https://conda.anaconda.org/conda-forge/linux-64/mongodb-8.3.7-hc064ac0_0.conda", "/content/mongodb/m.conda")
    zipfile.ZipFile("/content/mongodb/m.conda").extractall("/content/mongodb")
    with open(glob.glob("/content/mongodb/pkg-*.tar.zst")[0], "rb") as fh, zstandard.ZstdDecompressor().stream_reader(fh) as r:
        tarfile.open(fileobj=r, mode="r|").extractall("/content/mongodb/root")
def start_mongo():
    os.makedirs("/content/mongo-data", exist_ok=True)
    subprocess.Popen([MONGOD, "--dbpath", "/content/mongo-data", "--bind_ip", "127.0.0.1", "--port", "27017"],
                     stdout=open("/content/mongod.log", "a"), stderr=subprocess.STDOUT)
    time.sleep(4)
def stop_mongo():
    subprocess.run("pkill -f 'mongodb/root/bin/mongod'", shell=True); time.sleep(3)
start_mongo()
print(subprocess.run([MONGOD, "--version"], capture_output=True, text=True).stdout.splitlines()[0])
print("MongoDB running:", "Waiting for connections" in open("/content/mongod.log").read())
""")
code(f"""
import os, subprocess, time, urllib.request, secrets
MONGO_URI = "mongodb://127.0.0.1:27017/spoilage_risk"   # local server started above
# MongoDB Atlas: add a Colab secret named MONGO_URI (key icon on the left) and it is used automatically.
try:
    from google.colab import userdata
    _atlas = userdata.get("MONGO_URI")
    if _atlas:
        if "<" in _atlas:
            raise ValueError("Replace <db_password> in the MONGO_URI secret with your database user's password")
        # Atlas strings usually have no database name (".../?retryWrites=..."): store data in "spoilage_risk"
        _base, _, _query = _atlas.partition("?")
        _host_part = _base.split("@")[-1]
        if "/" not in _host_part or _host_part.endswith("/"):
            _base = _base.rstrip("/") + "/spoilage_risk"
        MONGO_URI = _base + ("?" + _query if _query else "")
        print("Using MongoDB Atlas:", MONGO_URI.split("@")[-1].split("?")[0])
except ImportError:
    pass
except Exception as e:
    if isinstance(e, ValueError):
        raise
    print("No MONGO_URI secret found (or access not granted) - using the local MongoDB server.")
PORT = 7860

subprocess.run("pkill -f 'uvicorn app.main' ; pkill -f 'node src/server.js'", shell=True)
env = dict(os.environ, PORT=str(PORT), MONGO_URI=MONGO_URI or "memory", JWT_SECRET=secrets.token_hex(32),
           FRONTEND_DIST="{BASE}/frontend/dist", ML_SERVICE_URL="http://127.0.0.1:8000")
def start_ml():
    return subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd="{BASE}/ml-service",
                            stdout=open("/content/ml.log", "a"), stderr=subprocess.STDOUT)
def start_api():
    return subprocess.Popen(["node", "src/server.js"], cwd="{BASE}/backend", env=env,
                            stdout=open("/content/api.log", "a"), stderr=subprocess.STDOUT)
def wait_api(need_ml=True):
    for _ in range(120):
        try:
            st = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{{PORT}}/api/health").read())
            if st.get("mlService") == "ok" or not need_ml:
                return st
        except Exception:
            pass
        time.sleep(1)
import json
ml, api = start_ml(), start_api()
import json
status = {{}}
for _ in range(120):   # wait until the API is up AND the model is loaded
    try:
        status = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{{PORT}}/api/health").read())
        if status.get("mlService") == "ok":
            break
    except Exception:
        pass
    time.sleep(1)
print("Health check:", status)
if status.get("mlService") != "ok":
    print("The ML service did not start. Last lines of its log:")
    print(open("/content/ml.log").read()[-1500:])
try:
    from google.colab.output import eval_js
    url = eval_js(f"google.colab.kernel.proxyPort({{PORT}})")
    print("\\nOpen the application here:", url)
except ImportError:
    print(f"\\nOpen the application here: http://localhost:{{PORT}}")
""")
code("""
# Optional: show the application inside the notebook
try:
    from google.colab import output
    output.serve_kernel_port_as_iframe(PORT, height=820)
except ImportError:
    pass
""")

md("""
### 6.1 MERN demonstration (for the defence)

Each cell shows one point: (1) predictions stored in a real MongoDB database, (2) Express calling FastAPI, (3) data
still there after every service is restarted, (4) the model loaded once at start-up and reused, (5) what happens when the
ML service fails, and recovery.
""")
code("""
os.environ["API_URL"] = f"http://127.0.0.1:{PORT}/api"
os.environ["MONGO_URI"] = MONGO_URI
!python {BASE}/tools/mern_demo.py create
""".replace("{BASE}", BASE))
code("""
# Express -> FastAPI communication: each prediction is one POST /predict from the gateway to the ML service
print("FastAPI log (requests received from Express):")
!grep -a "POST /predict" /content/ml.log | tail -n 3
!curl -s -X POST http://127.0.0.1:8000/predict -H "Content-Type: application/json" -d '{"produce_type":"tomato","temperature":29.2,"humidity":70,"storage_days":6}'
""")
code("""
# Restart EVERYTHING (gateway, ML service and MongoDB itself), then read the predictions back
subprocess.run("pkill -f 'uvicorn app.main' ; pkill -f 'node src/server.js'", shell=True); stop_mongo()
print("All services stopped.")
start_mongo(); ml, api = start_ml(), start_api(); print("Restarted:", wait_api())
!python {BASE}/tools/mern_demo.py retrieve
""".replace("{BASE}", BASE))
code("""
# The model is loaded once when the ML service starts and reused for every request
!grep -a "Model loaded" /content/ml.log | tail -n 2
!curl -s http://127.0.0.1:8000/health
""")
code("""
# Simulate an ML service failure
ml.terminate(); ml.wait(); time.sleep(1)
!python {BASE}/tools/mern_demo.py failure
""".replace("{BASE}", BASE))
code("""
# Bring the ML service back: the gateway recovers without being restarted
ml = start_ml(); print(wait_api())
!python {BASE}/tools/mern_demo.py recover
""".replace("{BASE}", BASE))

md("## 7. Performance test\n\nSends 200 end-to-end prediction requests (API gateway -> FastAPI -> database) and checks them against the 2-second response requirement.")
code("""
import json, random, statistics, time, urllib.request
B = f"http://127.0.0.1:{PORT}/api"
def call(path, body=None, token=None):
    req = urllib.request.Request(B + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    return json.loads(urllib.request.urlopen(req).read() or "{}")
email = f"perf{random.randint(1000,9999)}@example.com"
token = call("/auth/register", {"name": "Performance Test", "email": email, "password": "perftest123"})["token"]
times = []
for _ in range(200):
    body = {"produceType": random.choice(["tomato", "pepper", "yam", "onion", "potato"]),
            "temperature": round(random.uniform(10, 40), 1), "humidity": round(random.uniform(40, 100), 1),
            "storageDays": random.randint(0, 60)}
    t = time.perf_counter(); call("/predictions", body, token); times.append((time.perf_counter() - t) * 1000)
times.sort()
print(f"Requests: {len(times)}  mean: {statistics.mean(times):.1f} ms  median: {times[99]:.1f} ms  "
      f"95th pct: {times[189]:.1f} ms  max: {times[-1]:.1f} ms  under 2 s: {sum(t < 2000 for t in times)}/200")
""")

md("""
## 8. Computations and validation (for examiners' questions)

Each cell re-runs one calculation reported in Chapter 4, so every number can be shown live.
""")
md("### 8.1 How each metric is computed from the confusion matrix (Tables 4.5 and 4.6)")
write_files(["tools/explain_metrics.py"])
code(f"!python {BASE}/tools/explain_metrics.py")
md("### 8.2 Random Forest against a tuned SVM on the same split (Table 4.7)")
write_files(["ml-service/training/compare_svm.py"])
code(f"%cd {BASE}/ml-service\n!python training/compare_svm.py")
md("""### 8.3 Validation on real published data: Uganda cold-storage dataset (Section 4.5.1, Table 4.8)

Mugisha, S. (2025). Mendeley Data, DOI 10.17632/czz68d9fwj.1 (CC BY 4.0). Takes about 3-5 minutes.""")
write_files(["ml-service/external_validation/uganda_mugisha_2025.csv", "ml-service/external_validation/run_uganda.py"])
code(f"!python {BASE}/ml-service/external_validation/run_uganda.py")
md("### 8.4 Consistency check against a Nigerian storage experiment (Section 4.5.2, Table 4.9)")
write_files(["ml-service/external_validation/ifpri_check.py"])
code(f"!python {BASE}/ml-service/external_validation/ifpri_check.py")

md("""
## 9. Download the project

Creates `spoilage-risk-system.zip` containing all source code, the dataset, the trained model and the evaluation reports.
""")
code(f"""
%cd /content
!cd /content && zip -qr spoilage-risk-system.zip spoilage-risk-system -x "*/node_modules/*" "*/__pycache__/*"
try:
    from google.colab import files
    files.download("/content/spoilage-risk-system.zip")
except ImportError:
    print("Zip created at /content/spoilage-risk-system.zip")
""")

md("""
## References

- Kader, A. A. (Ed.). (2002). *Postharvest technology of horticultural crops* (3rd ed.). University of California, Agriculture and Natural Resources, Publication 3311.
- López Camelo, A. F. (2004). *Manual for the preparation and sale of fruits and vegetables: From field to market* (FAO Agricultural Services Bulletin 151). Food and Agriculture Organization of the United Nations.
- Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research, 12*, 2825-2830.
""")

nb["cells"] = cells
nb["metadata"] = {"colab": {"provenance": [], "toc_visible": True}, "kernelspec": {"name": "python3", "display_name": "Python 3"},
                  "language_info": {"name": "python"}}
out = ROOT / "Spoilage_Risk_Prediction_System.ipynb"
nbf.write(nb, out)
print("Wrote", out, len(cells), "cells")
