#!/bin/sh
set -e

python manage.py migrate --noinput

# Seeds idempotentes: perfis de hardware base + prompts de exemplo com
# gabarito. Deixa o ambiente pronto pra uso logo após o `docker compose up`.
python manage.py seed_hardware_profiles
python manage.py seed_prompts

# Provisiona o modelo padrão (llama3.2:1b) sob demanda: levanta o
# ollama-images-manager, faz o pull e registra no SQLite. Idempotente e
# não-fatal (|| true garante que uma falha aqui não impeça o backend de subir).
python manage.py ensure_default_model || true

# A execução de benchmark (POST /benchmarks/{id}/executar/) roda de forma
# síncrona dentro do request e pode levar minutos. O timeout padrão do
# gunicorn (30s) mata o worker no meio, derrubando a conexão. GUNICORN_TIMEOUT
# permite ampliar (0 = sem limite). Default 30s mantém o comportamento original.
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 \
  --timeout "${GUNICORN_TIMEOUT:-30}"
