# Ferramentas do plano: buscar dentro das normas deduzidas (design curto, 07/12/2026)

Continuação da busca planejada (PR #68, `docs/superpowers/specs/2026-12-05-busca-planejada-design.md`). Referência: busca planejada com `RERANK_PLANO_BOOST` 0,2.

## Por quê

No conjunto final, 16 documentos esperados ainda ficam fora do topo 8 com o plano. Em 12 deles o plano já apontou a norma certa (LC 123 ×7, LC 116, CTN, EC 132, Lei 9.249, LC 87), mas as ferramentas que buscam nela não trazem o trecho:

- `search_norms` devolve só `CITATION_SLOTS` (2) trechos por norma; a LC 123 tem 566.
- Trechos com nota densa abaixo de `SCORE_THRESHOLD` (0,5) são descartados. Para LC 116, EC 132 e Lei 9.249, todos ficam abaixo: o plano acerta e nada entra. O mesmo corte vale hoje para os artigos do plano.
- As consultas do plano rodam na base inteira, sem reforço, e trazem a maior parte dos ~70 trechos extras que custam +2,3 s no reranker.

## Objetivo, não-objetivos, anti-objetivos

- **Objetivo:** os trechos certos das normas deduzidas chegam ao reranker, que decide a ordem com o reforço de 0,2.
- **Não-objetivo:** loop de várias voltas com o DeepSeek, jurisprudência do CARF (3 dos 16 erros), corpus novo.
- **Anti-objetivo:** mudar o caminho das perguntas que citam norma (`search_norms` com corte e 2 trechos continua igual para elas); latência maior que a da busca planejada atual.

## Abordagens consideradas

1. **Ferramentas do plano mais capazes (escolhida pelo Lucas):** sem corte, mais trechos por norma, consultas dentro das normas. Mexe pouco, ataca 12 dos 16 erros e tende a baixar a latência.
2. DeepSeek chamando ferramentas em várias voltas: mais capaz em perguntas compostas, mas +1–2 s por volta e mais variação. Fica para depois.
3. Ferramenta de jurisprudência (CARF): cobre 3 casos. Depois.

## Design

Só o caminho do plano (`buscar_planejados` em `backend/api/app/rag.py`) muda:

- **Normas do plano:** até `PLANO_TRECHOS_POR_NORMA` trechos (padrão 6) de cada norma, pela busca densa filtrada por `norma`, **sem** o corte de `SCORE_THRESHOLD`.
- **Artigos do plano:** `search_articles` como hoje, **sem** o corte de `SCORE_THRESHOLD` (artigo ausente continua ignorado).
- **Consultas do plano:** cada consulta vira uma busca densa **dentro das normas do plano** (filtro `norma` em qualquer uma delas), `PLANO_TRECHOS_POR_NORMA` trechos por consulta. Plano sem normas: as consultas não rodam.
- Tudo isso vem das normas do plano, então tudo recebe o reforço de 0,2. Os achados continuam depois da busca da pergunta nos candidatos.
- Candidatos do plano por pergunta: no máximo 3 normas × 6 + 4 artigos × 2 + 3 consultas × 6 = 44 (hoje ~70 só das consultas).

Calls minhas (corrigir se discordar):
- 6 trechos por norma: valor único, sem calibrar; se o resultado ficar perto da referência, testo 4 e 10.
- Busca densa (não híbrida) dentro das normas: o filtro já restringe à norma, e a densa filtrada é o que `search_norms` usa hoje.
- O nome do ajuste segue o padrão das outras variáveis (`plano_trechos_por_norma` em `Settings`, 1 a 20).

## Medição e critério

- Desenvolvimento ampliado (97 perguntas), 3 rodadas, comparado com `plano_rerank_0.2` de `recuperacao_dev_ampliado_reforco_{1,2,3}.json` (Recall@8 0,814, MRR@8 0,785).
- Critério da spec anterior: ganho mínimo maior que a amplitude entre rodadas; MRR não cai mais de 0,01.
- Se passar: experimento `deepseek_ferramentas_plano` no conjunto final (respostas, citações, recusas pela leitura, latência) e PR com base `feat/busca-planejada`.
- A flag `BUSCA_PLANEJADA` segue desligada por padrão.
