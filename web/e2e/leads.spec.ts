import { expect, test } from '@playwright/test';
import { login } from './login';

test('线索列表展示种子数据并可更新状态', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.goto('/leads/contacts');
  await expect(page.getByText('公网联系表单与 AI 线索')).toBeVisible({ timeout: 20_000 });

  const row = page.locator('tr', { hasText: 'ci-e2e@example.com' });
  await expect(row).toBeVisible({ timeout: 20_000 });
  await expect(row.getByText('CI 种子线索：咨询私有化报价')).toBeVisible();

  await row.getByRole('button', { name: '查看' }).click();
  await expect(page.locator('.n-drawer-header__main', { hasText: '联系记录 #' })).toBeVisible({
    timeout: 20_000,
  });

  await page.locator('.n-drawer .n-base-selection').click();
  await page.locator('.n-base-select-option', { hasText: '跟进中' }).click();
  await page.getByRole('button', { name: '保存' }).click();
  await expect(page.getByText('状态已更新')).toBeVisible();

  await page.keyboard.press('Escape');
  await expect(
    page.locator('tr', { hasText: 'ci-e2e@example.com' }).getByText('跟进中')
  ).toBeVisible();

  await page.reload();
  await expect(
    page.locator('tr', { hasText: 'ci-e2e@example.com' }).getByText('跟进中')
  ).toBeVisible({ timeout: 20_000 });
});
