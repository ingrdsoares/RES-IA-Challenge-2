const DAY = 24 * 60 * 60 * 1000;

const warning = (days: number) =>
  days === 0 ? 'hoje' : days === 1 ? 'amanhã' : `em ${days} dias`;

export function validityStatus(validUntil?: string | null, now = new Date()) {
  if (!validUntil) return null;
  const today = new Date(now);
  today.setHours(0, 0, 0, 0);
  const target = new Date(validUntil + 'T00:00:00');
  const diffDays = Math.round((target.getTime() - today.getTime()) / DAY);
  if (diffDays < 0) {
    const late = Math.abs(diffDays);
    return {
      state: 'expired' as const,
      label: `Expirada (venceu há ${late} dia${late === 1 ? '' : 's'})`,
      className: 'bg-rose-100 text-rose-800 border-rose-200',
      diffDays,
    };
  }
  if (diffDays <= 30) {
    return {
      state: 'warning' as const,
      label: `Atenção: vence ${warning(diffDays)} (renovação recomendada)`,
      className: 'bg-amber-100 text-amber-800 border-amber-200',
      diffDays,
    };
  }
  return {
    state: 'valid' as const,
    label: `Válida (restam ${diffDays} dias)`,
    className: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    diffDays,
  };
}
