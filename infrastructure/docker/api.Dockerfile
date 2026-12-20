FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
COPY services/api/requirements.txt services/api/requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt
COPY services/api ./services/api
COPY database ./database
COPY alembic.ini ./alembic.ini
WORKDIR /app/services/api
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://localhost:{os.getenv("PORT","8000")}/api/v1/health')"
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
