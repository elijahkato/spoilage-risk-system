# Single-container build for presentation hosting (Hugging Face Spaces, Render, etc.)
# Stage 1: build the React frontend
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python (ML service) + Node (API gateway) in one image
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
 && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY ml-service/requirements.txt ml-service/requirements.txt
RUN pip install --no-cache-dir -r ml-service/requirements.txt
COPY ml-service/app ml-service/app
COPY ml-service/model ml-service/model
COPY ml-service/reports/metrics.json ml-service/reports/metrics.json
COPY backend/package*.json backend/
RUN cd backend && npm ci --omit=dev
COPY backend/src backend/src
COPY --from=web /web/dist frontend/dist
COPY start.sh .
RUN chmod +x start.sh && useradd -m -u 1000 user && chown -R user /app
USER user
# Hugging Face Spaces expects port 7860; other hosts set $PORT themselves.
ENV PORT=7860 FRONTEND_DIST=/app/frontend/dist ML_SERVICE_URL=http://127.0.0.1:8000
EXPOSE 7860
CMD ["./start.sh"]
