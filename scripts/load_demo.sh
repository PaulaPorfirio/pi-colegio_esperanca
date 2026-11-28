#!/bin/bash
# Carrega a base de DEMONSTRAÇÃO (dados sintéticos, origem='demonstracao') na camada Bronze.
# Permite testar Hive, Trino e Superset sem acesso ao Colegio.
. "$(dirname "$0")/lib.sh"

[ -d data/sample ] && ls data/sample/dt=* >/dev/null 2>&1 || { err "data/sample vazio. Gere com: python3 scripts/generate_demo_data.py"; exit 1; }
wait_healthy namenode

log "Enviando a base de demonstração para o HDFS (data/sample é montada em /sample no NameNode)..."
docker compose exec -T namenode bash -c '
  for d in /sample/dt=*; do
    dt=$(basename "$d")
    hdfs dfs -mkdir -p "/data/bronze/colegio/posts/$dt"
    hdfs dfs -put -f "$d"/*.jsonl "/data/bronze/colegio/posts/$dt/"
  done'
hdfs_cmd -chmod -R 777 /data/bronze
log "Concluído. Execute ./scripts/process_data.sh para processar."
