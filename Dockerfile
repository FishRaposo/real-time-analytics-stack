# Stage 1: Base
FROM python:3.10-slim AS base
WORKDIR /app

# Stage 2: Install dependencies
FROM base AS deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 3: App
FROM deps AS app
COPY services/api/src/ ./services/api/src/
COPY shared-core/ /shared-core/
RUN pip install -e /shared-core

EXPOSE 8000
CMD ["uvicorn", "services.api.src.main:app", "--host", "0.0.0.0", "--port", "8000"]
