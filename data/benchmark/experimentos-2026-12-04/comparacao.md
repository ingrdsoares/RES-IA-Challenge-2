# Comparação dos experimentos (linha de base: `deepseek_final_guardrails`)

Legenda: ✓ atinge a meta (§3.1 de metricas-avaliacao-rag.md), ✗ não atinge; ROUGE-L e BERTScore: ✓ = não piorou em relação à linha de base. Entre parênteses, a diferença para a linha de base. `n/d` = precisa de revisão humana (revisao_independente.xlsx) ou não foi medido. Recusa indevida aqui é automática (status do RAG), indício a confirmar na revisão. Clarify e falso positivo contam tentativas (perguntas x repetições).

## Todos os casos

| Experimento | Perguntas | Respostas boas | Erradas | Recusa indevida | Recusa fora do acervo | ROUGE-L | BERTScore | artigo_esperado | citacao_suportada | Clarify (acerto) | Falso positivo | Recall@8 estrito | MRR estrito | Recall@8 leniente | MRR leniente | Latência mediana (s) | Latência p95 (s) | Concordância resposta | Concordância fontes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| meta |  |  | 0 | ≤5% | 100% | ≥ base | ≥ base | ≥0,80 | ≥0,95 | ≥80% | 0 |  |  | ≥0,80 | ≥0,65 | ≤5 s | ≤15 s | ≥90% | 100% |
| deepseek_busca_planejada | 81 | n/d | n/d | 7/183 ✓ (+0,038) | 26/29 ✗ (+0,697) | 0,162 ✓ (+0,006) | 0,574 ✗ (-0,014) | 0,879 ✓ (+0,111) | 0,971 ✓ (+0,040) | 28/30 ✓ (+0,033) | 3/183 ✗ (-0,005) | 0,689 (+0,131) | 0,598 (+0,167) | 0,721 ✗ (+0,098) | 0,620 ✗ (+0,147) | 7,672 ✗ (+3,500) | 16,700 ✗ (+7,520) | 0,467 ✗ (+0,080) | 0,885 ✗ (-0,111) |
| deepseek_detector_retry | 81 | n/d | n/d | 5/183 ✓ (+0,027) | 26/30 ✗ (+0,667) | 0,153 ✗ (-0,003) | 0,567 ✗ (-0,021) | 0,768 ✗ (+0,000) | 0,954 ✓ (+0,022) | 28/30 ✓ (+0,033) | 5/183 ✗ (+0,005) | 0,557 (+0,000) | 0,432 (+0,000) | 0,623 ✗ (+0,000) | 0,473 ✗ (+0,000) | 4,942 ✓ (+0,770) | 9,895 ✓ (+0,716) | 0,502 ✗ (+0,115) | 0,979 ✗ (-0,016) |
| **deepseek_final_guardrails** | 81 | n/d | n/d | 0/183 ✓ | 6/30 ✗ | 0,156 | 0,588 | 0,768 ✗ | 0,932 ✗ | 27/30 ✓ | 4/183 ✗ | 0,557 | 0,432 | 0,623 ✗ | 0,473 ✗ | 4,173 ✓ | 9,179 ✓ | 0,387 ✗ | 0,996 ✗ |
| deepseek_leis_base | 81 | n/d | n/d | 6/183 ✓ (+0,033) | 27/30 ✗ (+0,700) | 0,152 ✗ (-0,004) | 0,566 ✗ (-0,022) | 0,790 ✗ (+0,022) | 0,954 ✓ (+0,022) | 27/30 ✓ (+0,000) | 6/183 ✗ (+0,011) | 0,590 (+0,033) | 0,437 (+0,005) | 0,639 ✗ (+0,016) | 0,476 ✗ (+0,003) | 5,277 ✗ (+1,105) | 14,873 ✓ (+5,694) | 0,481 ✗ (+0,095) | 0,979 ✗ (-0,016) |
| deepseek_leis_base_indice | 81 | n/d | n/d | 8/183 ✓ (+0,044) | 27/30 ✗ (+0,700) | 0,154 ✗ (-0,003) | 0,565 ✗ (-0,024) | 0,794 ✗ (+0,026) | 0,954 ✓ (+0,022) | 27/30 ✓ (+0,000) | 4/183 ✗ (+0,000) | 0,590 (+0,033) | 0,437 (+0,005) | 0,639 ✗ (+0,016) | 0,476 ✗ (+0,003) | 4,535 ✓ (+0,362) | 10,016 ✓ (+0,837) | 0,519 ✗ (+0,132) | 0,984 ✗ (-0,012) |

## Sem os casos com `fonte_so_no_recorte_completo`

| Experimento | Perguntas | Respostas boas | Erradas | Recusa indevida | Recusa fora do acervo | ROUGE-L | BERTScore | artigo_esperado | citacao_suportada | Clarify (acerto) | Falso positivo | Recall@8 estrito | MRR estrito | Recall@8 leniente | MRR leniente | Latência mediana (s) | Latência p95 (s) | Concordância resposta | Concordância fontes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| meta |  |  | 0 | ≤5% | 100% | ≥ base | ≥ base | ≥0,80 | ≥0,95 | ≥80% | 0 |  |  | ≥0,80 | ≥0,65 | ≤5 s | ≤15 s | ≥90% | 100% |
| deepseek_busca_planejada | 74 | n/d | n/d | 4/162 ✓ (+0,025) | 26/29 ✗ (+0,697) | 0,164 ✓ (+0,007) | 0,573 ✗ (-0,012) | 0,880 ✓ (+0,122) | 0,972 ✓ (+0,041) | 28/30 ✓ (+0,033) | 3/162 ✗ (-0,006) | 0,722 (+0,148) | 0,630 (+0,188) | 0,759 ✗ (+0,111) | 0,654 ✓ (+0,166) | 7,747 ✗ (+3,478) | 13,408 ✓ (+4,215) | 0,466 ✗ (+0,074) | 0,874 ✗ (-0,122) |
| deepseek_detector_retry | 74 | n/d | n/d | 2/162 ✓ (+0,012) | 26/30 ✗ (+0,667) | 0,154 ✗ (-0,002) | 0,565 ✗ (-0,020) | 0,758 ✗ (+0,000) | 0,955 ✓ (+0,025) | 28/30 ✓ (+0,033) | 4/162 ✗ (+0,000) | 0,574 (+0,000) | 0,441 (+0,000) | 0,648 ✗ (+0,000) | 0,488 ✗ (+0,000) | 4,974 ✓ (+0,705) | 9,699 ✓ (+0,507) | 0,509 ✗ (+0,117) | 0,982 ✗ (-0,014) |
| **deepseek_final_guardrails** | 74 | n/d | n/d | 0/162 ✓ | 6/30 ✗ | 0,156 | 0,585 | 0,758 ✗ | 0,931 ✗ | 27/30 ✓ | 4/162 ✗ | 0,574 | 0,441 | 0,648 ✗ | 0,488 ✗ | 4,269 ✓ | 9,192 ✓ | 0,392 ✗ | 0,995 ✗ |
| deepseek_leis_base | 74 | n/d | n/d | 3/162 ✓ (+0,019) | 27/30 ✗ (+0,700) | 0,153 ✗ (-0,003) | 0,564 ✗ (-0,021) | 0,782 ✗ (+0,024) | 0,955 ✓ (+0,024) | 27/30 ✓ (+0,000) | 5/162 ✗ (+0,006) | 0,611 (+0,037) | 0,447 (+0,006) | 0,667 ✗ (+0,019) | 0,492 ✗ (+0,004) | 5,266 ✗ (+0,997) | 13,458 ✓ (+4,265) | 0,482 ✗ (+0,090) | 0,982 ✗ (-0,014) |
| deepseek_leis_base_indice | 74 | n/d | n/d | 5/162 ✓ (+0,031) | 27/30 ✗ (+0,700) | 0,154 ✗ (-0,002) | 0,563 ✗ (-0,022) | 0,787 ✗ (+0,029) | 0,952 ✓ (+0,021) | 27/30 ✓ (+0,000) | 4/162 ✗ (+0,000) | 0,611 (+0,037) | 0,447 (+0,006) | 0,667 ✗ (+0,019) | 0,492 ✗ (+0,004) | 4,605 ✓ (+0,336) | 10,465 ✓ (+1,272) | 0,523 ✗ (+0,131) | 0,982 ✗ (-0,014) |
