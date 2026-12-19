FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY services/vision/requirements.txt services/vision/requirements-cv.txt ./
RUN pip install --no-cache-dir -r requirements-cv.txt
COPY services/vision ./services/vision
WORKDIR /app/services/vision
RUN useradd -m visionuser && chown -R visionuser:visionuser /app
USER visionuser
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
