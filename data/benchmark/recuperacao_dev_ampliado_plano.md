# Busca planejada: recuperação no desenvolvimento ampliado (05/12/2026)

97 perguntas com fonte (`ground_truth_avaliacao` + `teste_final` v1/v2/v3 + `teste_compostas` + confirmação), `knowledge_base_v2`, reranker bge-reranker-v2-m3, plano pelo `deepseek-chat` (prompt `rag/plano-busca` v1). `rerank_norma` é a busca atual; `plano_rerank` soma os achados do plano aos candidatos do reranker. Topo 8:

| camada | recall_estrita | mrr_estrita | recall_estrita_leniente | mrr_estrita_leniente |
|---|---|---|---|---|
| base (sem plano) | 0.696 | 0.558 | 0.732 | 0.572 |
| rodada 1: rerank_norma | 0.696 | 0.558 | 0.732 | 0.572 |
| rodada 1: plano_rerank | 0.696 | 0.559 | 0.727 | 0.572 |
| rodada 2: rerank_norma | 0.696 | 0.558 | 0.732 | 0.572 |
| rodada 2: plano_rerank | 0.701 | 0.562 | 0.732 | 0.573 |
| rodada 3: rerank_norma | 0.696 | 0.558 | 0.732 | 0.572 |
| rodada 3: plano_rerank | 0.711 | 0.562 | 0.742 | 0.575 |

| Recall leniente | rerank_norma | plano_rerank (rodadas 1 / 2 / 3) |
|---|---|---|
| topo 8 | 0,732 | 0,727 / 0,732 / 0,742 |
| topo 20 | 0,794 | 0,825 / 0,830 / 0,830 |

- **Critério da spec não atingido:** no topo 8, o ganho mínimo sobre `rerank_norma` (−0,005 leniente; 0,000 estrita) não supera a amplitude entre rodadas (0,015). O MRR não cai.
- **Plano:** 69 das 97 perguntas (as outras 28 citam norma ou artigo). As normas do plano coincidem nas 3 rodadas em 53 das 69.
- **Por que não sobe no topo 8:** nas 26 perguntas que erram, o plano aponta a norma esperada em quase todas (LC 87 para o ICMS, Lei 9.249 para a presunção, LC 116 para o ISS, Lei 9.430 para os trimestres do IRPJ). O trecho entra nos candidatos e sobe no topo 20 (+0,03 a +0,04), mas o reranker o ordena abaixo de FAQs e consultas que repetem a regra.
- **Por pergunta (todas as rodadas):** ganham `t01_iss_base_calculo` e `s03_retencao_apuracao` (e `q07`, `f01` em parte); perdem `c02_limites_me_mei` e `c03_prazos_defis_dasn`.
