# Plano em paralelo com a busca da pergunta: latência (07/12/2026)

Mudança: a chamada do plano ao DeepSeek corre numa thread enquanto a pergunta é embutida e buscada (`perf(rag): plano do DeepSeek em paralelo com a busca da pergunta`). A busca não muda; só a ordem no tempo.

## A/B intercalado da etapa de busca

24 perguntas sem norma citada do conjunto final; cada pergunta roda nos dois modos, com a ordem alternada, para tirar a deriva do DeepSeek. Mede embedding + plano + `_contexto` (sem a resposta). Script: `tempo_paralelo.py` (fora do repositório).

| | mediana | máximo |
|---|---|---|
| plano em sequência | 4,21 s | 8,22 s |
| plano em paralelo | 4,11 s | 6,36 s |

Ganho pareado por pergunta: mediana **0,47 s** (de −0,59 a +2,31 s).

## Conjunto final (81 perguntas × 3)

`deepseek_plano_paralelo` contra `deepseek_ferramentas_plano_lote`, mesmo env, mesmo dia:

| | `_lote` | paralelo |
|---|---|---|
| latência mediana | 6,92 s | 6,60 s |
| latência p95 | 13,35 s | 12,94 s |
| perguntas com plano (228): mediana / p95 | 6,99 / 13,49 s | 6,76 / 12,95 s |
| perguntas com norma citada (15, sem plano): mediana / p95 | 3,85 / 5,59 s | 4,22 / 8,69 s |
| artigo_esperado | 0,902 | 0,897 |
| citacao_suportada | 0,966 | 0,962 |
| recusa indevida | 7/183 | 6/183 |
| recusa fora do acervo | 27/30 | 27/30 |
| esclarecimento: falso positivo | 2/183 | 5/183 |
| Recall@8 / MRR@8 leniente | 0,754 / 0,643 | 0,771 / 0,667 |

- As perguntas com norma citada não passam pelo plano e ficaram mais lentas (+0,37 s): o DeepSeek estava mais lento nesta execução. Mesmo assim, as perguntas com plano ficaram 0,23 s mais rápidas, de acordo com o A/B.
- Recall e MRR: o código da busca é o mesmo nas duas; a diferença é a variação do plano entre execuções (uma medição só da recuperação por experimento). Dá a ordem da variação dessa medição: cerca de ±0,02.
- Falsos positivos de esclarecimento: os 5 vêm do guardrail de texto, quando a resposta do DeepSeek pede dados (`ct02` já aparecia antes). Não dependem da busca.
- Mediana dentro da meta nova de 7 s (era 5 s até 07/12/2026; PR #71), com 0,4 s de folga.
