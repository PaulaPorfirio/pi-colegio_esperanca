#!/bin/bash
# Inicia o HiveServer2 apontando para o Metastore remoto.
set -euo pipefail

echo "[hiveserver2] Aguardando o Metastore..."
until (echo > /dev/tcp/hive-metastore/9083) >/dev/null 2>&1; do sleep 3; done

# As consultas rodam em modo local (sem YARN), dentro do próprio HiveServer2
export HADOOP_CLIENT_OPTS="${HADOOP_CLIENT_OPTS:-} -Xmx2g"
exec /opt/hive/bin/hive --service hiveserver2
