#!/bin/bash
# Funções compartilhadas pelos scripts (não execute diretamente).
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ ! -f .env ]; then
  echo "Arquivo .env não encontrado. Execute: cp .env.example .env (e ajuste as senhas)." >&2
  exit 1
fi
set -a; . ./.env; set +a

log() { printf '\033[1;34m[%s]\033[0m %s\n' "$(date +%H:%M:%S)" "$*"; }
err() { printf '\033[1;31m[erro]\033[0m %s\n' "$*" >&2; }

# Aguarda o healthcheck de um serviço do Compose ficar "healthy"
wait_healthy() {
  local service="$1" tries="${2:-90}" id status
  log "Aguardando '$service' ficar saudável..."
  for _ in $(seq 1 "$tries"); do
    id="$(docker compose ps -q "$service" 2>/dev/null || true)"
    if [ -n "$id" ]; then
      status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id" 2>/dev/null || true)"
      [ "$status" = "healthy" ] && return 0
    fi
    sleep 5
  done
  err "'$service' não ficou saudável. Veja: docker compose logs $service"
  return 1
}

hdfs_cmd() { docker compose exec -T namenode hdfs dfs "$@"; }

# Executa um arquivo SQL no HiveServer2 via Beeline (arquivos ficam em /opt/sql)
hive_file() {
  local file="$1"; shift
  docker compose exec -T hiveserver2 /opt/hive/bin/beeline \
    -u "jdbc:hive2://localhost:10000/default" -n hive --silent=true \
    --hivevar "salt=${PSEUDONYM_SALT}" "$@" -f "/opt/sql/${file}"
}

hive_query() {
  docker compose exec -T hiveserver2 /opt/hive/bin/beeline \
    -u "jdbc:hive2://localhost:10000/default" -n hive --silent=true --outputformat=tsv2 -e "$1"
}

trino_query() { docker compose exec -T trino trino --execute "$1"; }
