// Carrega o Playwright de frontend/node_modules e abre o Chrome instalado.
import { createRequire } from 'node:module';

const exigir = createRequire(new URL('../../frontend/package.json', import.meta.url));
const { chromium } = exigir('@playwright/test');

export function abrirNavegador() {
  return chromium.launch({ channel: 'chrome' });
}
