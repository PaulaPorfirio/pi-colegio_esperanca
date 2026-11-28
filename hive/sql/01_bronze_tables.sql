-- ==========================================================================
-- 01 - Camada BRONZE: tabela externa sobre os arquivos JSON Lines do HDFS.
-- Cada linha do arquivo é guardada inteira na coluna `linha`; o parsing do JSON
-- acontece na transformação para o Silver (03). Idempotente.
-- ==========================================================================
CREATE DATABASE IF NOT EXISTS bluesky COMMENT 'Pipeline Bluesky Analytics';
USE bluesky;

CREATE EXTERNAL TABLE IF NOT EXISTS bronze_posts (
  linha STRING COMMENT 'Registro JSON Lines original (campos extraídos + evento do Jetstream)'
)
COMMENT 'Bronze: publicações do Bluesky como foram capturadas'
PARTITIONED BY (dt STRING COMMENT 'Data da coleta (AAAA-MM-DD, UTC)')
STORED AS TEXTFILE
LOCATION '/data/bronze/bluesky/posts';

-- Registra no Metastore as pastas dt=AAAA-MM-DD já existentes no HDFS
MSCK REPAIR TABLE bronze_posts;
