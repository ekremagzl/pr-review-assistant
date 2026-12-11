# PR inceleme botu: FastAPI + web paneli tek imajda.
# Model (Ollama) ve veritabanı ayrı konteynerlerde çalışır (docker-compose.yml).

# 1. aşama: paneli derle (React + Vite). Sonuçta yalnızca panel/dist kalır, Node imaja girmez.
FROM node:22-alpine AS panel
WORKDIR /panel
COPY panel/package.json panel/package-lock.json ./
# --ignore-scripts: paketlerin kurulum betikleri çalıştırılmaz (README'deki yerel kurulumla aynı)
RUN npm ci --ignore-scripts
COPY panel/ ./
RUN npm run build

# 2. aşama: bot
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore
WORKDIR /app

# Bağımlılıklar koddan önce: kod değişince bu katman önbellekten gelir, yeniden kurulmaz
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app/ app/
COPY --from=panel /panel/dist panel/dist

# root olarak çalışmasın
RUN useradd --create-home --uid 10001 bot
USER bot

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
