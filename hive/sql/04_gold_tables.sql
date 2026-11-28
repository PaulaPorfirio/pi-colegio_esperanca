-- ==========================================================================
-- 04 - Camada GOLD: tabelas analíticas em Parquet, lidas pelo Trino/Superset.
-- Todas trazem a coluna `origem` (real | demonstracao): os dashboards devem
-- filtrar por ela para não misturar dados reais com dados de demonstração.
-- ==========================================================================
USE bluesky;

-- ---------- Estrutura ----------
CREATE EXTERNAL TABLE IF NOT EXISTS summary_metrics (
  origem STRING, total_posts BIGINT, autores_distintos BIGINT,
  primeira_publicacao STRING, ultima_publicacao STRING, atualizado_em STRING
) STORED AS PARQUET LOCATION '/data/gold/bluesky/metrics/summary_metrics';

CREATE EXTERNAL TABLE IF NOT EXISTS posts_by_day (
  origem STRING, dia DATE, total_posts BIGINT
) STORED AS PARQUET LOCATION '/data/gold/bluesky/metrics/posts_by_day';

CREATE EXTERNAL TABLE IF NOT EXISTS posts_by_hour (
  origem STRING, hora INT, total_posts BIGINT
) STORED AS PARQUET LOCATION '/data/gold/bluesky/metrics/posts_by_hour';

CREATE EXTERNAL TABLE IF NOT EXISTS posts_by_language (
  origem STRING, idioma STRING, total_posts BIGINT, percentual DOUBLE
) STORED AS PARQUET LOCATION '/data/gold/bluesky/metrics/posts_by_language';

CREATE EXTERNAL TABLE IF NOT EXISTS top_hashtags (
  origem STRING, hashtag STRING, total_usos BIGINT, posicao INT
) STORED AS PARQUET LOCATION '/data/gold/bluesky/metrics/top_hashtags';

CREATE EXTERNAL TABLE IF NOT EXISTS top_authors (
  origem STRING, autor_pseudonimo STRING, total_posts BIGINT, posicao INT
) STORED AS PARQUET LOCATION '/data/gold/bluesky/metrics/top_authors';

-- ---------- Carga (reexecutável) ----------
INSERT OVERWRITE TABLE summary_metrics
SELECT origem,
       COUNT(*),
       COUNT(DISTINCT autor_pseudonimo),
       CAST(MIN(criado_em) AS STRING),
       CAST(MAX(criado_em) AS STRING),
       CAST(current_timestamp() AS STRING)
FROM silver_posts
GROUP BY origem;

-- Publicações por dia (data de criação, UTC)
INSERT OVERWRITE TABLE posts_by_day
SELECT origem, to_date(criado_em), COUNT(*)
FROM silver_posts
GROUP BY origem, to_date(criado_em);

-- Publicações por hora do dia (0-23, UTC)
INSERT OVERWRITE TABLE posts_by_hour
SELECT origem, hour(criado_em), COUNT(*)
FROM silver_posts
GROUP BY origem, hour(criado_em);

-- Distribuição por idioma
INSERT OVERWRITE TABLE posts_by_language
SELECT origem, idioma, COUNT(*),
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY origem), 2)
FROM silver_posts
GROUP BY origem, idioma;

-- 100 hashtags mais usadas por origem
INSERT OVERWRITE TABLE top_hashtags
SELECT origem, hashtag, total_usos, posicao
FROM (
  SELECT origem, hashtag, COUNT(*) AS total_usos,
         ROW_NUMBER() OVER (PARTITION BY origem ORDER BY COUNT(*) DESC, hashtag) AS posicao
  FROM silver_posts
  LATERAL VIEW explode(split(hashtags, ',')) h AS hashtag
  WHERE hashtag <> ''
  GROUP BY origem, hashtag
) t
WHERE posicao <= 100;

-- 100 autores (pseudonimizados) com mais publicações por origem
INSERT OVERWRITE TABLE top_authors
SELECT origem, autor_pseudonimo, total_posts, posicao
FROM (
  SELECT origem, autor_pseudonimo, COUNT(*) AS total_posts,
         ROW_NUMBER() OVER (PARTITION BY origem ORDER BY COUNT(*) DESC, autor_pseudonimo) AS posicao
  FROM silver_posts
  GROUP BY origem, autor_pseudonimo
) t
WHERE posicao <= 100;
