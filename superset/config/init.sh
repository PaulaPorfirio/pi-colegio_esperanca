#!/bin/bash
# Inicialização idempotente do Superset: migra o banco de metadados, cria o
# administrador, registra a conexão com o Trino e inicia o servidor.
set -e

superset db upgrade

superset fab create-admin \
  --username "${SUPERSET_ADMIN_USER}" --firstname Admin --lastname Colegio \
  --email "${SUPERSET_ADMIN_EMAIL}" --password "${SUPERSET_ADMIN_PASSWORD}" || echo "[superset] Administrador já existe."

superset init

# Conexão com o Trino (catálogo hive). Se o comando mudar de nome na sua versão,
# crie a conexão pela interface (README, seção do Superset).
superset set-database-uri -d "Trino (Hive)" -u "trino://admin@trino:8080/hive" \
  || superset set_database_uri -d "Trino (Hive)" -u "trino://admin@trino:8080/hive" \
  || echo "[superset] Não foi possível registrar o Trino automaticamente."

exec gunicorn --bind 0.0.0.0:8088 --workers 2 --timeout 120 \
  --limit-request-line 0 --limit-request-field_size 0 "superset.app:create_app()"
