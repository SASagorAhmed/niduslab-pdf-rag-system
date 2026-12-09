import { expect, test } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
const book = JSON.parse(readFileSync(new URL('../src/page-labels.json', import.meta.url), 'utf8'))

test('original PDF bytes and ambiguous quote fallback', async ({ page, request }) => {
  const document = await request.get('/reference/Machine_Learning_Essentials.pdf')
  expect(document.ok()).toBeTruthy()
  expect(createHash('sha256').update(await document.body()).digest('hex')).toBe(book.sha256)
  await page.route('**/ui/ask', route => route.fulfill({ json: {
    answer: 'Controlled duplicate text probe.',
    sources: [{ section: '3.3 Flexibility, Underfitting and Overfitting', page: 16, type: 'text', label: '' }],
    evidence: [['on the training data']],
  } }))
  const start = Date.now()
  await page.goto('/')
  await expect(page.getByRole('heading', {name:'Ask the book.'})).toBeVisible()
  const frontendMs = Date.now() - start
  await page.getByRole('textbox', {name:'Question'}).fill('Duplicate quote check')
  await page.getByLabel('Send question').click()
  await page.getByText('View References (1)').click()
  const open = Date.now()
  await page.getByRole('button', {name:'View Page'}).click()
  const sheet = page.locator('[data-pdf-page="16"]')
  await expect(sheet.locator('canvas')).toBeVisible()
  const pdfMs = Date.now() - open
  await expect(sheet.locator('.textLayer')).toContainText('on the training data')
  const text = (await sheet.locator('.textLayer').innerText()).replace(/\s+/g, ' ')
  expect(text.match(/on the training data/g)?.length).toBeGreaterThan(1)
  await expect(page.getByText('Evidence highlight unavailable')).toBeVisible()
  await expect(sheet.locator('.evidence-mark')).toHaveCount(0)
  console.log(JSON.stringify({frontend_ms: frontendMs, citation_to_pdf_canvas_ms: pdfMs}))
})

test('reader canvas and text layer stay settled while idle', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Open book' }).click()
  const sheet = page.locator('.pdf-sheet')
  await expect(sheet.locator('canvas')).toBeVisible()
  await expect(sheet.locator('.textLayer .endOfContent')).toHaveCount(1)
  const redraws = await sheet.evaluate(el => new Promise<number>(resolve => {
    let count = 0
    const observer = new MutationObserver(records => {
      count += records.filter(r => r.target instanceof HTMLCanvasElement ||
        Array.from(r.removedNodes).some(n => n instanceof HTMLCanvasElement ||
          n instanceof HTMLElement && !!n.querySelector('canvas'))).length
    })
    observer.observe(el, { childList: true, subtree: true, attributes: true })
    setTimeout(() => { observer.disconnect(); resolve(count) }, 1200)
  }))
  expect(redraws).toBe(0)
})
