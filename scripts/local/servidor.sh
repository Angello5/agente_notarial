#!/bin/sh
# Levanta el agente en local con la configuración de .env (marca, base y Bedrock).
set -e
cd "$(dirname "$0")/../.."
set -a; . ./.env; set +a
exec .venv/bin/python manage.py runserver "${1:-127.0.0.1:8000}"
