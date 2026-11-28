# Base de demonstração (SINTÉTICA)

Estes arquivos **não contêm publicações reais** do Bluesky. Foram gerados por
`scripts/generate_demo_data.py` (semente fixa) com `origem = "demonstracao"`,
DIDs `did:plc:demo*` e textos iniciados por `[DEMONSTRAÇÃO]`.

Servem para executar o pipeline (Hive → Trino → Superset) quando o Bluesky está
indisponível. Há registros inválidos e duplicados de propósito (3 duplicatas e 2
inválidos) para demonstrar a limpeza da camada Silver.

Os dados reais capturados pelo coletor têm `origem = "real"`; as tabelas Gold
guardam as duas origens separadas e os dashboards devem filtrar por ela.

Para substituir esta base por uma amostra real (ver README, "Dados de demonstração"):

    docker compose run --rm -v "$PWD/data/real_sample:/out" bluesky-ingestor \
      python -m src.collector --max-records 500 --output-file /out/posts_real.jsonl
