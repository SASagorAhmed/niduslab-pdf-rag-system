import { expect, test, type Page } from '@playwright/test'

const sources = [
  { section: '3.3 Flexibility, Underfitting and Overfitting', page: 16, type: 'text', label: '' },
  { section: '3.2 Fitting by Least Squares', page: 16, type: 'text', label: '' },
  { section: 'A.1 Algorithm Selection Guide', page: 47, type: 'table', label: 'Table A.1.1' },
  { section: '2.3 Optimisation', page: 13, type: 'formula', label: '' },
  { section: '7.1 Decision Trees', page: 33, type: 'figure', label: 'Figure 7.1.1' },
]
const evidence = [
  ['A model overfits when it learns the noise and accidental quirks of its particular training sample along with the real pattern.'],
  ['quirks of its particular training sample along with the real pattern.'],
  ['Kernel SVM | low | yes | slow', 'Naïve Bayes'],
  ['new weights = old weights − learning rate × gradient.'],
  ['An intentionally unmatched sentence for the negative test.'],
]
async function openFixture(page: Page) {
  await page.route('**/ui/ask', route => route.fulfill({ json: { answer: 'A source navigation fixture.', sources, evidence } }))
  await page.goto('/')
  await page.getByRole('textbox', { name: 'Question' }).fill('Inspect evidence')
  await page.getByLabel('Send question').click()
  await page.getByText('View References (5)').click()
}

test('exact quotes select same-page and cross-page evidence with zoom alignment', async ({ page }, info) => {
  await openFixture(page)
  const buttons = page.getByRole('button', { name: 'View Page' })
  await buttons.nth(0).click()
  const overlay = page.locator('.evidence-overlay')
  const marks = page.locator('.evidence-mark')
  await expect(page.locator('.evidence-frame')).toHaveCount(1)
  await expect(marks).toHaveCount(2)
  const first = await marks.first().boundingBox()
  const sheet = page.locator('.pdf-sheet')
  const before = await sheet.boundingBox()
  await page.getByLabel('Zoom in').click()
  await expect(page.getByRole('button', { name: 'Fit to width' })).toHaveText('125%')
  await expect(marks).toHaveCount(2)
  await expect.poll(async () => (await sheet.boundingBox())!.width).toBeGreaterThan(before!.width)
  const zoomed = await marks.first().boundingBox()
  const larger = await sheet.boundingBox()
  for (const axis of ['x', 'y'] as const) {
    const dimension = axis === 'x' ? 'width' : 'height'
    expect((zoomed![axis] - larger![axis]) / larger![dimension])
      .toBeCloseTo((first![axis] - before![axis]) / before![dimension], 2)
  }
  await page.getByLabel('Fit to width').click()
  await expect(page.locator('.evidence-frame')).toBeVisible()
  await page.screenshot({ path: info.outputPath('phase12-evidence-highlight.png') })
  await buttons.nth(1).click()
  await expect(marks).toHaveCount(1)
  await expect(page.locator('.evidence-frame')).toHaveCount(0)
  await expect(buttons.nth(1)).toHaveAttribute('aria-pressed','true')
  await buttons.nth(2).click()
  await expect(page.locator('[data-evidence-page="47"]')).toHaveCount(2)
  await expect(marks).toHaveCount(5)
  await buttons.nth(3).click()
  await expect(page.locator('[data-evidence-page="13"] .evidence-underline')).toHaveCount(1)
  await page.getByLabel('Next page').click()
  await expect(page.getByLabel('PDF page number')).toHaveValue('14')
  await expect(overlay).toHaveCount(0)
  await buttons.nth(4).click()
  await expect(page.getByLabel('PDF page number')).toHaveValue('33')
  await expect(page.getByText(/Evidence highlight unavailable/)).toBeVisible()
  await expect(overlay).toHaveCount(0)
})

test('mobile evidence is visible and selected source persists after closing', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await openFixture(page)
  const button = page.getByRole('button', { name: 'View Page' }).first()
  await button.click()
  const mark = page.locator('.evidence-mark').first()
  await expect(mark).toBeInViewport()
  await expect(page.getByLabel('PDF page number')).toHaveValue('16')
  await page.screenshot({ path: info.outputPath('phase12-evidence-mobile.png') })
  await page.getByLabel('Close reader').click()
  await expect(button).toHaveAttribute('aria-pressed','true')
})
