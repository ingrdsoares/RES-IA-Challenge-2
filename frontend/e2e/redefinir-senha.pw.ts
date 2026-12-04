import { test, expect, type Page } from '@playwright/test';

async function open(page: Page, status: number) {
  const checked: string[] = [];
  await page.route('**/api/auth/session', (r) => r.fulfill({ status: 401, json: { error: 'Não autenticado' } }));
  await page.route('**/api/auth/csrf', (r) => r.fulfill({ json: { csrf_token: 'csrf' } }));
  await page.route('**/api/auth/password-reset/check', (r) => {
    checked.push(r.request().postDataJSON().token);
    return status === 204
      ? r.fulfill({ status: 204 })
      : r.fulfill({ status, json: { error: 'O link expirou ou já foi usado. Solicite um novo link.' } });
  });
  await page.goto('/#redefinir-senha?token=segredo-do-link');
  return checked;
}

test('link já usado avisa ao abrir, sem pedir a nova senha', async ({ page }) => {
  const checked = await open(page, 400);
  await expect(page.getByRole('heading', { name: 'Link indisponível' })).toBeVisible();
  await expect(page.getByText('Este link está incompleto, expirou ou já foi usado.')).toBeVisible();
  await expect(page.getByLabel('Nova senha', { exact: true })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Solicitar novo link' })).toBeVisible();
  expect(checked).toEqual(['segredo-do-link']);
});

test('link válido mostra o formulário da nova senha', async ({ page }) => {
  await open(page, 204);
  await expect(page.getByRole('heading', { name: 'Crie uma nova senha' })).toBeVisible();
  await expect(page.getByLabel('Nova senha', { exact: true })).toBeVisible();
});
