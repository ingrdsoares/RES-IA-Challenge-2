import { useEffect, useState, type ReactNode } from 'react';
import {
  aoFalharImagem,
  carregarAnimacao,
  escolherSrc,
  fontesDaPose,
  type AnimacaoCarregada,
  type Pose,
} from './mascote-fonte';

export type { Pose } from './mascote-fonte';

/**
 * Capivara do Sócio Digital.
 *
 * Mostra o primeiro quadro parado na hora e, quando a animação termina de baixar, troca para
 * ela. O gesto toca uma vez e para no último quadro; a cada montagem ele recomeça.
 * Quem prefere menos movimento (prefers-reduced-motion) fica no quadro parado. Se a animação
 * falhar, fica o quadro parado; se o quadro parado falhar, aparece `fallback` (ou nada).
 */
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
  const { parado, animado } = fontesDaPose(pose, reduce);
  const [animacao, setAnimacao] = useState<AnimacaoCarregada | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => setFailed(false), [pose]);

  useEffect(() => {
    setAnimacao(null);
    if (!animado) return;
    let ativo = true;
    let url: string | null = null;
    carregarAnimacao(animado)
      .then((blob) => {
        if (!ativo) return;
        url = URL.createObjectURL(blob);
        setAnimacao({ de: animado, url });
      })
      .catch(() => {
        // Sem animação: fica o quadro parado.
      });
    return () => {
      ativo = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [animado]);

  if (failed) return <>{fallback}</>;
  const src = escolherSrc({ parado, animado, animacao });
  return (
    <img
      className={('mascote ' + className).trim()}
      src={src}
      width={size}
      height={size}
      alt=""
      aria-hidden="true"
      decoding="async"
      draggable={false}
      onError={() => {
        if (aoFalharImagem(src, parado) === 'fallback') setFailed(true);
        else setAnimacao(null);
      }}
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
      <span className="estado-vazio-circulo">
        <Mascote pose={pose} size={88} />
      </span>
      <div>{children}</div>
    </div>
  );
}
