# Bluesky Analytics — Pipeline de Big Data com Hadoop, Hive, Trino e Apache Superset

Projeto integrador V-B (Big Data e Inteligência Artificial) que captura publicações **reais** da rede social
Bluesky e percorre um pipeline completo de ingestão, armazenamento, processamento e visualização:

**Bluesky → Python → HDFS → Hive → Trino → Superset**

Toda a infraestrutura roda com **Docker Compose**; o projeto é reproduzível a partir de um único
repositório Git. O ambiente tem finalidade didática (sem alta disponibilidade, sem autenticação nos serviços de dados).

> **Status de validação desta entrega.** Foram executados e passaram: os testes unitários do coletor
> (`ingestion/tests`), a validação de sintaxe do `docker-compose.yml` e dos scripts shell, e a geração dos
> dados de demonstração. **A pilha completa (imagens Docker, Hive, Trino, Superset) NÃO foi executada**
> no ambiente em que o código foi escrito (sem acesso ao Docker Hub nem ao Bluesky). Veja
> [Limitações conhecidas](#limitações-conhecidas) e rode `./scripts/integration_test.sh --demo` para
> validar no seu computador.

## Sumário

1. [Objetivo](#1-objetivo) · 2. [Arquitetura](#2-arquitetura-da-solução) · 3. [Componentes](#3-componentes)
4. [Pré-requisitos](#4-pré-requisitos) · 5. [Configuração](#5-configuração) · 6. [Execução](#6-execução-com-docker-compose)
7. [Pipeline](#7-pipeline-de-dados) · 8. [Scripts Hive](#8-como-executar-os-scripts-hive) · 9. [Trino](#9-como-configurar-o-trino)
10. [Superset](#10-como-acessar-o-superset) · 11. [Dashboard](#11-como-construir-o-dashboard) · 12. [Demonstração](#12-dados-de-demonstração)
13. [Teste de integração](#13-teste-de-integração) · 14. [Problemas comuns](#14-solução-de-problemas-comuns)
15. [Limitações](#limitações-conhecidas) · 16. [Versões](#versões-das-tecnologias) · 17. [Estrutura](#estrutura-do-repositório)

## 1. Objetivo

Demonstrar a integração de tecnologias de Big Data em um fluxo real: capturar publicações do Bluesky
em tempo real, guardá-las em um Data Lake (HDFS) organizado em camadas (Bronze, Silver e Gold),
processá-las com SQL no Hive, expô-las ao Trino e construir o dashboard
**Bluesky Analytics — Monitoramento de Publicações** no Apache Superset.

## 2. Arquitetura da solução

![Arquitetura](docs/architecture.png)

Os serviços se comunicam pela rede Docker interna `bluesky`. Somente as interfaces web/SQL são publicadas
em `127.0.0.1` (acessíveis apenas no seu computador).

### Fluxo de dados

![Fluxo de dados](docs/dataflow.png)

(Fontes dos diagramas em `docs/architecture.mmd` e `docs/dataflow.mmd`, no formato Mermaid.)

## 3. Componentes

| Componente | Tecnologia | Responsabilidade | Serviço no Compose |
|---|---|---|---|
| Fonte de dados | Bluesky / Jetstream | Fornecimento de publicações | (externo) |
| Ingestão | Python 3.12 | Captura e tratamento inicial | `bluesky-ingestor` |
| Comunicação | WebSocket | Recebimento de eventos | (no coletor) |
| Armazenamento | Hadoop HDFS | Data Lake em camadas | `namenode`, `datanode` |
| Processamento | Apache Hive | Transformações e consultas SQL | `hive-metastore`, `hiveserver2` |
| Formato analítico | Apache Parquet | Armazenamento colunar otimizado | (Silver e Gold) |
| Consulta | Trino | Acesso SQL às tabelas Hive | `trino` |
| Visualização | Apache Superset | Dashboards | `superset` |
| Metadados | PostgreSQL | Metadados do Superset **e** do Hive Metastore | `postgres` |
| Infraestrutura | Docker Compose | Execução dos serviços | `docker-compose.yml` |

Observação: o PostgreSQL atende a dois bancos (`superset` e `metastore`) para não criar um segundo
servidor de banco só para o Hive Metastore.

## 4. Pré-requisitos

- Docker Engine 24+ com **Docker Compose v2** (`docker compose version`).
- **8 GB de RAM livres para o Docker** (recomendado; HiveServer2, Trino e Superset são pesados) e ~10 GB de disco.
- Acesso à internet: baixar imagens, pacotes Python, o driver JDBC do PostgreSQL (Maven Central) e conectar
  ao Jetstream (`wss://jetstream2.us-east.bsky.network`). Sem o Bluesky, use a [base de demonstração](#12-dados-de-demonstração).
- Portas livres em `127.0.0.1`: 9870, 10000, 10002, 8080 e 8088.
- Bash para os scripts (Linux, macOS ou WSL2 no Windows). Não é necessário instalar Java, Hadoop ou Python no computador.

## 5. Configuração

```bash
git clone <repositorio>
cd bluesky-analytics
cp .env.example .env
```

Edite o `.env` e **troque** `POSTGRES_PASSWORD`, `SUPERSET_ADMIN_PASSWORD`, `SUPERSET_SECRET_KEY`
(`openssl rand -base64 42`) e `PSEUDONYM_SALT`. Nada de credenciais fica no código nem nos arquivos
de configuração: tudo vem de variáveis de ambiente. Não use espaços nem aspas nos valores.

Principais parâmetros do coletor (todos no `.env`):

| Variável | Padrão | Significado |
|---|---|---|
| `BLUESKY_LANGS` | `pt` | Idiomas aceitos (vazio = todos). Sem filtro o volume é muito alto |
| `BLUESKY_COLLECTION` | `app.bsky.feed.post` | Coleção do Jetstream |
| `BATCH_MAX_RECORDS` / `BATCH_MAX_SECONDS` | `500` / `30` | Tamanho/tempo dos lotes gravados no HDFS |
| `MAX_RECORDS` | `0` | Para o coletor após N registros (0 = contínuo) |
| `BLUESKY_REWIND_SECONDS` | `5` | Janela de segurança ao retomar pelo cursor |
| `KEEP_RAW_EVENT` | `true` | Guarda o evento original do Jetstream na Bronze |

## 6. Execução com Docker Compose

```bash
# Iniciar os serviços (a 1ª vez baixa imagens e leva vários minutos)
docker compose up -d --build        # ou: ./scripts/start.sh

# Verificar os containers (aguarde todos ficarem "healthy")
docker compose ps

# Acompanhar a ingestão
docker compose logs -f bluesky-ingestor

# Preparar HDFS e tabelas Hive (idempotente)
./scripts/initialize.sh

# Processar Bronze -> Silver -> Gold (repita para atualizar os indicadores)
./scripts/process_data.sh
```

Parar: `./scripts/stop.sh` (mantém os dados). Apagar tudo, inclusive volumes: `./scripts/stop.sh --purge`.
Os dados persistem em volumes nomeados (HDFS, PostgreSQL, cursor do coletor) e sobrevivem a reinicializações.

Interfaces: HDFS `http://localhost:9870` · HiveServer2 `http://localhost:10002` · Trino `http://localhost:8080` · Superset `http://localhost:8088`.

## 7. Pipeline de dados

### 7.1 Ingestão (Python)

O coletor (`ingestion/src/collector.py`) conecta ao **Jetstream** por WebSocket pedindo somente a coleção
`app.bsky.feed.post` e:

- interpreta cada evento JSON (`parser.py`) e mantém apenas **criações de publicações**;
- extrai URI, DID do autor, texto, data de criação, idioma, hashtags (facets `#tag` e campo `tags`), tipo de evento
  e a data/hora da coleta;
- descarta duplicatas em tempo real (cache LRU de URIs) e filtra idiomas (`BLUESKY_LANGS`);
- agrupa em lotes e grava no HDFS via **WebHDFS** (`hdfs_writer.py`), um arquivo novo por lote;
- **reconecta automaticamente** (espera exponencial) e **retoma pelo cursor**: o `time_us` do último lote gravado é
  salvo em `/state/cursor.json` (volume persistente). Na retomada, volta alguns segundos para não perder eventos;
  as duplicatas dessa janela são removidas no Silver;
- registra logs e contadores (recebidos, gravados, duplicados, filtrados, descartados, reconexões);
- se o HDFS ficar indisponível, mantém o buffer e tenta de novo (o cursor só avança após gravar);
- é **incremental**: começa do tempo real, sem recuperar o histórico da rede.

Gravar um arquivo por lote evita os problemas de *append* em HDFS com um único DataNode, mas gera muitos arquivos
pequenos (*small files problem*). Em produção usaríamos lotes maiores e compactação periódica.

### 7.2 Camadas no HDFS (arquitetura medalhão)

| Camada | Caminho | Conteúdo |
|---|---|---|
| Bronze | `/data/bronze/bluesky/posts/dt=AAAA-MM-DD/` | Eventos em JSON Lines + metadados de coleta, particionados pela **data da coleta (UTC)** |
| Silver | `/data/silver/bluesky/posts/dt=AAAA-MM-DD/` | Dados validados, deduplicados e **pseudonimizados**, em Parquet |
| Gold | `/data/gold/bluesky/metrics/<tabela>/` | Tabelas agregadas em Parquet para o dashboard |

Cada linha da Bronze tem os campos `uri, did, rkey, texto, criado_em, idioma, idiomas, hashtags, tipo_evento,
time_us, coletado_em, origem` e `evento_original` (o JSON recebido do Jetstream).

### 7.3 Processamento (Hive)

Scripts versionados em `hive/sql/`: `01` cria o banco `bluesky` e a tabela externa da Bronze; `02` cria a Silver;
`03` transforma Bronze → Silver; `04` cria e popula a Gold. No Silver:

- registros **inválidos** são removidos (sem URI/autor/texto, data ausente, anterior a 2023 ou no futuro);
- **duplicidades** saem (mesma URI; fica a coleta mais antiga);
- o **DID é substituído** por `SHA-256(sal + DID)` truncado (`autor_pseudonimo`); o DID não existe na Silver nem na Gold;
- os dados são gravados em **Parquet** (Snappy), particionados por `dt`.

Tabelas Gold (todas com a coluna `origem`):

| Tabela | Conteúdo |
|---|---|
| `posts_by_day` | publicações por dia (data de criação, UTC) |
| `posts_by_hour` | publicações por hora do dia (0–23, UTC) |
| `posts_by_language` | distribuição por idioma (quantidade e percentual) |
| `top_hashtags` | 100 hashtags mais usadas |
| `top_authors` | 100 autores (pseudonimizados) com mais publicações |
| `summary_metrics` | total de publicações, autores distintos, primeira/última publicação |

As consultas Hive rodam em **modo local** (sem YARN), dentro do HiveServer2: adequado ao volume didático.

## 8. Como executar os scripts Hive

Os scripts são executados pelo Beeline dentro do container `hiveserver2` (a pasta `hive/sql` é montada em `/opt/sql`):

```bash
./scripts/initialize.sh      # 01_bronze_tables.sql e 02_silver_tables.sql (+ pastas do HDFS)
./scripts/process_data.sh    # MSCK REPAIR, 03_transformations.sql e 04_gold_tables.sql
```

Execução manual de um arquivo:

```bash
docker compose exec hiveserver2 /opt/hive/bin/beeline -u jdbc:hive2://localhost:10000 -n hive \
  --hivevar salt="$PSEUDONYM_SALT" -f /opt/sql/03_transformations.sql
```

Consulta interativa: `docker compose exec -it hiveserver2 /opt/hive/bin/beeline -u jdbc:hive2://localhost:10000/bluesky -n hive`.
Os scripts são idempotentes (`IF NOT EXISTS`, `INSERT OVERWRITE`). **Mudar o `PSEUDONYM_SALT` muda todos os pseudônimos**;
mantenha o mesmo valor entre execuções.

## 9. Como configurar o Trino

O Trino usa o conector Hive com o **mesmo Hive Metastore** e lê os arquivos Parquet direto do HDFS.
Configuração em `trino/catalog/hive.properties` (catálogo `hive`) e `trino/hadoop/*.xml` (cliente HDFS). Para validar:

```bash
docker compose exec trino trino --execute "SHOW SCHEMAS FROM hive"
docker compose exec trino trino --execute "SELECT * FROM hive.bluesky.summary_metrics"
docker compose exec trino trino --execute "SELECT hashtag, total_usos FROM hive.bluesky.top_hashtags WHERE origem='real' ORDER BY posicao LIMIT 10"
```

As tabelas Gold devem existir (rode `process_data.sh` antes). O Trino é somente leitura; quem escreve é o Hive.

## 10. Como acessar o Superset

1. Abra `http://localhost:8088` (a primeira inicialização leva alguns minutos).
2. Entre com `SUPERSET_ADMIN_USER` e `SUPERSET_ADMIN_PASSWORD` do `.env`.
3. A conexão **Trino (Hive)** (`trino://admin@trino:8080/hive`) é registrada automaticamente pelo `superset/config/init.sh`.
   Se não aparecer em *Settings → Database Connections*, crie manualmente com essa URI SQLAlchemy.

O banco de metadados do Superset é o PostgreSQL (volume persistente).

## 11. Como construir o dashboard

Passo a passo completo em [`docs/superset_dashboard.md`](docs/superset_dashboard.md): registro dos datasets,
sete gráficos (total de publicações, autores distintos, evolução temporal, idiomas, hashtags, horários e ranking
de autores), filtro por `origem` e criação do dashboard **Bluesky Analytics — Monitoramento de Publicações**.
Todos os indicadores vêm das tabelas Gold geradas pelo pipeline; o dashboard não contém números digitados.
Depois de montar, exporte-o (*Dashboards → Export*) e versione o `.zip` em `superset/` para que outros o importem.

## 12. Dados de demonstração

`data/sample/` contém uma base **sintética** (457 registros em 7 dias, `origem = "demonstracao"`), gerada por
`scripts/generate_demo_data.py`. **Não são publicações reais.** Ela permite executar o Hive e visualizar o dashboard
quando o Bluesky está indisponível:

```bash
./scripts/load_demo.sh && ./scripts/process_data.sh
```

Esperado após o processamento: 452 registros na Silver (3 duplicatas e 2 registros inválidos foram incluídos de
propósito e são removidos). A coluna `origem` separa dados reais de demonstração em todas as camadas; no Superset,
filtre por `origem = 'real'` (padrão do dashboard) ou `'demonstracao'`.

Para gerar uma amostra **real** (por exemplo, para a turma usar offline), capture N publicações:

```bash
docker compose run --rm -v "$PWD/data/real_sample:/out" bluesky-ingestor \
  python -m src.collector --max-records 500 --output-file /out/posts_real.jsonl
```

Atenção (LGPD): publicações reais contêm texto e identificadores de pessoas. `data/real_sample/` está no
`.gitignore`; não publique essa amostra sem avaliar os riscos.

## 13. Teste de integração

```bash
./scripts/integration_test.sh          # exige dados reais já capturados pelo coletor
./scripts/integration_test.sh --demo   # usa a base de demonstração (sem Bluesky)
```

O teste confere: serviços saudáveis → arquivos na Bronze (modo real) → processamento → Silver com registros →
Trino lendo a Gold → Superset no ar e com a conexão do Trino. Critério de sucesso do projeto: capturar publicações
reais, armazená-las no HDFS, processá-las no Hive e ver os indicadores no Superset. Para validar a recuperação após
reinicialização: `docker compose restart` (ou `stop.sh` e `start.sh`) e confira que os dados e o cursor permanecem.

Testes unitários do coletor (não precisam de Docker): `cd ingestion && python3 -m unittest discover -s tests -t .`

## 14. Solução de problemas comuns

| Sintoma | Causa provável e solução |
|---|---|
| Containers reiniciando / `Killed` | Pouca memória no Docker. Aumente para 8 GB (Docker Desktop → Resources) |
| Primeira subida muito lenta | Download de imagens e build; HiveServer2 leva 1–2 min. Acompanhe com `docker compose ps` |
| Apple Silicon (M1/M2/M3) lento ou com erro de plataforma | Algumas imagens podem rodar emuladas (amd64). Teste `DOCKER_DEFAULT_PLATFORM=linux/amd64` |
| Ingestor sem gravar nada | Veja `docker compose logs bluesky-ingestor`. Sem internet/WebSocket liberado não há dados reais: use a demonstração. Com `BLUESKY_LANGS` raro, os lotes saem pelo tempo (`BATCH_MAX_SECONDS`) |
| `could not connect to server` / metastore não sobe com "database metastore does not exist" | O volume do PostgreSQL foi criado antes do script `postgres/init`. Crie o banco: `docker compose exec postgres createdb -U $POSTGRES_USER metastore` e reinicie o metastore |
| `SafeModeException` no ingestor | O NameNode ainda está iniciando; o coletor tenta de novo sozinho |
| `process_data.sh` falha no Hive com erro de memória | Aumente a memória do Docker ou processe menos dados; veja `docker compose logs hiveserver2` |
| Tabela Gold vazia / sem partições na Bronze | Rode `./scripts/initialize.sh` e `./scripts/process_data.sh` (o MSCK registra as pastas novas) |
| Trino: `Table not found` | A Gold ainda não foi criada: rode `process_data.sh`. Confira `SHOW TABLES FROM hive.bluesky` |
| Trino não alcança o DataNode | O cliente usa o nome do DataNode (`dfs.client.use.datanode.hostname`); garanta que ambos estejam na rede `bluesky` |
| Superset sem a conexão do Trino | Crie manualmente (seção 10) ou veja `docker compose logs superset` |
| Porta em uso | Altere o mapeamento em `docker-compose.yml` (ex.: `"127.0.0.1:8089:8088"`) |
| Começar do zero | `./scripts/stop.sh --purge` (apaga HDFS, PostgreSQL e cursor) |

## Limitações conhecidas

- **Pilha não executada pelo autor desta entrega**: as versões foram escolhidas por compatibilidade conhecida, mas
  podem exigir ajustes (nomes de comandos, memória, healthchecks). Registre-os e corrija no repositório.
- **Dados de demonstração sintéticos**: não são publicações reais. Gere uma amostra real conforme a seção 12.
- **Sem autenticação** em HDFS, HiveServer2 e Trino, e permissões do HDFS desligadas: apenas para uso local/acadêmico.
- **Small files**: um arquivo por lote na Bronze. Sem compactação automática.
- **Silver reprocessa toda a Bronze** a cada execução (simples e idempotente, mas não escala para volumes grandes).
- **Datas**: usa `createdAt` informado pelo cliente (pode estar errado) e ignora deslocamento de fuso (considera UTC).
  Idioma é o primeiro de `langs`; hashtags vêm de facets/tags. Posts sem idioma ficam como `indefinido`.
- **Pseudonimização** (SHA-256 com sal) reduz, mas não elimina, o risco de reidentificação; o texto da publicação permanece.
- O Hive roda em **modo local** (sem YARN), limitando o paralelismo.
- O dashboard é construído manualmente (ou importado de um export seu); não há export pré-gerado nesta entrega.

## Versões das tecnologias

| Tecnologia | Versão fixada |
|---|---|
| Hadoop (HDFS) | `apache/hadoop:3.3.6` |
| Hive (Metastore e HiveServer2) | `apache/hive:3.1.3` + driver PostgreSQL JDBC 42.7.3 |
| Trino | `trinodb/trino:435` (conector Hive; HDFS pelas bibliotecas Hadoop embutidas) |
| Apache Superset | `apache/superset:3.1.0` + pacote Python `trino[sqlalchemy]` |
| PostgreSQL | `postgres:15.6-alpine` |
| Python (coletor) | 3.12; `websockets` 12.0 e `requests` 2.32.3 |
| Formatos | JSON Lines (Bronze), Parquet/Snappy (Silver e Gold) |

Hive 3.1.3 é a combinação clássica com o conector Hive do Trino. O Trino foi fixado em uma versão que ainda usa o
suporte HDFS "legado" (`hive.config.resources`); versões muito recentes exigem outra configuração.

## Estrutura do repositório

```
bluesky-analytics/
├── docker-compose.yml
├── .env.example
├── README.md
├── docs/                    # diagramas e guia do dashboard
├── ingestion/               # coletor Python (Dockerfile, src/, tests/)
├── hadoop/                  # Dockerfile do HDFS
├── hive/                    # Dockerfile, config/hive-site.xml, scripts/ e sql/ (01..04)
├── trino/                   # catalog/hive.properties e hadoop/ (cliente HDFS)
├── superset/                # Dockerfile e config/ (superset_config.py, init.sh)
├── postgres/init/           # criação do banco do Metastore
├── scripts/                 # start, stop, initialize, process_data, load_demo, integration_test
└── data/sample/             # base de demonstração (sintética)
```
