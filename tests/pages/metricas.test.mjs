import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const exigir = createRequire(import.meta.url);
const { statusMetrica, formatarValor, formatarMeta, posicaoBarra } = exigir('../../docs/assets/metricas-cards.js');

function carregarDados() {
  const contexto = { window: {} };
  vm.runInNewContext(readFileSync(new URL('../../docs/assets/metricas.js', import.meta.url), 'utf8'), contexto);
  return contexto.window.METRICAS;
}

test('status calculado pelo sentido', () => {
  assert.equal(statusMetrica({ valor: 0.962, meta: 0.95, sentido: 'maior' }), 'ok');
  assert.equal(statusMetrica({ valor: 0.95, meta: 0.95, sentido: 'maior' }), 'ok');
  assert.equal(statusMetrica({ valor: 0.9, meta: 1, sentido: 'maior' }), 'abaixo');
  assert.equal(statusMetrica({ valor: 6.6, meta: 7, sentido: 'menor' }), 'ok');
  assert.equal(statusMetrica({ valor: 12.9, meta: 7, sentido: 'menor' }), 'abaixo');
  assert.equal(statusMetrica({ valor: null, meta: 0.8, sentido: 'maior' }), 'nd');
});

test('formato brasileiro', () => {
  assert.equal(formatarValor({ valor: 0.962, formato: 'percentual' }), '96,2%');
  assert.equal(formatarValor({ valor: 0.771, formato: 'decimal' }), '0,771');
  assert.equal(formatarValor({ valor: 6.6, formato: 'segundos' }), '6,6 s');
  assert.equal(formatarValor({ valor: null, formato: 'decimal' }), 'N/D');
  assert.equal(formatarMeta({ meta: 0.95, sentido: 'maior', formato: 'percentual' }), 'meta ≥ 95%');
  assert.equal(formatarMeta({ meta: 7, sentido: 'menor', formato: 'segundos' }), 'meta ≤ 7 s');
});

test('barra cortada em 0..1', () => {
  assert.deepEqual(posicaoBarra({ valor: 6.6, meta: 7, escala: 10 }), { valor: 0.66, meta: 0.7 });
  assert.deepEqual(posicaoBarra({ valor: 30, meta: 15, escala: 20 }), { valor: 1, meta: 0.75 });
  assert.deepEqual(posicaoBarra({ valor: 0.5, meta: 0.8 }), { valor: 0.5, meta: 0.8 });
});

test('dados reais completos e coerentes', () => {
  const dados = carregarDados();
  assert.equal(dados.provisorio, true);
  assert.deepEqual(Array.from(dados.metricas, (m) => m.id), ['citacao', 'recall8', 'mrr8', 'artigo',
    'recusa_fora', 'recusa_indevida', 'esclarecimento', 'latencia_mediana', 'latencia_p95']);
  for (const m of dados.metricas) assert.ok(['maior', 'menor'].includes(m.sentido) && m.nome && m.formato);
});
