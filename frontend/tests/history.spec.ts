import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'

test('saved chat management and exports preserve answers and citations', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.addInitScript(() => { window.print = () => { document.body.dataset.printInvoked = 'yes' } })
  const date = '2026-12-09T11:00:00+00:00'
  const answer = {
    answer: 'The blue path converges smoothly.',
    book_passages: ['The blue path converges smoothly.'],
    evidence: [['The blue path converges smoothly.'], ['Exact table passage.']],
    sources: [{ section: '2.3 Gradient Descent', page: 17, type: 'figure', label: 'Figure 2.3.1' },
      { section: 'A.1 Appendix', page: 47, type: 'table', label: 'Table A.1.1' }],
    figures: [{ figure_number: '2.3.1', caption: 'The two paths.', pdf_page: 17,
      asset_reference: '/reference/Machine_Learning_Essentials.pdf#page=17' }],
  }
  type Conversation = { id: string; title: string; turns: { id: string; question: string; answer: typeof answer }[] }
  const saved = new Map<string, Conversation>()
  let allowClear = false
  await page.route('**/ui/history**', async route => {
    const url = new URL(route.request().url())
    const [, , , conversation, , turn] = url.pathname.split('/')
    const method = route.request().method()
    if (!conversation) {
      if (method === 'DELETE') {
        if (!allowClear) return route.fulfill({ status: 503 })
        saved.clear()
        return route.fulfill({ status: 204 })
      }
      const q = url.searchParams.get('q')?.toLowerCase() ?? ''
      return route.fulfill({ json: [...saved.values()].reverse().filter(chat =>
        [chat.title, ...chat.turns.map(item => item.question)].some(text => text.toLowerCase().includes(q)),
      ).map(({ id, title }) => ({ id, title, created_at: date, updated_at: date })) })
    }
    if (method === 'PUT' && !turn) {
      if (!saved.has(conversation)) saved.set(conversation, { id: conversation, title: 'New conversation', turns: [] })
      return route.fulfill({ status: 204 })
    }
    const chat = saved.get(conversation)!
    if (method === 'PUT') {
      const { question } = route.request().postDataJSON()
      chat.title = question
      chat.turns.push({ id: turn, question, answer })
      return route.fulfill({ json: answer })
    }
    if (turn === 'export.pdf' || url.pathname.endsWith('/export.pdf')) {
      return route.fulfill({ contentType: 'application/pdf', body: '%PDF-1.7\nDownload transport fixture\n%%EOF' })
    }
    if (method === 'GET') return route.fulfill({ json: { ...chat, created_at: date, updated_at: date } })
    if (method === 'PATCH') chat.title = route.request().postDataJSON().title
    if (method === 'DELETE') saved.delete(conversation)
    return route.fulfill({ status: 204 })
  })

  await page.goto('/')
  await page.getByRole('button', { name: 'New chat' }).click()
  await page.getByRole('textbox', { name: 'Question' }).fill('What is the blue path?')
  await page.getByRole('button', { name: 'Send question' }).click()
  await expect(page.getByText(answer.answer, { exact: true }).first()).toBeVisible()
  await expect(page.getByRole('heading', { name: 'WHAT THE BOOK SAYS' })).toHaveCount(0)
  await page.reload()
  await expect(page.getByText(answer.answer, { exact: true }).first()).toBeVisible()
  await page.getByText('View References (2)').click()
  await page.getByRole('button', { name: 'View Page' }).first().click()
  await expect(page.locator('[data-pdf-page="17"] canvas')).toBeVisible()
  await expect(page.locator('time')).toHaveAttribute('datetime', date)

  await page.getByLabel('Actions for What is the blue path?').click()
  await page.getByRole('button', { name: 'Rename', exact: true }).click()
  await page.getByLabel('Conversation title').fill('Gradient notes')
  await page.getByRole('button', { name: 'Save name' }).click()
  await expect(page.getByText('Conversation renamed.')).toBeVisible()

  for (const format of ['PDF', 'TXT', 'JSON']) {
    await page.getByText('Export', { exact: true }).click()
    const event = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Download ' + format }).click()
    const file = await event
    expect(file.suggestedFilename()).toMatch(new RegExp('\\.' + format.toLowerCase() + '$'))
    const body = await readFile((await file.path())!, 'utf8')
    if (format === 'PDF') expect(body).toContain('%PDF-1.7')
    if (format === 'TXT') {
      for (const text of ['Gradient notes', date, 'Book Answer', 'NidusLab Explanation', 'Table A.1.1', 'Figure 2.3.1', 'The two paths.']) {
        expect(body).toContain(text)
      }
    }
    if (format === 'JSON') expect(JSON.parse(body).turns[0].answer).toEqual(answer)
  }
  await page.getByRole('button', { name: 'Copy answer' }).click()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(answer.answer)
  await page.getByText('Export', { exact: true }).click()
  await page.getByRole('button', { name: 'Copy conversation' }).click()
  await expect(page.getByText('Conversation copied.')).toBeVisible()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('Table A.1.1')
  await page.getByText('Export', { exact: true }).click()
  await page.getByRole('button', { name: 'Print conversation' }).click()
  await expect(page.locator('body')).toHaveAttribute('data-print-invoked', 'yes')
  await page.emulateMedia({ media: 'print' })
  await expect(page.locator('.print-conversation')).toContainText('The two paths.')
  await expect(page.locator('.print-conversation')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Navigation' })).not.toBeVisible()
  await page.emulateMedia({ media: 'screen' })
  await page.getByRole('searchbox', { name: 'Search conversations' }).fill('blue path')
  await expect(page.getByRole('button', { name: 'Gradient notes', exact: true })).toBeVisible()
  await page.getByRole('searchbox', { name: 'Search conversations' }).fill('unmatched search')
  await expect(page.getByText('No matching conversations.')).toBeVisible()
  await page.getByRole('searchbox', { name: 'Search conversations' }).clear()
  await page.getByLabel('Actions for Gradient notes').click()
  await page.getByRole('button', { name: 'Delete', exact: true }).click()
  await expect(page.getByRole('dialog')).toContainText('permanently deleted')
  await page.getByRole('button', { name: 'Cancel' }).click()
  await expect(page.getByRole('button', { name: 'Gradient notes', exact: true })).toBeVisible()
  await page.getByLabel('Actions for Gradient notes').click()
  await page.getByRole('button', { name: 'Delete', exact: true }).click()
  await page.getByRole('button', { name: 'Delete conversation', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Gradient notes', exact: true })).toHaveCount(0)
  await page.reload()
  await expect(page.getByText('Your conversations will appear here.')).toBeVisible()
  expect(saved.size).toBe(0)

  await page.getByRole('button', { name: 'New chat' }).click()
  await page.getByRole('button', { name: 'New chat' }).click()
  await expect.poll(() => saved.size).toBe(2)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('button', { name: 'Settings' }).click()
  await page.getByRole('button', { name: 'Clear All Chats' }).click()
  await expect(page.getByRole('dialog')).toContainText('permanently deleted')
  await page.getByRole('button', { name: 'Delete all chats' }).click()
  await expect(page.getByRole('alert')).toContainText('Could not save')
  expect(saved.size).toBe(2)
  allowClear = true
  await page.getByRole('button', { name: 'Delete all chats' }).click()
  await expect(page.getByText('All chats cleared.')).toBeVisible()
  await page.reload()
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByText('Your conversations will appear here.')).toBeVisible()
  expect(saved.size).toBe(0)
})
