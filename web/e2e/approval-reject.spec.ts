import { expect, test } from '@playwright/test';
import { login } from './login';

test('admin can reject a refund and retry resume compensation', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.goto('/agent/approvals');

  await expect(page.getByText('ORD-20261210-006')).toBeVisible({ timeout: 20_000 });
  await page.getByRole('button', { name: '审核处理' }).first().click();
  await page.getByRole('button', { name: '驳回申请' }).click();
  await page.getByRole('button', { name: '确认驳回申请' }).click();

  await expect(page.getByText('已驳回').first()).toBeVisible({ timeout: 20_000 });
  await page.getByRole('button', { name: '重放 Agent 会话恢复（幂等补偿）' }).click();
  await expect(page.getByText('已完成 Agent 会话恢复补偿')).toBeVisible({ timeout: 20_000 });
});
