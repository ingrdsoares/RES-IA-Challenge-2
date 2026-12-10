import { beforeEach, expect, test, vi } from 'vitest';
import {
  ANIMADAS,
  carregarAnimacao,
  fontesDaPose,
  limparCacheAnimacoes,
} from '../components/mascote-fonte';

beforeEach(() => limparCacheAnimacoes());

test('pose animada aponta para o webp e para o png do primeiro quadro', () => {
  expect(fontesDaPose('acenando', false)).toEqual({
    parado: '/mascote/acenando.png',
    animado: '/mascote/acenando.webp',
  });
});

test('quem prefere menos movimento fica no png', () => {
  expect(fontesDaPose('acenando', true)).toEqual({
    parado: '/mascote/acenando.png',
    animado: null,
  });
});

test('lendo usa a animação do tablet', () => {
  expect(fontesDaPose('lendo', false)).toEqual({
    parado: '/mascote/tablet.png',
    animado: '/mascote/tablet.webp',
  });
});

test('poses novas são animadas', () => {
  for (const pose of ['cadastro', 'leao', 'quadro'] as const) {
    expect(ANIMADAS).toContain(pose);
  }
});

test('a mesma animação é baixada uma vez só', async () => {
  const buscar = vi.fn(async () => new Response(new Blob(['x'])));
  await Promise.all([
    carregarAnimacao('/a.webp', buscar),
    carregarAnimacao('/a.webp', buscar),
  ]);
  expect(buscar).toHaveBeenCalledTimes(1);
});

test('download que falhou não fica em cache', async () => {
  const buscar = vi.fn(async () => new Response(null, { status: 404 }));
  await expect(carregarAnimacao('/b.webp', buscar)).rejects.toThrow();
  await expect(carregarAnimacao('/b.webp', buscar)).rejects.toThrow();
  expect(buscar).toHaveBeenCalledTimes(2);
});
