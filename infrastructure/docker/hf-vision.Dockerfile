# Hugging Face Spaces (Free CPU Basic: 2 vCPU / 16 GB RAM) Dockerfile for AttendVision AI Vision Service
# Set Space secret: VISION_INTERNAL_API_KEY (never hardcode!)
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=7860
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY services/vision/requirements.txt services/vision/requirements-cv.txt ./
RUN pip install --no-cache-dir -r requirements-cv.txt
COPY services/vision ./services/vision
RUN mkdir -p /app/services/vision/models \
 && curl -fsSL -o /app/services/vision/models/face_detection_yunet_2023mar.onnx \
      "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx" \
 && curl -fsSL -o /app/services/vision/models/face_recognition_sface_2021dec.onnx \
      "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx" \
 && curl -fsSL -o /app/services/vision/models/MiniFASNetV2.onnx \
      "https://huggingface.co/garciafido/minifasnet-v2-anti-spoofing-onnx/resolve/main/minifasnet_v2.onnx" \
 && echo "d7b3cd9ba8a7ceb13baa8c4720902e27ca3112eff52f926c08804af6b6eecc7b  /app/services/vision/models/MiniFASNetV2.onnx" | sha256sum -c -
RUN useradd -m -u 1000 user && chown -R user:user /app
USER user
WORKDIR /app/services/vision
EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --proxy-headers --forwarded-allow-ips='*'"]
