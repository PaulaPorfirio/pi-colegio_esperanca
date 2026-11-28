#!/bin/bash
# Para os serviços. Os dados (volumes) são MANTIDOS.
# Para apagar também os volumes (HDFS, PostgreSQL, cursor): ./scripts/stop.sh --purge
. "$(dirname "$0")/lib.sh"

if [ "${1:-}" = "--purge" ]; then
  read -r -p "Isto apaga TODOS os dados do HDFS e do PostgreSQL. Digite 'apagar' para confirmar: " ok
  [ "$ok" = "apagar" ] || { echo "Cancelado."; exit 1; }
  docker compose down --volumes
else
  docker compose down
  log "Serviços parados. Dados preservados nos volumes."
fi
