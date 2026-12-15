# GramPool: build the screens with Node, then serve them with the API from one small Python image (one port).
#   docker build -t grampool .
#   docker run -p 8000:8000 -e SECRET_KEY=change-me -e GRAMPOOL_ADMIN_PHONES=9876543210 -e SESSION_COOKIE_SECURE=0 grampool
# (SESSION_COOKIE_SECURE=0 only for plain http on your own computer; hosting with HTTPS keeps the default.)
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production FRONTEND_DIST=/app/frontend/dist
WORKDIR /app/backend
COPY backend/requirements.txt backend/requirements.lock ./
# exact versions the tests passed with (requirements.lock), audited with pip-audit
RUN pip install -r requirements.lock
COPY backend/app ./app
COPY --from=web /web/dist /app/frontend/dist
RUN useradd --create-home --uid 10001 grampool && chown -R grampool /app
USER grampool
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"8000\")}/api/health', timeout=4)"
# --proxy-headers: behind Render, Railway or nginx the real client address and https are used (rate limits, HSTS)
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
