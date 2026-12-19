import { expect, test } from '@playwright/test';
import { login } from './login';

test('评测监控展示模型栈与消融实验结果', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.goto('/evaluation/monitor');

  await expect(page.getByText('当前运行模型栈与存储引擎')).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText('向量嵌入 Embedding')).toBeVisible();
  await expect(page.getByText('ParadeDB (PG18)')).toBeVisible();

  await expect(page.getByText('论文第 5 章 · E0–E5 消融实验定量对比')).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText('样本 40 题')).toBeVisible();
  await expect(page.locator('tr', { hasText: 'E0 (Baseline' })).toBeVisible();
  await expect(page.locator('tr', { hasText: 'E5' }).first()).toBeVisible();

  const stat = page.locator('.n-statistic', { hasText: '已跑通消融实验组数' });
  await expect(stat.getByText('6', { exact: true })).toBeVisible();
});
