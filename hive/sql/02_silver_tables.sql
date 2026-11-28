-- ==========================================================================
-- 02 - Camada SILVER: dados tratados, sem duplicidades, em Parquet.
-- O DID do autor NÃO é mantido: apenas um identificador pseudonimizado.
-- ==========================================================================
USE colegio;

CREATE EXTERNAL TABLE IF NOT EXISTS silver_posts (
  uri               STRING    COMMENT 'URI AT Protocol da publicação (chave natural)',
  autor_pseudonimo  STRING    COMMENT 'SHA-256(sal + DID), 16 primeiros caracteres',
  texto             STRING    COMMENT 'Texto da publicação',
  criado_em         TIMESTAMP COMMENT 'Data/hora de criação (UTC, informada pelo cliente)',
  idioma            STRING    COMMENT 'Idioma principal (indefinido quando ausente)',
  hashtags          STRING    COMMENT 'Hashtags separadas por vírgula (minúsculas)',
  tipo_evento       STRING    COMMENT 'Tipo do evento do Jetstream',
  coletado_em       TIMESTAMP COMMENT 'Data/hora da coleta (UTC)',
  origem            STRING    COMMENT 'real | demonstracao'
)
COMMENT 'Silver: publicações validadas e deduplicadas'
PARTITIONED BY (dt STRING COMMENT 'Data da coleta (AAAA-MM-DD, UTC)')
STORED AS PARQUET
LOCATION '/data/silver/colegio/posts'
TBLPROPERTIES ('parquet.compression' = 'SNAPPY');
