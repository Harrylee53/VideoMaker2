FROM node:20-alpine AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/public ./public
COPY frontend/src ./src
RUN npm run build

FROM python:3.10.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    API_HOST=0.0.0.0 \
    API_PORT=8000 \
    VIDEOMAKER2_FRONTEND_DIR=/app/frontend/build

RUN apt-get update \
    && apt-get install --yes --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY config ./config
COPY reddit ./reddit
COPY TTS ./TTS
COPY uploads ./uploads
COPY utils ./utils
COPY main.py launcher.py compilations_generator.py piper_tts.py piper_voice_manager.py ./
COPY --from=frontend-build /frontend/build ./frontend/build

EXPOSE 8000
CMD ["python", "-m", "backend.main"]
