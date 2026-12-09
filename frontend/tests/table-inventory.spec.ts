import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'

type Table = {
  label: string; caption: string; section: string; pdf_page: number
  headers: string[]; rows: string[][]; axis_labels: Record<string, string>
}

test('every textbook table preserves its cells and opens its PDF page', async ({ page }) => {
  test.skip(process.env.NIDUS_REAL_VISUALS !== '1', 'Requires the local book visual service')
  test.setTimeout(120_000)
  const tables = readFileSync(new URL('../../backend/versions/transcription-v2/chunked/records.jsonl', import.meta.url), 'utf8')
    .trim().split(/\r?\n/).map(line => JSON.parse(line))
    .filter(record => record.content_type === 'table').map(record => record.source as Table)
  expect(tables).toHaveLength(15)
  const sources = tables.map(table => ({ section: table.section, page: table.pdf_page, type: 'table', label: table.label }))
  await page.route('**/ui/history?*', route => route.fulfill({ status: 503 }))
  await page.route('**/ui/ask', route => route.fulfill({ json: { answer: 'Table inventory audit.', sources } }))
  await page.goto('/')
  await page.getByRole('button', { name: /Read a figure/ }).click()
  for (const table of tables) {
    const card = page.locator('figure').filter({ has: page.getByRole('table', { name: table.label, exact: true }) })
    const grid = card.getByRole('table')
    await expect(grid).toHaveCount(1)
    await expect(card.getByText(table.caption, { exact: true })).toBeVisible()
    const actual = await grid.locator('tr').evaluateAll(rows => rows.map(row =>
      Array.from(row.querySelectorAll('th, td'), cell => cell.textContent)))
    expect(actual).toEqual([table.headers, ...table.rows])
    if (table.axis_labels.rows) await expect(grid.locator('caption')).toContainText(table.axis_labels.rows)
    if (table.axis_labels.columns) await expect(grid.locator('caption')).toContainText(table.axis_labels.columns)
    await card.getByRole('button', { name: `Open ${table.label} on PDF page ${table.pdf_page}` }).click()
    await expect(page.locator(`[data-pdf-page="${table.pdf_page}"] canvas`)).toBeVisible()
  }
})
