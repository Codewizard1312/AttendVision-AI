FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8001
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY services/vision/requirements.txt services/vision/requirements-cv.txt ./
RUN pip install --no-cache-dir -r requirements-cv.txt
COPY services/vision ./services/vision
# Download commercially permissible ONNX models (MIT YuNet/SFace + Apache 2.0 MiniFASNetV2 w/ SHA-256 verification)
RUN mkdir -p /app/services/vision/models \
 && curl -fsSL -o /app/services/vision/models/face_detection_yunet_2023mar.onnx \
      "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx" \
 && curl -fsSL -o /app/services/vision/models/face_recognition_sface_2021dec.onnx \
      "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx" \
 && curl -fsSL -o /app/services/vision/models/MiniFASNetV2.onnx \
      "https://huggingface.co/garciafido/minifasnet-v2-anti-spoofing-onnx/resolve/main/minifasnet_v2.onnx" \
 && echo "d7b3cd9ba8a7ceb13baa8c4720902e27ca3112eff52f926c08804af6b6eecc7b  /app/services/vision/models/MiniFASNetV2.onnx" | sha256sum -c -
WORKDIR /app/services/vision
RUN useradd -m visionuser && chown -R visionuser:visionuser /app
USER visionuser
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://localhost:{os.getenv("PORT","8001")}/health')"
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001} --proxy-headers --forwarded-allow-ips='*'"]
