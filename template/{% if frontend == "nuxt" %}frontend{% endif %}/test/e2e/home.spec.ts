import { expect, test } from '@playwright/test'

test('home page renders', async ({ page }) => {
  const response = await page.goto('/')

  expect(response?.ok()).toBe(true)
  await expect(page).toHaveTitle(/.+/)
  await expect(page.locator('#__nuxt')).not.toBeEmpty()
})
