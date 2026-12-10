import { beforeEach, expect, test, vi } from 'vitest';
import {
  ANIMADAS,
  carregarAnimacao,
  aoFalharImagem,
  escolherSrc,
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
  const buscar = vi.fn(async () => new Response(new Blob(['x'], { type: 'image/webp' })));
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

test('resposta que não é imagem é recusada e não fica em cache', async () => {
  const html = () => new Response(new Blob(['<!doctype html>'], { type: 'text/html' }));
  const buscar = vi.fn(async () => html());
  await expect(carregarAnimacao('/c.webp', buscar)).rejects.toThrow();
  await expect(carregarAnimacao('/c.webp', buscar)).rejects.toThrow();
  expect(buscar).toHaveBeenCalledTimes(2);
});

test('mostra a animação quando ela é da pose atual', () => {
  expect(
    escolherSrc({ parado: '/p.png', animado: '/a.webp', animacao: { de: '/a.webp', url: 'blob:1' } }),
  ).toBe('blob:1');
});

test('enquanto a animação não chegou, mostra o quadro parado', () => {
  expect(escolherSrc({ parado: '/p.png', animado: '/a.webp', animacao: null })).toBe('/p.png');
});

test('menos movimento mostra o quadro parado mesmo com animação carregada', () => {
  expect(
    escolherSrc({ parado: '/p.png', animado: null, animacao: { de: '/a.webp', url: 'blob:1' } }),
  ).toBe('/p.png');
});

test('ao trocar de pose, a animação antiga não aparece', () => {
  expect(
    escolherSrc({ parado: '/novo.png', animado: '/novo.webp', animacao: { de: '/velho.webp', url: 'blob:1' } }),
  ).toBe('/novo.png');
});

test('se a animação falha, volta ao quadro parado; se o quadro parado falha, usa o fallback', () => {
  expect(aoFalharImagem('blob:1', '/p.png')).toBe('parado');
  expect(aoFalharImagem('/p.png', '/p.png')).toBe('fallback');
});
