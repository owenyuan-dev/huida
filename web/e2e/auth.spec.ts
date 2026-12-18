import { expect, test, type Page } from '@playwright/test';

async function login(page: Page, username: string, password: string): Promise<void> {
  await page.goto('/');
  await page.locator('main input').first().fill(username);
  await page.locator('main input[type="password"]').fill(password);
  await page.locator('main button').last().click();
  await page.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 20_000 });
  await page.waitForTimeout(1_500);
}

test('admin sees the full role menu', async ({ page }) => {
  await login(page, 'admin', '123456');
  await expect(page.getByText('知识库管理').first()).toBeVisible();
  await expect(page.getByText('企业智能副驾驶').first()).toBeVisible();
  await expect(page.getByText('系统设置').first()).toBeVisible();
});

test('staff only sees chat', async ({ page }) => {
  await login(page, 'staff', '123456');
  await expect(page.getByText('智能问答与溯源').first()).toBeVisible();
  await expect(page.getByText('知识库管理')).toHaveCount(0);
  await expect(page.getByText('企业智能副驾驶')).toHaveCount(0);
});
