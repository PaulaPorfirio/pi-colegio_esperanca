#!/bin/bash
# Inicia o Hive Metastore (PostgreSQL). O esquema só é criado se ainda não existir
# (idempotente). Credenciais vêm de variáveis de ambiente, nunca de arquivos.
set -euo pipefail

export HADOOP_CLIENT_OPTS="${HADOOP_CLIENT_OPTS:-} -Xmx1g \
-Djavax.jdo.option.ConnectionURL=jdbc:postgresql://postgres:5432/${METASTORE_DB} \
-Djavax.jdo.option.ConnectionUserName=${POSTGRES_USER} \
-Djavax.jdo.option.ConnectionPassword=${POSTGRES_PASSWORD}"

if /opt/hive/bin/schematool -dbType postgres -info >/dev/null 2>&1; then
  echo "[metastore] Esquema já existente."
else
  echo "[metastore] Criando esquema do Metastore..."
  /opt/hive/bin/schematool -dbType postgres -initSchema
fi

exec /opt/hive/bin/hive --service metastore
