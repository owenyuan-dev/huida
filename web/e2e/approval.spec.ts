import { expect, test } from '@playwright/test';
import { login } from './login';

test('admin can review a pending approval', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.goto('/agent/approvals');

  await expect(page.getByText('人工审批工作台（HITL 资金与高危操作复核）')).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText('ORD-20261205-003')).toBeVisible({ timeout: 20_000 });

  await page.getByRole('button', { name: '审核处理' }).first().click();
  await expect(page.getByText('审批复核 #1')).toBeVisible({ timeout: 10_000 });
  await expect(page.getByRole('button', { name: '批准退款并恢复会话' })).toBeVisible();
});
