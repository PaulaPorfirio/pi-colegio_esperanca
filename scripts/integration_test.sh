#!/bin/bash
# Teste de integração do fluxo: Colegio -> Python -> HDFS -> Hive -> Trino -> Superset.
#   ./scripts/integration_test.sh          exige dados reais já capturados pelo coletor
#   ./scripts/integration_test.sh --demo   usa a base de demonstração (sem acesso ao Colegio)
. "$(dirname "$0")/lib.sh"

ORIGEM="real"
if [ "${1:-}" = "--demo" ]; then ORIGEM="demonstracao"; "$(dirname "$0")/load_demo.sh"; fi
fail=0
check() { # check "descrição" comando...
  local desc="$1"; shift
  if "$@" >/dev/null 2>&1; then log "OK   $desc"; else err "FALHA $desc"; fail=1; fi
}

for s in postgres namenode datanode hive-metastore hiveserver2 trino superset; do
  check "serviço $s saudável" test "$(docker inspect --format '{{.State.Health.Status}}' "$(docker compose ps -q $s)")" = "healthy"
done

if [ "$ORIGEM" = "real" ]; then
  check "coletor gravou arquivos na Bronze (HDFS)" bash -c "docker compose exec -T namenode hdfs dfs -ls -R /data/bronze/colegio/posts | grep -q 'part-'"
fi

"$(dirname "$0")/initialize.sh" >/dev/null
"$(dirname "$0")/process_data.sh" >/dev/null

SILVER="$(hive_query "SELECT COUNT(*) FROM colegio.silver_posts WHERE origem='$ORIGEM'" | tail -1)"
if [ "${SILVER:-0}" -gt 0 ] 2>/dev/null; then log "OK   Silver (Parquet) com $SILVER registros ($ORIGEM)"; else err "FALHA Silver sem registros ($ORIGEM)"; fail=1; fi

TOTAL="$(trino_query "SELECT total_posts FROM hive.colegio.summary_metrics WHERE origem='$ORIGEM'" | tr -d '"' || true)"
if [ -n "$TOTAL" ] && [ "$TOTAL" -gt 0 ] 2>/dev/null; then log "OK   Trino lê a Gold: $TOTAL publicações ($ORIGEM)"; else err "FALHA Trino não retornou dados da Gold"; fail=1; fi
HASH="$(trino_query "SELECT COUNT(*) FROM hive.colegio.top_hashtags WHERE origem='$ORIGEM'" | tr -d '"' || true)"
log "INFO hashtags na Gold ($ORIGEM): ${HASH:-0}"

check "Superset responde em /health" curl -fsS http://localhost:8088/health
TOKEN="$(curl -fsS -X POST http://localhost:8088/api/v1/security/login -H 'Content-Type: application/json' \
  -d "{\"username\":\"${SUPERSET_ADMIN_USER}\",\"password\":\"${SUPERSET_ADMIN_PASSWORD}\",\"provider\":\"db\"}" \
  | grep -o '"access_token":"[^"]*"' | cut -d'"' -f4 || true)"
check "Superset tem a conexão com o Trino" bash -c "curl -fsS -H 'Authorization: Bearer $TOKEN' http://localhost:8088/api/v1/database/ | grep -qi trino"

[ "$fail" = 0 ] && log "Teste de integração concluído com sucesso." || { err "Teste de integração com falhas."; exit 1; }
