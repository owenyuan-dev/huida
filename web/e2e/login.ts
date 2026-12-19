import type { Page } from '@playwright/test';

export async function login(page: Page, username: string, password: string): Promise<void> {
  await page.goto('/');
  await page.locator('main input').first().fill(username);
  await page.locator('main input[type="password"]').fill(password);
  await page.locator('main button').last().click();
  await page.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 20_000 });
  await page.waitForTimeout(1_500);
}
