import { describe, expect, it } from 'vitest';
import { validityStatus } from '../pages/validade';

const today = new Date(2026, 11, 3, 15, 30);

describe('validade da certidão', () => {
  it('avisa quando vence hoje', () => {
    expect(validityStatus('2026-12-03', today)).toMatchObject({
      state: 'warning',
      label: 'Atenção: vence hoje (renovação recomendada)',
    });
  });

  it('usa amanhã e dias no plural', () => {
    expect(validityStatus('2026-12-04', today)?.label).toBe(
      'Atenção: vence amanhã (renovação recomendada)',
    );
    expect(validityStatus('2026-12-13', today)?.label).toBe(
      'Atenção: vence em 10 dias (renovação recomendada)',
    );
  });

  it('marca expirada e válida', () => {
    expect(validityStatus('2026-12-02', today)).toMatchObject({
      state: 'expired',
      label: 'Expirada (venceu há 1 dia)',
    });
    expect(validityStatus('2027-02-01', today)).toMatchObject({
      state: 'valid',
      label: 'Válida (restam 60 dias)',
    });
    expect(validityStatus(null, today)).toBeNull();
  });
});
