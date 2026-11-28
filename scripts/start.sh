#!/bin/bash
# Constrói as imagens e inicia todos os serviços.
. "$(dirname "$0")/lib.sh"

log "Iniciando os serviços (a primeira execução baixa imagens e pode levar vários minutos)..."
docker compose up -d --build

cat <<MSG

Serviços iniciados. Próximos passos:
  1) ./scripts/initialize.sh     (cria as pastas do HDFS e as tabelas Hive; idempotente)
  2) ./scripts/process_data.sh   (Bronze -> Silver -> Gold; rode de novo para atualizar)
Interfaces (somente neste computador):
  HDFS NameNode  http://localhost:9870
  HiveServer2    http://localhost:10002
  Trino          http://localhost:8080
  Superset       http://localhost:8088   (usuário/senha do .env)
Acompanhar a coleta: docker compose logs -f colegio-ingestor
MSG
