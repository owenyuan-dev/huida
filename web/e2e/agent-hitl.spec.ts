import { expect, test } from '@playwright/test';
import { login } from './login';

test.skip(
  process.env.E2E_FULL_STACK !== '1',
  'requires gateway + Python engine + MCP and a reset ORD-20261205-003',
);

test('agent HITL refund resumes after approval', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.goto('/agent/copilot');

  await page.getByRole('button', { name: '触发大额退款 HITL' }).click();
  await expect(page.getByText('需人工审批（HITL 挂起）')).toBeVisible({ timeout: 120_000 });

  await page.getByRole('button', { name: '前往审批工作台处理' }).click();
  await expect(page.getByText('ORD-20261205-003', { exact: true }).last()).toBeVisible({
    timeout: 20_000,
  });

  await page.getByRole('button', { name: '审核处理' }).first().click();
  await page.getByRole('button', { name: '批准退款并恢复会话' }).click();
  await page.getByRole('button', { name: '确认批准退款' }).click();

  await expect(page.getByText(/审批单 #\d+ 处理完成|Agent 会话终态回复/).first()).toBeVisible({
    timeout: 30_000,
  });
});
