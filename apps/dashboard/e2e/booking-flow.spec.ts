import { expect, test } from '@playwright/test';

test('guest can move through the four booking steps', async ({ page }) => {
  await page.goto('/booking');
  await expect(page.getByText('Choose services')).toBeVisible();
  await page.getByText('Continue', { exact: true }).click();
  await expect(page.getByText('Choose your specialist')).toBeVisible();
  await page.getByText('Continue', { exact: true }).click();
  await expect(page.getByText('Pick a time')).toBeVisible();
  await page.getByText('Review booking', { exact: true }).click();
  await expect(page.getByText('Review and confirm')).toBeVisible();
});
