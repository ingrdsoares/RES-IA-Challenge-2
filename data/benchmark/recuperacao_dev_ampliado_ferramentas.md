# Ferramentas do plano: recuperação no desenvolvimento ampliado (07/12/2026)

Mesmas 97 perguntas de `recuperacao_dev_ampliado_reforco.md`, 3 rodadas. Referência: `plano_rerank_0.2` da calibração (busca planejada do PR #68). Novo: `plano_rerank` com as ferramentas do plano de `docs/superpowers/specs/2026-12-07-ferramentas-do-plano-design.md` (6 trechos por norma do plano, sem o corte de `SCORE_THRESHOLD`, consultas do plano só dentro das normas dele), reforço 0,2. Faixa = menor e maior valor nas 3 rodadas.

| métrica | referência 0,2 | ferramentas do plano | ganho mínimo |
|---|---|---|---|
| Recall@8 estrita | 0,814 | 0,825 | +0,010 |
| MRR@8 estrita | 0,785–0,786 | 0,827 | +0,041 |
| Recall@8 leniente | 0,814 | 0,830 | +0,015 |
| MRR@8 leniente | 0,785–0,786 | 0,827 | +0,041 |
| Recall@20 leniente | 0,835 | 0,856 | +0,021 |

- **Critério da spec atingido:** o ganho mínimo supera a amplitude entre rodadas (0 nas duas) e o MRR sobe.
- O ganho no desenvolvimento é menor que o esperado pela análise do conjunto final (12 de 16 erros com a norma certa no plano): no desenvolvimento, a referência já acertava 81%. A confirmação é no conjunto final (`deepseek_ferramentas_plano`).
- Dados: `recuperacao_dev_ampliado_ferramentas_{1,2,3}.json`. Cada rodada levou ~10 min.

## Depois das pendências da revisão (fd18de8)

Normas dos artigos nas consultas, cota de cada consulta dividida entre as normas, buscas e embeddings do plano em lote. Mesmas 97 perguntas, 3 rodadas (`recuperacao_dev_ampliado_lote_{1,2,3}.json`):

| métrica | antes | depois |
|---|---|---|
| Recall@8 leniente | 0,830 | 0,830–0,835 |
| MRR@8 leniente | 0,827 | 0,827–0,832 |
| Recall@20 leniente | 0,856 | 0,856 |

Sem regressão; a variação (uma rodada com +0,005) fica dentro da amplitude.
