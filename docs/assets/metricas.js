/*
 * Números da banca: a apresentação e a landing leem este arquivo.
 *
 * Para atualizar:
 * 1. Troque `valor` de cada métrica pelo número final (fração para percentuais: 0.962 = 96,2%).
 *    Use null para uma métrica sem medição: o cartão mostra "N/D".
 * 2. Atualize `atualizado_em` e `conjunto`.
 * 3. Com os números finais, ponha `provisorio: false`. A faixa "Valores provisórios" some
 *    e o link "Baixar PDF" aparece; gere o PDF com `node scripts/gerar-pdf-apresentacao.mjs`.
 *
 * O selo "Meta atingida" é calculado de valor × meta × sentido; não há como marcá-lo à mão.
 * `escala` é o fim da barra (padrão 1).
 *
 * Valores provisórios (07/12): PR #70, conjunto final, coluna "+ paralelo";
 * recusa fora do acervo e esclarecimento: PR #66.
 */
window.METRICAS = {
  atualizado_em: '2026-12-07',
  provisorio: true,
  conjunto: 'teste_ampliado (81 perguntas × 3)',
  metricas: [
    { id: 'citacao', nome: 'Citação suportada', valor: 0.962, meta: 0.95, sentido: 'maior', formato: 'percentual' },
    { id: 'recall8', nome: 'Recall@8 (leniente)', valor: 0.771, meta: 0.8, sentido: 'maior', formato: 'decimal' },
    { id: 'mrr8', nome: 'MRR@8 (leniente)', valor: 0.667, meta: 0.65, sentido: 'maior', formato: 'decimal' },
    { id: 'artigo', nome: 'Artigo esperado', valor: 0.897, meta: 0.8, sentido: 'maior', formato: 'percentual' },
    { id: 'recusa_fora', nome: 'Recusa fora do acervo', valor: 0.9, meta: 1, sentido: 'maior', formato: 'percentual' },
    { id: 'recusa_indevida', nome: 'Recusa indevida', valor: 0.033, meta: 0.05, sentido: 'menor', formato: 'percentual', escala: 0.2 },
    { id: 'esclarecimento', nome: 'Esclarecimento correto', valor: 0.933, meta: 0.8, sentido: 'maior', formato: 'percentual' },
    { id: 'latencia_mediana', nome: 'Latência mediana', valor: 6.6, meta: 7, sentido: 'menor', formato: 'segundos', escala: 10 },
    { id: 'latencia_p95', nome: 'Latência p95', valor: 12.9, meta: 15, sentido: 'menor', formato: 'segundos', escala: 20 },
  ],
};
