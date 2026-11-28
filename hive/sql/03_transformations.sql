-- ==========================================================================
-- 03 - Transformação BRONZE -> SILVER
--   * extrai os campos do JSON         * descarta registros inválidos
--   * pseudonimiza o autor             * elimina duplicidades (mesma URI)
--   * grava em Parquet, particionado por data de coleta
-- Parâmetro: --hivevar salt=<PSEUDONYM_SALT>
-- Reprocessa todo o Bronze a cada execução (idempotente; adequado ao volume didático).
-- ==========================================================================
USE bluesky;

SET hive.exec.dynamic.partition=true;
SET hive.exec.dynamic.partition.mode=nonstrict;

INSERT OVERWRITE TABLE silver_posts PARTITION (dt)
SELECT uri, autor_pseudonimo, texto, criado_em, idioma, hashtags,
       tipo_evento, coletado_em, origem, dt
FROM (
  SELECT v.*,
         ROW_NUMBER() OVER (PARTITION BY uri ORDER BY coletado_em ASC) AS rn
  FROM (
    SELECT
      get_json_object(linha, '$.uri')                                             AS uri,
      substr(sha2(concat('${hivevar:salt}', get_json_object(linha, '$.did')), 256), 1, 16)
                                                                                  AS autor_pseudonimo,
      get_json_object(linha, '$.texto')                                           AS texto,
      CASE WHEN get_json_object(linha, '$.criado_em')
                RLIKE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}'
           THEN CAST(concat(substr(get_json_object(linha, '$.criado_em'), 1, 10), ' ',
                            substr(get_json_object(linha, '$.criado_em'), 12, 8)) AS TIMESTAMP)
      END                                                                         AS criado_em,
      COALESCE(NULLIF(get_json_object(linha, '$.idioma'), ''), 'indefinido')      AS idioma,
      regexp_replace(COALESCE(get_json_object(linha, '$.hashtags'), ''), '\\[|\\]|"', '')
                                                                                  AS hashtags,
      get_json_object(linha, '$.tipo_evento')                                     AS tipo_evento,
      CAST(concat(substr(get_json_object(linha, '$.coletado_em'), 1, 10), ' ',
                  substr(get_json_object(linha, '$.coletado_em'), 12, 8)) AS TIMESTAMP)
                                                                                  AS coletado_em,
      COALESCE(get_json_object(linha, '$.origem'), 'real')                        AS origem,
      dt
    FROM bronze_posts
  ) v
  -- Registros inválidos: sem URI/autor/texto, data ausente, anterior ao Bluesky (2023) ou no futuro
  WHERE v.uri IS NOT NULL
    AND v.autor_pseudonimo IS NOT NULL
    AND v.texto IS NOT NULL AND length(trim(v.texto)) > 0
    AND v.coletado_em IS NOT NULL
    AND v.criado_em IS NOT NULL
    AND v.criado_em >= CAST('2023-01-01 00:00:00' AS TIMESTAMP)
    AND v.criado_em <= CAST(date_add(current_date, 1) AS TIMESTAMP)
) t
WHERE rn = 1;
