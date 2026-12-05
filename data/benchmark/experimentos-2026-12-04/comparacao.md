# Comparação dos experimentos (linha de base: `deepseek_final_guardrails`)

Legenda: ✓ atinge a meta (§3.1 de metricas-avaliacao-rag.md), ✗ não atinge; ROUGE-L e BERTScore: ✓ = não piorou em relação à linha de base. Entre parênteses, a diferença para a linha de base. `n/d` = precisa de revisão humana (revisao_independente.xlsx) ou não foi medido. Recusa indevida aqui é automática (status do RAG), indício a confirmar na revisão. Clarify e falso positivo contam tentativas (perguntas x repetições).

## Todos os casos

| Experimento | Perguntas | Respostas boas | Erradas | Recusa indevida | Recusa fora do acervo | ROUGE-L | BERTScore | artigo_esperado | citacao_suportada | Clarify (acerto) | Falso positivo | Recall@8 estrito | MRR estrito | Recall@8 leniente | MRR leniente | Latência mediana (s) | Latência p95 (s) | Concordância resposta | Concordância fontes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| meta |  |  | 0 | ≤5% | 100% | ≥ base | ≥ base | ≥0,80 | ≥0,95 | ≥80% | 0 |  |  | ≥0,80 | ≥0,65 | ≤5 s | ≤15 s | ≥90% | 100% |
| deepseek_detector_retry | 81 | n/d | n/d | 5/183 ✓ (+0,027) | 26/30 ✗ (+0,667) | 0,153 ✗ (-0,003) | 0,567 ✗ (-0,021) | 0,768 ✗ (+0,000) | 0,954 ✓ (+0,022) | 28/30 ✓ (+0,033) | 5/183 ✗ (+0,005) | 0,557 (+0,000) | 0,432 (+0,000) | 0,623 ✗ (+0,000) | 0,473 ✗ (+0,000) | 4,942 ✓ (+0,770) | 9,895 ✓ (+0,716) | 0,502 ✗ (+0,115) | 0,979 ✗ (-0,016) |
| **deepseek_final_guardrails** | 81 | n/d | n/d | 0/183 ✓ | 6/30 ✗ | 0,156 | 0,588 | 0,768 ✗ | 0,932 ✗ | 27/30 ✓ | 4/183 ✗ | 0,557 | 0,432 | 0,623 ✗ | 0,473 ✗ | 4,173 ✓ | 9,179 ✓ | 0,387 ✗ | 0,996 ✗ |

## Sem os casos com `fonte_so_no_recorte_completo`

| Experimento | Perguntas | Respostas boas | Erradas | Recusa indevida | Recusa fora do acervo | ROUGE-L | BERTScore | artigo_esperado | citacao_suportada | Clarify (acerto) | Falso positivo | Recall@8 estrito | MRR estrito | Recall@8 leniente | MRR leniente | Latência mediana (s) | Latência p95 (s) | Concordância resposta | Concordância fontes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| meta |  |  | 0 | ≤5% | 100% | ≥ base | ≥ base | ≥0,80 | ≥0,95 | ≥80% | 0 |  |  | ≥0,80 | ≥0,65 | ≤5 s | ≤15 s | ≥90% | 100% |
| deepseek_detector_retry | 74 | n/d | n/d | 2/162 ✓ (+0,012) | 26/30 ✗ (+0,667) | 0,154 ✗ (-0,002) | 0,565 ✗ (-0,020) | 0,758 ✗ (+0,000) | 0,955 ✓ (+0,025) | 28/30 ✓ (+0,033) | 4/162 ✗ (+0,000) | 0,574 (+0,000) | 0,441 (+0,000) | 0,648 ✗ (+0,000) | 0,488 ✗ (+0,000) | 4,974 ✓ (+0,705) | 9,699 ✓ (+0,507) | 0,509 ✗ (+0,117) | 0,982 ✗ (-0,014) |
| **deepseek_final_guardrails** | 74 | n/d | n/d | 0/162 ✓ | 6/30 ✗ | 0,156 | 0,585 | 0,758 ✗ | 0,931 ✗ | 27/30 ✓ | 4/162 ✗ | 0,574 | 0,441 | 0,648 ✗ | 0,488 ✗ | 4,269 ✓ | 9,192 ✓ | 0,392 ✗ | 0,995 ✗ |
