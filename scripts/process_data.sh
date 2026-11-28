#!/bin/bash
# Processa os dados: registra novas partições, Bronze -> Silver (03) e Silver -> Gold (04).
# Pode ser executado quantas vezes quiser; cada execução recalcula tudo.
. "$(dirname "$0")/lib.sh"

wait_healthy hiveserver2 120

log "Registrando novas partições da Bronze..."
hive_query "USE bluesky; MSCK REPAIR TABLE bronze_posts;" >/dev/null

log "Bronze -> Silver (limpeza, pseudonimização, deduplicação, Parquet)..."
hive_file 03_transformations.sql

log "Silver -> Gold (tabelas analíticas)..."
hive_file 04_gold_tables.sql

log "Resumo por origem dos dados:"
hive_query "SELECT * FROM bluesky.summary_metrics;"
