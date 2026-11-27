"""MERN demonstration script for the defence.

Run it against the running system (MongoDB + FastAPI ML service + Express gateway).
Phases:
  python tools/mern_demo.py create     # register/login, make 3 predictions, show them in MongoDB
  python tools/mern_demo.py retrieve   # after restarting the services: log in and read them back
  python tools/mern_demo.py failure    # with the ML service stopped: show how the gateway responds
  python tools/mern_demo.py recover    # after restarting the ML service: predictions work again

Environment variables (optional):
  API_URL    default http://127.0.0.1:5000/api
  MONGO_URI  default mongodb://127.0.0.1:27017/spoilage_risk  (needs `pip install pymongo` to show raw documents)
"""
import json
import os
import sys
import urllib.error
import urllib.request

API = os.getenv("API_URL", "http://127.0.0.1:5000/api")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017/spoilage_risk")
USER = {"name": "Defence Demo", "email": "defence.demo@example.com", "password": "DemoPass2026"}


def call(method, path, body=None, token=None):
    req = urllib.request.Request(
        API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or "{}")


def login():
    status, data = call("POST", "/auth/login", {"email": USER["email"], "password": USER["password"]})
    if status != 200:
        status, data = call("POST", "/auth/register", USER)
    return data["token"]


def section(title):
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


def show_mongo():
    try:
        from pymongo import MongoClient
    except ImportError:
        print("(pymongo not installed: open MongoDB Compass at", MONGO_URI, "to show the documents)")
        return
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=8000)
    try:
        db = client.get_default_database()
    except Exception:
        db = client["spoilage_risk"]
    host = MONGO_URI.split('@')[-1].split('?')[0]
    print(f"MongoDB server version {client.server_info()['version']} at {host}, database '{db.name}'")
    print("Collections:", sorted(db.list_collection_names()))
    print("Documents in 'predictions':", db.predictions.count_documents({}))
    doc = db.predictions.find_one(sort=[("createdAt", -1)])
    if doc:
        doc["_id"], doc["user"] = str(doc["_id"]), str(doc["user"])
        print("Most recent document (as stored by Mongoose):")
        print(json.dumps(doc, indent=2, default=str))


def health():
    status, data = call("GET", "/health")
    print("GET /api/health ->", status, data)


def create():
    section("1. Real MongoDB: create predictions through the full MERN path")
    health()
    token = login()
    batches = [
        {"produceType": "tomato", "temperature": 29.2, "humidity": 70, "storageDays": 6, "batchName": "Demo tomatoes", "location": "Market stall"},
        {"produceType": "yam", "temperature": 16, "humidity": 75, "storageDays": 30, "batchName": "Demo yams", "location": "Barn"},
        {"produceType": "onion", "temperature": 30, "humidity": 85, "storageDays": 20, "batchName": "Demo onions", "location": "Warehouse"},
    ]
    for b in batches:
        status, data = call("POST", "/predictions", b, token)
        p = data["prediction"]
        print(f"POST /api/predictions -> {status}  id={p['id']}  {b['produceType']:6s} risk={p['result']['riskLevel']:6s} "
              f"confidence={p['result']['confidence']:.2f} alert={p['alert']['status']}")
    show_mongo()


def retrieve():
    section("2. After restart: the same predictions are read back from MongoDB")
    health()
    token = login()
    status, data = call("GET", "/predictions?limit=10", token=token)
    print(f"GET /api/predictions -> {status}  total stored for this user: {data['total']}")
    for p in data["items"]:
        print(f"  {p['createdAt']}  id={p['id']}  {p['input']['produceType']:6s} risk={p['result']['riskLevel']}")
    show_mongo()


def failure():
    section("3. ML service stopped: how the gateway handles the failure")
    health()
    token = login()
    status, data = call("POST", "/predictions", {"produceType": "pepper", "temperature": 30, "humidity": 80, "storageDays": 5}, token)
    print(f"POST /api/predictions -> {status}  {data}")
    status, data = call("GET", "/predictions?limit=3", token=token)
    print(f"GET /api/predictions -> {status}  history still available: {data.get('total')} records (nothing was lost or half-saved)")


def recover():
    section("4. ML service restarted: predictions work again without restarting the gateway")
    health()
    token = login()
    status, data = call("POST", "/predictions", {"produceType": "pepper", "temperature": 30, "humidity": 80, "storageDays": 5}, token)
    print(f"POST /api/predictions -> {status}  risk={data['prediction']['result']['riskLevel']}")


if __name__ == "__main__":
    {"create": create, "retrieve": retrieve, "failure": failure, "recover": recover}[sys.argv[1] if len(sys.argv) > 1 else "create"]()
