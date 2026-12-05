# Busca planejada no `/rag/query` (design)

Data: 05/12/2026 · Branch de origem: `feat/recuperacao-leis-base` (PR #67)

## Intenção

Com o DeepSeek no lugar do qwen3, sobra tempo de resposta para o modelo ajudar a procurar nos documentos antes de responder. O objetivo é tornar as respostas mais precisas, fazendo a busca achar a fonte certa nas perguntas que hoje erram. Onde aplicar ficou como escolha técnica, e a escolhida foi o `/rag/query`, porque é onde o benchmark oficial mede.

## Situação atual

- O `/rag/query` faz uma busca e uma resposta (`RagService.query` → `_contexto` → `models.answer`). O modelo recebe 8 trechos e não pode procurar de novo.
- Medição de 05/12 (DeepSeek, v2 completa, PR #67): Recall@8 / MRR@8 lenientes 0,639 / 0,476 (metas 0,80 / 0,65); `artigo_esperado` 0,794 (meta 0,80); `citacao_suportada` 0,954; latência mediana 4,54 s e p95 10,0 s (metas 5 s e 15 s).
- Das 22 perguntas do `teste_ampliado` que erram no Recall@8:
  - 4 têm a fonte só no recorte completo e não estão na v2;
  - 9 esperam a LC 123 e recebem outra fonte do Simples, o que é questão de gabarito, em revisão pelo grupo em `docs/avaliacao/equivalencias-gabarito-2026-12-05.md`;
  - **9 erram de fato**: esperam LC 87, Lei 9.249, CTN, Lei 9.430, LC 116 ou EC 132, e a pergunta não cita a norma.
- A busca só tem um atalho para a lei certa quando a pergunta cita a norma ou o artigo (`chaves_normas`, `artigos_citados` → `search_norms`, `search_articles`).

## Objetivos

- Nas perguntas que não citam norma, levar a norma e o artigo prováveis para os candidatos da busca.
- Medir o ganho no conjunto de desenvolvimento (`backend/evaluation/data/ground_truth_avaliacao.jsonl`) antes de confirmar no final (`teste_ampliado_2026-11-12.jsonl`).
- Recall@8 do final subindo sem perder MRR, `artigo_esperado` ≥ 0,80, `citacao_suportada` ≥ 0,95.

## Não objetivos

- Ferramentas em várias rodadas (abordagem A) e rodada extra após a resposta (C) ficam para depois, se o B não bastar.
- Vigência das normas na base ampla, que é dado, não busca (ver Riscos).
- O especialista jurídico do Assistente, que usa o catálogo jurídico com outra coleção.
- Mudar o gabarito.

## Anti-objetivos

- **Norma inferida não pode furar a fila.** Uma norma deduzida errada não pode ocupar as primeiras posições. Ela entra como candidato, e o reranker decide pela pergunta original.
- **Falha do plano não impede a resposta.** Se o plano falhar (erro, timeout ou JSON inválido), a consulta segue como hoje.
- **Nada liga sozinho em produção.** A flag fica desligada por padrão até a medição.

## Restrições

- **LLM:** só a API do DeepSeek, com temperatura 0.
- **Prompts:** vêm do Langfuse com o label `production`, e `load_prompt` falha se faltar. O prompt novo usa um nome novo (`rag/plano-busca`). Publicá-lo em `production` não afeta nada enquanto a flag estiver desligada, mas é uma escrita no projeto compartilhado do Langfuse e pede o ok do Lucas antes.
- **Latência:** a meta oficial é mediana ≤ 5 s e p95 ≤ 15 s (`docs/avaliacao/metricas-avaliacao-rag.md`). A medição reporta a latência, e afrouxar a meta é decisão do grupo.
- **Método:** mudar uma variável por vez, calibrar no desenvolvimento e confirmar no final.

## Abordagens

- **A. Ferramentas em várias rodadas.** O modelo chama busca por termo, busca por norma e artigo e leitura de vizinho, em até 3 rodadas.
  - A favor: é a mais flexível.
  - Contra: 3 a 5 chamadas (10 a 20 s), resultado instável entre repetições, difícil de medir, e o `llm_client` não trata `tool_calls`.
- **B. Planejar e depois buscar (escolhida).** Uma chamada em JSON dá normas, artigos e consultas reformuladas, e o código roda as buscas que já existem.
  - A favor: 1 chamada a mais, previsível e mensurável. Ataca a falha medida.
  - Contra: não volta a procurar se a busca não bastar.
- **C. B com uma rodada extra após a resposta.**
  - A favor: cobre o caso em que a primeira busca não basta.
  - Contra: mais tempo e mais complexidade antes de saber se o B já resolve.

O B foi escolhido porque é o que melhora os resultados com menos risco. A escolha foi minha, e o Lucas delegou ("o que for melhor para melhorarmos os resultados").

## Desenho

### Flag

- `BUSCA_PLANEJADA` (`busca_planejada: bool = False` em `Settings`), repassada pelos dois compose e pelo `.env.example`, com padrão `false`.

### Passo de plano

- **Onde roda:** em `RagService.query`, antes de `_contexto`, com a flag ligada, depois dos filtros que já existem (esclarecimento, base vazia) e **só quando a pergunta não cita norma nem artigo**, ou seja, quando `chaves_normas` e `artigos_citados` vêm vazios. Pergunta que já cita a norma segue como hoje: economiza a chamada e a norma deduzida não concorre com a citada (decisão de quem escreveu).
- **Chamada:** `chat(..., schema=...)` em modo JSON, como `dados_faltantes`, com `max_tokens` pequeno (cerca de 300) e timeout curto.
- **Prompt:** `rag/plano-busca` no Langfuse. Pede, para uma pergunta tributária brasileira, as normas e artigos que provavelmente a respondem e até 3 consultas reformuladas no vocabulário das normas.
- **Saída:**

  ```json
  {"normas": ["LC 87/1996"], "artigos": ["art. 12 da LC 87/1996"], "consultas": ["fato gerador do ICMS na importação"]}
  ```

- **Leitura:** normas e artigos passam pelos parsers que já existem (`chaves_normas`, `artigos_citados`), que só devolvem chaves válidas e descartam o resto. Limites: até 3 normas, 4 artigos e 3 consultas.
- **Falha:** qualquer erro devolve um plano vazio, e a consulta segue como hoje.
- **Telemetria:** um span `rag.plano` no Langfuse com o plano no metadata.

### Busca com o plano (`_contexto`)

- **Normas e artigos citados na pergunta:** seguem como hoje (`citados`, na frente).
- **Normas e artigos do plano:** `search_norms` / `search_articles` com o vetor da pergunta. Os resultados entram nos **candidatos** (junto com `hibridos`), não nos `citados`. As `ausentes` do plano são descartadas, para a resposta nunca dizer que falta na base uma norma que o usuário não citou. O limiar de score (`score_threshold`) vale também para os artigos do plano, que hoje o ignoram quando vêm da pergunta (decisão de quem escreveu).
- **Consultas do plano:** cada uma ganha embedding próprio (`embed_question`) e `store.search(vetor, consulta)`. Os resultados entram nos candidatos.
- **Ordenação:** o reranker ordena todos os candidatos pela **pergunta original**. O `combinar` corta para `top_k`, como hoje.
- **Perguntas compostas:** `_por_parte` fica igual.
- **Segunda busca:** `_tentar_ampliado` (`RETRY_RECUSA`, desligado por padrão) reaproveita o mesmo plano, sem nova chamada.

### Avaliação

- **Desenvolvimento, só recuperação:** o `scripts/medir_recuperacao_qdrant.py` ganha uma camada `plano_rerank`, que chama o passo de plano e por isso precisa das chaves do DeepSeek e do Langfuse no ambiente. Compara com `rerank_norma`.
- **Conjunto de desenvolvimento:** o `ground_truth_avaliacao.jsonl` sozinho (20 perguntas com fonte) dá pouco sinal. Junta-se a ele os conjuntos de 07/11, sem nenhuma pergunta em comum com o final: `teste_final_2026-11-07`, `teste_final_v2`, `teste_final_v3`, `teste_compostas` e `teste_compostas_confirmacao`, cerca de 100 perguntas com fonte. Quem constrói confere se o mapa de fontes cobre todas; pergunta sem fonte mapeada fica de fora e entra na contagem do relatório (decisão de quem escreveu).
- **Final, completa:** com o desenvolvimento positivo, um experimento novo no `data/benchmark/experimentos-2026-12-04-deepseek.json` (`deepseek_busca_planejada`), igual a `deepseek_leis_base_indice` mais `BUSCA_PLANEJADA=true`. Mede respostas, citação, `artigo_esperado`, recusas (status e leitura) e latência.
- **Critério para propor ligar por padrão:** o Recall@8 sobe no desenvolvimento e no final mais do que a variação entre repetições. A camada `plano_rerank` roda 3 vezes, porque o plano varia, e o ganho tem de superar a diferença entre a melhor e a pior rodada. O MRR cai no máximo 0,01. Citação suportada e recusas (status e leitura) não pioram. A latência fica dentro da meta; se passar, o grupo decide (decisão de quem escreveu).

### Reforço do plano no reranker (05/12, depois da primeira medição)

- **Medição:** sem reforço, o plano acerta a norma, e o Recall@20 do desenvolvimento ampliado sobe de 0,794 para cerca de 0,83, mas o topo 8 não muda: o reranker põe o trecho da lei abaixo de FAQs e consultas que repetem a regra (`data/benchmark/recuperacao_dev_ampliado_plano.md`).
- **Decisão do Lucas (opção 1):** os trechos vindos das normas e dos artigos do plano (não os das consultas do plano) ganham `RERANK_PLANO_BOOST` somado à nota do reranker, na mesma escala do `RERANK_LEGISLATION_BOOST` (sigmoide do logit). O reforço é só para a norma deduzida da pergunta, ao contrário do reforço geral para legislação, que piorou o desenvolvimento.
- **Calibração:** o valor sai das 97 perguntas de desenvolvimento, com o mesmo plano para todos os valores de uma rodada, e é confirmado no final. Padrão `0` até a calibração.

## Riscos

- **Norma deduzida errada:** traz trechos irrelevantes. O reranker mitiga, e o desenvolvimento mostra.
- **Normas revogadas na base ampla** (Resoluções CGSN 4/2007, 10/2007, 58/2009 e 94/2011, a conferir): o plano pode até levar a mais delas. Resolver exige marcar a vigência nos dados, o que fica fora deste trabalho.
- **Variação entre repetições:** o plano pode variar mesmo com temperatura 0. A medição reporta a concordância das fontes.
- **Latência:** 1 chamada ao DeepSeek (cerca de 1 a 2 s), até 3 embeddings em CPU (cerca de 0,1 a 0,3 s cada) e o reranker com mais candidatos.

## Fica para quem constrói

- O texto do prompt `rag/plano-busca`, os limites exatos (normas, artigos, consultas, `max_tokens`, timeout) e o ponto exato no código onde o plano é passado ao `_contexto`.
- Os testes seguem o padrão do repositório: cliente do LLM e Qdrant em memória, sem rede.
