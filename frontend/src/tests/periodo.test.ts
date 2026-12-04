import { describe, expect, it } from 'vitest';
import { periodDigits, periodFromDigits } from '../components/PeriodInput';

describe('competência digitada como MM/AAAA', () => {
  it('converte os dígitos digitados para AAAA-MM', () => {
    expect(periodFromDigits('112026')).toBe('2026-11');
    expect(periodFromDigits('012000')).toBe('2000-01');
  });

  it('não gera competência incompleta ou com mês inexistente', () => {
    expect(periodFromDigits('')).toBe('');
    expect(periodFromDigits('1120')).toBe('');
    expect(periodFromDigits('132026')).toBe('');
    expect(periodFromDigits('002026')).toBe('');
  });

  it('mostra a competência salva no formato do campo', () => {
    expect(periodDigits('2026-10')).toBe('102026');
    expect(periodDigits(null)).toBe('');
    expect(periodDigits('qualquer')).toBe('');
  });
});
