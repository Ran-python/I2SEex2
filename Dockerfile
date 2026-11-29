# ==============================================================================
# Production Dockerfile — ClassPulse FastAPI Backend (Render + Neon PostgreSQL)
# ==============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/tmp/Ultralytics

WORKDIR /app

# Install minimal OS runtime dependencies:
# - ffmpeg: MP4 lecture video audio extraction & silence-aware chunking
# - libpq5: PostgreSQL client library for psycopg / Neon DB
# - libgl1 & libglib2.0-0: Headless OpenCV / Ultralytics YOLOv8 runtime libs
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libpq5 \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt

# Install lightweight CPU-only PyTorch wheels first so Ultralytics YOLOv8
# does not pull multi-GB CUDA GPU packages on Render CPU instances.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install --no-cache-dir -r requirements.txt

COPY backend/ ./

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
