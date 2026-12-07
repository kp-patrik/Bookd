import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('dashboard has no critical accessibility violations and exposes preferences', async ({ page }) => {
  await page.goto('/');
  const results = await new AxeBuilder({ page }).analyze();
  expect(results.violations.filter((violation) => violation.impact === 'critical')).toEqual([]);
  await expect(page.getByLabel('Theme')).toBeVisible();
  await expect(page.getByLabel('Language')).toBeVisible();
  await page.getByLabel('Theme').selectOption('light');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.getByLabel('Language').selectOption('ro');
  await expect(page.getByRole('button', { name: 'Clienți' })).toBeVisible();
});
