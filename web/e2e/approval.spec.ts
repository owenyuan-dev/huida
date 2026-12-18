import { expect, test } from '@playwright/test';
import { login } from './login';

test('admin can open the approval workbench', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.goto('/agent/approvals');
  await expect(page.getByText('人工审批工作台（HITL 资金与高危操作复核）')).toBeVisible({
    timeout: 20_000,
  });
});
