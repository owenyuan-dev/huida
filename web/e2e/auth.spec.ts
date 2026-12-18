import { expect, test } from '@playwright/test';
import { login } from './login';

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
