/**
 * Arquivos da capivara em `public/mascote/`:
 * - `<pose>.png`  primeiro quadro da animação (parado, mesmo enquadramento do WebP);
 * - `<pose>.webp` animação que toca uma vez e para no último quadro.
 * Gerados pelo pipeline descrito em `public/mascote/README.md`.
 */
export type Pose =
  | 'acenando' // boas-vindas do assistente
  | 'lendo' // consulta em andamento (usa a animação do tablet)
  | 'paciente' // consulta demorando
  | 'tablet' // landing
  | 'pasta' // tela de acesso
  | 'relaxando' // nada pendente
  | 'lupa' // busca sem resultado
  | 'comemorando' // tarefa concluída
  | 'cadastro' // cadastro da empresa
  | 'leao' // situação fiscal vazia
  | 'quadro'; // tarefas e obrigações vazias

/** Poses que reaproveitam os arquivos de outra. */
const ARQUIVO_DE: Partial<Record<Pose, Pose>> = { lendo: 'tablet' };

export const ANIMADAS: readonly Pose[] = [
  'acenando',
  'lendo',
  'paciente',
  'tablet',
  'pasta',
  'relaxando',
  'lupa',
  'comemorando',
  'cadastro',
  'leao',
  'quadro',
];

export function fontesDaPose(
  pose: Pose,
  reduzirMovimento: boolean,
): { parado: string; animado: string | null } {
  const arquivo = ARQUIVO_DE[pose] ?? pose;
  const animado = !reduzirMovimento && ANIMADAS.includes(pose);
  return {
    parado: `/mascote/${arquivo}.png`,
    animado: animado ? `/mascote/${arquivo}.webp` : null,
  };
}

const cache = new Map<string, Promise<Blob>>();

/**
 * Baixa a animação uma vez por URL. Cada exibição cria seu próprio object URL a partir do
 * blob, o que faz o navegador recomeçar o gesto sem baixar de novo.
 */
export function carregarAnimacao(
  url: string,
  buscar: (url: string) => Promise<Response> = (u) => fetch(u),
): Promise<Blob> {
  const existente = cache.get(url);
  if (existente) return existente;
  const promessa = buscar(url).then((resposta) => {
    if (!resposta.ok) throw new Error(`mascote: ${url} respondeu ${resposta.status}`);
    return resposta.blob();
  }).then((blob) => {
    // O nginx responde index.html (200) para arquivo que não existe: isso não é animação.
    if (!blob.type.startsWith('image/')) throw new Error(`mascote: ${url} não é imagem (${blob.type})`);
    return blob;
  });
  cache.set(url, promessa);
  promessa.catch(() => cache.delete(url));
  return promessa;
}

/** Animação carregada: o object URL e de qual arquivo ele veio. */
export type AnimacaoCarregada = { de: string; url: string };

/**
 * O que a `<img>` mostra: a animação só se ela for do arquivo pedido agora (ao trocar de pose,
 * a antiga não aparece nem por um instante); senão, o quadro parado.
 */
export function escolherSrc({
  parado,
  animado,
  animacao,
}: {
  parado: string;
  animado: string | null;
  animacao: AnimacaoCarregada | null;
}): string {
  return animacao && animado && animacao.de === animado ? animacao.url : parado;
}

/** Se a imagem falhar: a animação volta ao quadro parado; o quadro parado vai para o fallback. */
export function aoFalharImagem(srcAtual: string, parado: string): 'parado' | 'fallback' {
  return srcAtual === parado ? 'fallback' : 'parado';
}

/** Só para testes. */
export function limparCacheAnimacoes(): void {
  cache.clear();
}
