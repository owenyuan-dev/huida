import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { login } from './login';

const PAGES = [
  { path: '/knowledge/manage', label: 'knowledge' },
  { path: '/agent/approvals', label: 'approvals' },
  { path: '/leads/contacts', label: 'leads' },
  { path: '/evaluation/monitor', label: 'evaluation' },
];

test('login page has no serious or critical axe violations', async ({ page }) => {
  await page.goto('/login');
  await page.waitForLoadState('networkidle');
  const results = await new AxeBuilder({ page }).analyze();
  const severe = results.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical');
  expect(severe, JSON.stringify(severe.map((v) => v.id))).toEqual([]);
});

test('four core authenticated pages have no serious or critical axe violations', async ({ page }) => {
  await login(page, 'admin', '123456');
  for (const item of PAGES) {
    await page.goto(item.path);
    await page.waitForLoadState('networkidle');
    const results = await new AxeBuilder({ page }).analyze();
    const severe = results.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical');
    expect(severe, `${item.label}: ${JSON.stringify(severe.map((v) => ({ id: v.id, targets: v.nodes.map((n) => n.target) })))}`).toEqual([]);
  }
});

test('approval main path can be completed with keyboard', async ({ page }) => {
  await login(page, 'admin', '123456');
  await page.goto('/agent/approvals');

  const reviewButton = page.getByRole('button', { name: '审核处理' }).first();
  await expect(reviewButton).toBeVisible({ timeout: 20_000 });
  await reviewButton.focus();
  await page.keyboard.press('Enter');

  const approveButton = page.getByRole('button', { name: '批准退款并恢复会话' });
  await expect(approveButton).toBeVisible({ timeout: 10_000 });
  await approveButton.focus();
  await page.keyboard.press('Enter');

  const confirmButton = page.getByRole('button', { name: '确认批准退款' });
  await expect(confirmButton).toBeVisible({ timeout: 10_000 });
  await confirmButton.focus();
  await page.keyboard.press('Enter');

  await expect(page.getByText(/订单状态已落库|处理完成/).first()).toBeVisible({ timeout: 20_000 });
});
