FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_API_BASE_URL=/
RUN npm run build

FROM python:3.12-slim AS application
WORKDIR /app/backend
COPY backend/requirements.lock.txt ./requirements.lock.txt
RUN python -m pip install --no-cache-dir -r requirements.lock.txt
COPY backend/app/ ./app/
COPY --from=frontend-build /app/frontend/dist/ /app/frontend/dist/
ENV SCREENIQ_WEB_DIST=/app/frontend/dist \
    SCREENIQ_DATABASE_URL=sqlite:////data/screeniq.db
RUN mkdir -p /data
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
