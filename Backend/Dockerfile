FROM python:3.12-slim

WORKDIR /app

# build-essential + libjpeg/zlib: fallback caso o pip precise compilar
# alguma dependência (ex.: Pillow) por falta de wheel pré-compilada pra
# esta combinação de plataforma/versão (relevante em ARM64/aarch64).
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libjpeg-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
