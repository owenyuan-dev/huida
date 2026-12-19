import { expect, test } from '@playwright/test';
import { login } from './login';

test('admin pages work without a browser admin key', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.evaluate(() => localStorage.removeItem('huida_admin_key'));

  await page.goto('/knowledge/manage');
  await expect(page.getByText('知识库管理').first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText('默认企业知识库').first()).toBeVisible({ timeout: 20_000 });

  await page.goto('/leads/contacts');
  await expect(page.getByText('公网联系表单与 AI 线索')).toBeVisible({ timeout: 20_000 });

  await page.goto('/evaluation/monitor');
  await expect(page.getByText('评测与系统监控').first()).toBeVisible({ timeout: 20_000 });

  const adminKey = await page.evaluate(() => localStorage.getItem('huida_admin_key'));
  expect(adminKey).toBeNull();
});
