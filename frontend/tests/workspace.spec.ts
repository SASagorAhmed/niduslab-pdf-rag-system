import { expect, test } from '@playwright/test'

const fixture = { answer: 'The loan decision is **Reject**. A sample formula is $x^2$.', sources: [
  { section: '7.1 Decision Trees', page: 33, type: 'figure', label: 'Figure 7.1.1' },
  { section: '3.5 Regularisation', page: 18, type: 'table', label: 'Table 3.5.1' },
] }

test.beforeEach(async ({ page }, info) => {
  if (!info.title.startsWith('real FastAPI')) await page.route('**/ui/ask', route => route.fulfill({status: 404}))
})

test('desktop, exact PDF reference, page controls, zoom and fullscreen', async ({ page }, info) => {
  await page.route('**/ask', async route => {
    expect(route.request().postDataJSON()).toEqual({ question: 'Demo question' })
    await route.fulfill({ json: fixture })
  })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Ask the book.' })).toBeVisible()
  await page.screenshot({ path: info.outputPath('phase12-welcome.png') })
  const question = page.getByRole('textbox', { name: 'Question' })
  await question.fill('Demo question')
  await question.press('Shift+Enter')
  await expect(question).toHaveValue('Demo question\n')
  await question.press('Enter')
  await expect(page.locator('.katex').first()).toBeVisible()
  await page.getByText('View References (2)').click()
  await expect(page.getByText(/PDF page 33.*Printed 29/i)).toBeVisible()
  const first = page.getByRole('button', { name: 'View Page' }).first()
  await first.click()
  await expect(first).toHaveAttribute('aria-pressed', 'true')
  const canvas = (n: number) => page.locator('[data-pdf-page="' + n + '"] canvas')
  await expect(canvas(33)).toBeVisible()
  await expect(page.getByLabel('PDF page number')).toHaveValue('33')
  await expect(page.getByText('/ 48', { exact: true })).toBeVisible()
  await page.screenshot({ path: info.outputPath('phase12-reference.png') })
  const width = await canvas(33).evaluate(el => el.getBoundingClientRect().width)
  await page.getByLabel('Zoom in').click()
  await expect.poll(() => canvas(33).evaluate(el => el.getBoundingClientRect().width)).toBeGreaterThan(width)
  await page.getByLabel('Fit to width').click()
  await expect.poll(() => canvas(33).evaluate(el => el.getBoundingClientRect().width)).toBeCloseTo(width, 0)
  await page.getByLabel('Zoom out').click()
  await expect.poll(() => canvas(33).evaluate(el => el.getBoundingClientRect().width)).toBeLessThan(width)
  await page.getByLabel('Fullscreen reader').click()
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement || !!document.querySelector('.reader-full'))).toBeTruthy()
  await page.getByLabel('Fullscreen reader').click()
  await page.getByLabel('Previous page').click()
  await expect(canvas(32)).toBeVisible()
  await page.getByLabel('Next page').click()
  await expect(canvas(33)).toBeVisible()
  for (const number of [1, 48]) {
    await page.getByLabel('PDF page number').fill(String(number))
    await page.getByLabel('PDF page number').press('Enter')
    await expect(canvas(number)).toBeVisible()
  }
  await page.getByRole('button', { name: 'View Page' }).nth(1).click()
  await expect(canvas(18)).toBeVisible()
  await page.getByRole('button', { name: 'New chat' }).click()
  await expect(page.getByRole('heading', { name: 'Ask the book.' })).toBeVisible()
  await page.reload()
  await page.getByRole('button', { name: 'Demo question', exact: true }).click()
  await expect(page.getByText('View References (2)')).toBeVisible()
})

test('mobile reader opens exact page and returns to chat', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.route('**/ask', route => route.fulfill({ json: fixture }))
  await page.goto('/')
  await page.getByRole('button', { name: /Read a figure/ }).click()
  await page.getByText('View References (2)').click()
  await page.getByRole('button', { name: 'View Page' }).first().click()
  await expect(page.locator('[data-pdf-page="33"] canvas')).toBeVisible()
  await page.screenshot({ path: info.outputPath('phase12-mobile.png') })
  await page.getByLabel('Close reader').click()
  await expect(page.getByText('Reject', { exact: true })).toBeVisible()
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
})

test('unsupported and failed API responses have no false references', async ({ page }) => {
  let requests = 0
  await page.route('**/ask', async route => {
    requests++
    if (requests === 1) {
      await new Promise(resolve => setTimeout(resolve, 250))
      await route.fulfill({ json: { answer: "I don't know. This information is not available in the provided book.", sources: [] } })
    } else await route.fulfill({ status: 502, json: { detail: 'Internal detail' } })
  })
  await page.goto('/')
  const input = page.getByRole('textbox', { name: 'Question' })
  await input.fill('Unsupported question')
  await input.press('Enter')
  await expect(page.getByRole('status')).toContainText('Looking up')
  await expect(page.getByLabel('Send question')).toBeDisabled()
  await expect(page.getByText(/I don't know/)).toBeVisible()
  await expect(page.getByText(/View References/)).toHaveCount(0)
  await input.fill('Try again')
  await input.press('Enter')
  await expect(page.getByRole('alert')).toContainText('temporarily unavailable')
  await expect(page.getByText('Internal detail')).toHaveCount(0)
  expect(requests).toBe(2)
})

test('Gemini daily quota exhaustion shows a clear notice in chat', async ({ page }) => {
  await page.route('**/ui/ask', route => route.fulfill({
    status: 502,
    json: { detail: "Today's Gemini daily quota has been reached. Please try again after the quota resets." },
  }))
  await page.goto('/')
  const input = page.getByRole('textbox', { name: 'Question' })
  await input.fill('What is overfitting?')
  await input.press('Enter')
  await expect(page.getByRole('alert')).toContainText("Today's Gemini daily quota has been reached")
  await expect(page.getByText(/View References/)).toHaveCount(0)
})

test('PDF failure is visible', async ({ page }) => {
  await page.context().route(/Machine_Learning_Essentials\.pdf/, route => route.abort())
  await page.goto('/')
  await page.getByRole('button', { name: 'Open book' }).click()
  await expect(page.getByRole('alert')).toContainText('could not be opened', { timeout: 15000 })
})

test('real FastAPI connection and calculation citation', async ({ page, request }, info) => {
  test.skip(process.env.NIDUS_REAL_BACKEND !== '1', 'Set NIDUS_REAL_BACKEND=1 with FastAPI running')
  await page.route('**/ui/history?*', route => route.fulfill({ status: 503 }))
  expect((await request.get('/health')).ok()).toBeTruthy()
  await page.goto('/')
  await page.getByRole('button', { name: /Work a calculation/ }).click()
  await expect(page.getByText(/179,500/)).toBeVisible()
  await page.getByText('View References (1)').click()
  await page.getByRole('button', { name: 'View Page' }).click()
  await expect(page.locator('[data-pdf-page="16"] canvas')).toBeVisible()
  await page.screenshot({ path: info.outputPath('phase12-live-calculation.png') })
})
