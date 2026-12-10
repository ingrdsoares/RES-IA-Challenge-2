import { useEffect, useState, type ReactNode } from 'react';

/**
 * Capivara do Sócio Digital.
 *
 * As imagens ficam em `public/mascote/`:
 * - `<pose>.png`  quadro parado (sempre presente);
 * - `<pose>.webp` versão animada, só para as poses em ANIMADAS.
 *
 * Quem prefere menos movimento (prefers-reduced-motion) recebe o PNG parado.
 * Se a imagem não existir, o componente mostra `fallback` (ou nada), para a
 * interface nunca quebrar enquanto as artes não forem publicadas.
 */
export type Pose =
  | 'acenando' // boas-vindas do assistente e do cadastro
  | 'lendo' // consulta em andamento
  | 'paciente' // consulta demorando
  | 'tablet' // landing
  | 'pasta' // tela de acesso
  | 'relaxando' // nada pendente
  | 'lupa' // busca sem resultado
  | 'comemorando'; // tarefa concluída

const ANIMADAS: readonly Pose[] = ['acenando', 'lendo', 'paciente', 'comemorando'];

function usePrefersReducedMotion() {
  const query = '(prefers-reduced-motion: reduce)';
  const [reduce, setReduce] = useState(
    () => typeof window !== 'undefined' && !!window.matchMedia?.(query).matches,
  );
  useEffect(() => {
    const media = window.matchMedia?.(query);
    if (!media) return;
    const sync = () => setReduce(media.matches);
    media.addEventListener('change', sync);
    return () => media.removeEventListener('change', sync);
  }, []);
  return reduce;
}

export function Mascote({
  pose,
  size = 120,
  className = '',
  fallback = null,
}: {
  pose: Pose;
  size?: number;
  className?: string;
  fallback?: ReactNode;
}) {
  const reduce = usePrefersReducedMotion();
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [pose]);
  if (failed) return <>{fallback}</>;
  const animated = ANIMADAS.includes(pose) && !reduce;
  return (
    <img
      className={('mascote ' + className).trim()}
      src={`/mascote/${pose}.${animated ? 'webp' : 'png'}`}
      width={size}
      height={size}
      alt=""
      aria-hidden="true"
      decoding="async"
      draggable={false}
      onError={() => setFailed(true)}
    />
  );
}

/** Estado vazio com a capivara ao lado do texto. */
export function EstadoVazio({
  pose,
  children,
  className = '',
}: {
  pose: Pose;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={('estado-vazio ' + className).trim()} role="status">
      <Mascote pose={pose} size={88} />
      <div>{children}</div>
    </div>
  );
}
