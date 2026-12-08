import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const exigir = createRequire(import.meta.url);
const { indiceDoHash, hashDoIndice, proximo, anterior, escalaPara } = exigir('../../docs/apresentacao/deck.js');

test('hash → índice', () => {
  assert.equal(indiceDoHash('#3', 17), 2);
  for (const h of ['', '#', '#0', '#abc', '#/arquitetura', '#-2']) assert.equal(indiceDoHash(h, 17), 0);
  assert.equal(indiceDoHash('#999', 17), 16);
  assert.equal(hashDoIndice(0), '#1');
});

test('navegação para nas bordas', () => {
  assert.equal(proximo(16, 17), 16);
  assert.equal(anterior(0), 0);
  assert.equal(proximo(3, 17), 4);
});

test('escala mantém 16:9 inteiro', () => {
  assert.equal(escalaPara(1600, 900), 1);
  assert.equal(escalaPara(1280, 1024), 0.8);
  assert.equal(escalaPara(390, 844), 390 / 1600);
});
