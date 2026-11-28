#!/bin/bash
# Inicialização idempotente: pastas do HDFS e tabelas Bronze/Silver/Gold do Hive.
. "$(dirname "$0")/lib.sh"

wait_healthy namenode
wait_healthy datanode
wait_healthy hiveserver2 120

log "Criando a estrutura de pastas no HDFS (medalhão)..."
for layer in bronze silver gold; do
  hdfs_cmd -mkdir -p "/data/${layer}/colegio"
done
hdfs_cmd -mkdir -p /data/bronze/colegio/posts /data/silver/colegio/posts /data/gold/colegio/metrics
hdfs_cmd -mkdir -p /user/hive/warehouse /tmp/hive
hdfs_cmd -chmod -R 777 /tmp /user/hive/warehouse /data

log "Criando o banco e as tabelas Hive (Bronze e Silver)..."
hive_file 01_bronze_tables.sql
hive_file 02_silver_tables.sql

log "Estrutura pronta. Estado atual do HDFS:"
hdfs_cmd -ls /data/bronze/colegio/posts || true
