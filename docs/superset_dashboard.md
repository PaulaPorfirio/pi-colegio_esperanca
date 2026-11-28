# Construindo o dashboard no Apache Superset

Dashboard: **Colegio Analytics — Monitoramento de Publicações**. Pré-requisitos: serviços saudáveis,
`./scripts/initialize.sh` e `./scripts/process_data.sh` executados (as tabelas Gold precisam existir) e acesso a
`http://localhost:8088`. Os nomes de menus podem variar levemente entre versões do Superset.

## 1. Registrar os datasets

*Datasets → + Dataset*. Em todos: **Database** = `Trino (Hive)`, **Schema** = `colegio`. Crie um dataset para cada tabela:

`summary_metrics` · `posts_by_day` · `posts_by_hour` · `posts_by_language` · `top_hashtags` · `top_authors`

Se a conexão `Trino (Hive)` não existir: *Settings → Database Connections → + Database → Trino*, URI
`trino://admin@trino:8080/hive`, e *Test Connection*.

Em `posts_by_day`, abra *Edit dataset → Columns* e marque `dia` como **Is temporal** (necessário para gráficos de série temporal).

## 2. Criar os gráficos (*Charts → + Chart*)

Em todos, o filtro `origem` é aplicado pelo filtro nativo do dashboard (passo 3). Ao explorar um gráfico isoladamente,
adicione o filtro `origem = real` (ou `demonstracao`).

| # | Nome do gráfico | Dataset | Tipo | Configuração |
|---|---|---|---|---|
| 1 | Total de publicações | `summary_metrics` | Big Number | Métrica: `SUM(total_posts)` |
| 2 | Autores distintos | `summary_metrics` | Big Number | Métrica: `SUM(autores_distintos)` |
| 3 | Evolução temporal das publicações | `posts_by_day` | Time-series Line (ou Area) | X: `dia`, granularidade Day; Métrica: `SUM(total_posts)` |
| 4 | Distribuição por idioma | `posts_by_language` | Pie (ou Bar) | Dimensão: `idioma`; Métrica: `SUM(total_posts)` |
| 5 | Hashtags mais utilizadas | `top_hashtags` | Bar Chart | Dimensão: `hashtag`; Métrica: `SUM(total_usos)`; ordenar decrescente; Row limit: 15 |
| 6 | Horários de maior atividade | `posts_by_hour` | Bar Chart | X: `hora`; Métrica: `SUM(total_posts)`; ordenar por `hora` crescente |
| 7 | Ranking de autores por frequência | `top_authors` | Table | Modo *Raw records*; colunas `posicao`, `autor_pseudonimo`, `total_posts`; ordenar por `posicao`; Row limit: 20 |

Salve cada gráfico (*Save*) já adicionando-o ao dashboard (campo *Add to dashboard*), criando o dashboard no primeiro:
**Colegio Analytics — Monitoramento de Publicações**.

Observações:
- `hora` e `dia` estão em **UTC** (data de criação informada pelo cliente da publicação).
- Os autores aparecem **pseudonimizados**; não há DID nas tabelas.
- Os totais refletem a última execução de `process_data.sh`: reexecute-o para atualizar.

## 3. Filtro por origem dos dados

No dashboard (*Edit dashboard → Filters → +*): filtro **Value** sobre a coluna `origem`, aplicado a todos os gráficos
(*Scoping*), com **valor padrão `real`** e a opção de escolher `demonstracao`. Assim dados reais e de demonstração
nunca se misturam nos indicadores. Se desejar, adicione um filtro por `idioma`.

## 4. Organizar e salvar

Sugestão de layout: linha 1 com os dois *Big Numbers*; linha 2 com a evolução temporal; linha 3 com idioma e
hashtags; linha 4 com horários e ranking de autores. Use *Save* e, para versionar, *Dashboards → ⋯ → Export* e
guarde o `.zip` em `superset/` no repositório. Para importar em outro ambiente: *Dashboards → Import*.

## 5. Conferindo com SQL

No *SQL Lab* (database `Trino (Hive)`), compare o gráfico com a fonte:

```sql
SELECT * FROM colegio.summary_metrics;
SELECT dia, total_posts FROM colegio.posts_by_day WHERE origem = 'real' ORDER BY dia;
```
