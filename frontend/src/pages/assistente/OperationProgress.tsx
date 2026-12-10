import { describeProgress, type OperationDetail } from './operacao';
import { Mascote } from '../../components/Mascote';

const MARK = { done: '✓', running: '…', failed: '✕' } as const;
const STATE_TEXT = { done: 'concluída', running: 'em andamento', failed: 'falhou' } as const;

export function OperationProgress({
  operation,
  slow,
  onKeepWaiting,
  onStopWaiting,
}: {
  operation: OperationDetail | null;
  slow: boolean;
  onKeepWaiting: () => void;
  onStopWaiting: () => void;
}) {
  const items = describeProgress(operation);
  return (
    <div
      role="status"
      aria-label="Andamento da consulta"
      aria-live="polite"
      className="operation-progress space-y-2 text-sm text-link"
    >
      <Mascote pose={slow ? 'paciente' : 'lendo'} size={84} className="operation-mascote" />
      {items.length ? (
        <ol className="space-y-1">
          {items.map((item) => (
            <li key={item.name} className={item.state === 'done' ? 'text-ink-muted' : undefined}>
              <span aria-hidden>{MARK[item.state]} </span>
              {item.label}
              <span className="sr-only"> ({STATE_TEXT[item.state]})</span>
            </li>
          ))}
        </ol>
      ) : (
        <p>Na fila para processamento…</p>
      )}
      {slow && (
        <div className="notice space-y-2 text-ink">
          <p>Está demorando mais que o normal.</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="secondary" onClick={onKeepWaiting}>
              Continuar aguardando
            </button>
            <button type="button" className="secondary" onClick={onStopWaiting}>
              Parar de aguardar
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
