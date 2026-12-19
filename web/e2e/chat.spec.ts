import { expect, test } from '@playwright/test';
import { login } from './login';

test('admin can ask a cited RAG question', async ({ page }) => {
  await login(page, 'admin', '123456');

  const input = page.getByPlaceholder(/请输入企业知识库问题/);
  await input.fill('Huida 是什么？请用一句话回答');
  await page.getByRole('button', { name: '发送提问' }).click();

  await expect(page.getByText('引用来源：')).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole('button', { name: '复制' }).first()).toBeVisible({ timeout: 60_000 });
});
