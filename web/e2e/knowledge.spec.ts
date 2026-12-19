import path from 'node:path';
import { expect, test } from '@playwright/test';
import { login } from './login';

const SEEDED_DOC = 'e2e-upload-dedup.md';

test.describe.serial('知识库管理', () => {
  test.beforeEach(async ({ page }) => {
    await login(page, 'admin', '123456');
  });

  test('列表展示种子文档并可预览父子切片', async ({ page }) => {
    await page.goto('/knowledge/manage');
    await expect(page.getByText('默认企业知识库').first()).toBeVisible({ timeout: 20_000 });

    const row = page.locator('tr', { hasText: SEEDED_DOC });
    await expect(row).toBeVisible({ timeout: 20_000 });
    await expect(row.getByText('已完成')).toBeVisible();

    await row.getByRole('button', { name: '切片预览' }).click();
    await expect(page.getByText(`文档切片预览：${SEEDED_DOC}`)).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/账号开通与安全培训/).first()).toBeVisible();
    await page.keyboard.press('Escape');
  });

  test('上传同内容文档命中去重分支', async ({ page }) => {
    await page.goto('/knowledge/manage');
    await expect(page.getByText('默认企业知识库').first()).toBeVisible({ timeout: 20_000 });

    await page
      .locator('input[type="file"]')
      .first()
      .setInputFiles(path.join(__dirname, 'fixtures', SEEDED_DOC));
    await expect(page.getByText(/已自动跳过重复解析与向量化/)).toBeVisible({ timeout: 30_000 });
  });

  test('搜索过滤并可删除文档', async ({ page }) => {
    await page.goto('/knowledge/manage');
    const row = page.locator('tr', { hasText: SEEDED_DOC });
    await expect(row).toBeVisible({ timeout: 20_000 });

    const search = page.getByPlaceholder('按文件名搜索文档...');
    await search.fill('不存在的文档 xyz');
    await expect(page.getByText(/暂无数据|无数据/)).toBeVisible();
    await search.fill(SEEDED_DOC);
    await expect(row).toBeVisible();

    await row.getByRole('button', { name: '删除' }).click();
    await page.getByRole('button', { name: /确认|确定/ }).click();
    await expect(page.getByText('已删除文档及关联索引')).toBeVisible({ timeout: 20_000 });
    await expect(page.locator('tr', { hasText: SEEDED_DOC })).toHaveCount(0);
  });
});
