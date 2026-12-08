# Busca planejada com reforço no reranker: calibração no desenvolvimento ampliado (05/12/2026)

Mesmas 97 perguntas de `recuperacao_dev_ampliado_plano.md`. Em cada rodada o plano do `deepseek-chat` é pedido uma vez por pergunta e reaproveitado por todos os valores de `RERANK_PLANO_BOOST`; o reforço soma ao sigmoide da nota do reranker só nos trechos que vieram das normas e artigos do plano (não das consultas do plano). `rerank_norma` é a busca atual. Faixa = menor e maior valor nas 3 rodadas; topo 8, salvo indicação.

| camada | Recall@8 estrita | MRR@8 estrita | Recall@8 leniente | MRR@8 leniente | Recall@20 leniente |
|---|---|---|---|---|---|
| rerank_norma | 0,696 | 0,558 | 0,732 | 0,572 | 0,794 |
| reforço 0 (plano sem reforço) | 0,701–0,711 | 0,562–0,563 | 0,732–0,742 | 0,573–0,576 | 0,825–0,830 |
| reforço 0,05 | 0,737–0,747 | 0,697–0,698 | 0,758–0,768 | 0,704–0,706 | 0,825–0,830 |
| reforço 0,1 | 0,778–0,789 | 0,736–0,738 | 0,778–0,789 | 0,738–0,739 | 0,835 |
| **reforço 0,2** | **0,814** | **0,785–0,786** | **0,814** | **0,785–0,786** | 0,835 |
| reforço 0,3 | 0,820 | 0,786–0,787 | 0,820 | 0,786–0,787 | 0,845–0,851 |

Ganho mínimo sobre `rerank_norma` e amplitude entre rodadas, topo 8:

| reforço | Recall estrita | MRR estrita | Recall leniente | MRR leniente |
|---|---|---|---|---|
| 0 | +0,005 (amp. 0,010) | +0,004 (0,001) | +0,000 (0,010) | +0,001 (0,003) |
| 0,05 | +0,041 (0,010) | +0,139 (0,001) | +0,026 (0,010) | +0,132 (0,002) |
| 0,1 | +0,083 (0,010) | +0,178 (0,002) | +0,046 (0,010) | +0,166 (0,001) |
| 0,2 | +0,119 (0,000) | +0,227 (0,000) | +0,082 (0,000) | +0,213 (0,000) |
| 0,3 | +0,124 (0,000) | +0,228 (0,001) | +0,088 (0,000) | +0,214 (0,001) |

- **Critério da spec atingido a partir de 0,05:** o ganho mínimo supera a amplitude entre rodadas e o MRR sobe em vez de cair.
- **Valor escolhido: 0,2.** De 0,2 para 0,3 o Recall@8 sobe só 0,006 e o MRR 0,001 (platô); fica o menor valor do platô, que é também o único sem variação entre rodadas. No topo 3 (rodada 1) o Recall estrito chega a 0,768.
- **Limite desta medição:** o valor foi escolhido nestas 97 perguntas. Só vale depois de confirmado no conjunto final (`teste_ampliado_2026-11-12`), com respostas, citações, recusas e latência (experimento `deepseek_busca_planejada`).
- Dados: `recuperacao_dev_ampliado_reforco_{1,2,3}.json`. Cada rodada levou ~33 min (5 passagens do reranker por pergunta).
