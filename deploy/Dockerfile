FROM node:22-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 \
    NUMBA_CACHE_DIR=/tmp/numba MPLCONFIGDIR=/tmp/matplotlib \
    FRONTEND_DIR=/app/frontend/dist ARTIFACTS_DIR=/app/deploy/release
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY ml/ ml/
COPY alembic.ini ./
COPY deploy/release/ deploy/release/
COPY deploy/start.sh deploy/start.sh
COPY --from=frontend /frontend/dist/ frontend/dist/
USER 10001:10001
EXPOSE 8080
CMD ["sh", "deploy/start.sh"]
