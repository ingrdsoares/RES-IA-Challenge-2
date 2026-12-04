import { useState } from 'react';
import { MaskedInput } from './MaskedInput';

// Dígitos MMAAAA → AAAA-MM, o formato da API. Vazio se incompleto ou mês inválido.
export function periodFromDigits(digits: string) {
  const match = /^(0[1-9]|1[0-2])(\d{4})$/.exec(digits);
  return match ? `${match[2]}-${match[1]}` : '';
}

export function periodDigits(period?: string | null) {
  const match = /^(\d{4})-(\d{2})$/.exec(period ?? '');
  return match ? match[2] + match[1] : '';
}

type Props = {
  name?: string;
  defaultValue?: string | null;
  required?: boolean;
  className?: string;
};

// Campo de competência igual em todos os navegadores: type="month" vira texto
// livre no Safari e mandava "11/2026" para a API. Mostra MM/AAAA e envia
// AAAA-MM num campo oculto com o mesmo name.
export function PeriodInput({
  name = 'period',
  defaultValue,
  required,
  className,
}: Props) {
  const [digits, setDigits] = useState(() => periodDigits(defaultValue));
  return (
    <>
      <MaskedInput
        mask="##/####"
        value={digits}
        onChange={setDigits}
        placeholder="MM/AAAA"
        pattern="(0[1-9]|1[0-2])/\d{4}"
        title="Informe a competência como MM/AAAA, por exemplo 11/2026."
        required={required}
        className={className}
      />
      <input type="hidden" name={name} value={periodFromDigits(digits)} />
    </>
  );
}
