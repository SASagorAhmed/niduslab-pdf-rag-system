import { expect, test } from '@playwright/test'

const sources = [
  { section: '5.3 Measuring Classification Performance', page: 27, type: 'figure', label: 'Figure 5.3.1' },
  { section: '5.5 Diagnosing Problems', page: 27, type: 'figure', label: 'Figure 5.5.1' },
  { section: '1.2 Data, Features and Targets', page: 6, type: 'table', label: 'Table 1.2.1' },
]

test.skip(process.env.NIDUS_REAL_VISUALS !== '1', 'Requires the local UI backend with the verified records.')

test.beforeEach(async ({ page }) => {
  await page.route('**/ui/history?*', route => route.fulfill({ status: 503 }))
  await page.route('**/ui/ask', route => route.fulfill({ json: {
    answer: 'The book illustrates these ideas in its two plots and housing table.', sources, evidence: [[], [], []],
  } }))
})

test('original figures and complete table navigate to exact viewer pages', async ({ page }, info) => {
  await page.goto('/')
  await page.getByRole('button', { name: /Read a figure/ }).click()
  const roc = page.getByRole('button', { name: 'View original Figure 5.3.1' })
  const loss = page.getByRole('button', { name: 'View original Figure 5.5.1' })
  await expect.poll(() => roc.locator('img').evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0)
  await expect.poll(() => loss.locator('img').evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0)
  expect(await roc.locator('img').getAttribute('src')).not.toBe(await loss.locator('img').getAttribute('src'))
  await expect(page.getByText(/ROC curves for two classifiers/)).toBeVisible()
  const table = page.getByRole('table', { name: 'Table 1.2.1' })
  await expect(table.getByRole('columnheader')).toHaveCount(6)
  await expect(table.getByRole('row')).toHaveCount(6)
  await expect(table.getByRole('cell', { name: '345', exact: true })).toBeVisible()
  await expect(page.getByText(/A toy housing dataset/)).toBeVisible()
  await roc.click()
  await expect(page.locator('[data-pdf-page="27"] canvas')).toBeVisible()
  await table.getByRole('cell', { name: '345', exact: true }).click()
  await expect(page.locator('[data-pdf-page="6"] canvas')).toBeVisible()
  await page.screenshot({ path: info.outputPath('contextual-visuals-desktop.png') })
})

test('mobile cards fit and a missing visual keeps its exact PDF reference', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.route('**/ui/book-visual?*', route => {
    const params = new URL(route.request().url()).searchParams
    if (params.get('label') === 'Figure 5.5.1' && params.get('image') === 'true') return route.fulfill({ status: 404 })
    return route.continue()
  })
  await page.goto('/')
  await page.getByRole('button', { name: /Read a figure/ }).click()
  await expect(page.getByText(/Original visual unavailable/)).toBeVisible()
  const tableRegion = page.getByRole('region', { name: 'Table 1.2.1 data' })
  await tableRegion.scrollIntoViewIfNeeded()
  await expect(tableRegion).toBeVisible()
  const box = (await tableRegion.boundingBox())!
  expect(box.x).toBeGreaterThanOrEqual(0)
  expect(box.x + box.width).toBeLessThanOrEqual(390)
  await page.screenshot({ path: info.outputPath('contextual-visuals-mobile.png') })
  await page.getByRole('button', { name: 'Open Figure 5.5.1 on PDF page 27' }).click()
  await expect(page.locator('[data-pdf-page="27"] canvas')).toBeVisible()
})
