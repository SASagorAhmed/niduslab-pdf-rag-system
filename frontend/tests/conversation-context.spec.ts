import { expect, test } from '@playwright/test'

test('a clarification can be restored before sending the untouched reply', async ({ page }) => {
  const turns: { id: string; question: string; answer: object }[] = []
  let conversation = ''
  await page.route('**/ui/history**', async route => {
    const { pathname } = new URL(route.request().url())
    const [, , , chat, , turn] = pathname.split('/')
    const method = route.request().method()
    if (!chat) return route.fulfill({ json: conversation ? [{ id: conversation, title: 'Diagram chat' }] : [] })
    if (method === 'GET') return route.fulfill({ json: { id: chat, title: 'Diagram chat', turns } })
    if (!turn) {
      conversation = chat
      return route.fulfill({ status: 204 })
    }
    const { question } = route.request().postDataJSON()
    const answer = !turns.length ? {
      answer: 'Which topic or concept would you like a diagram for?', sources: [], evidence: [], clarification: 'figure',
    } : {
      answer: 'The book contrasts two learning rates.',
      search_interpretation: "Show the book's figure for Gradient descent.",
      sources: [{ section: '2.3 Optimisation', page: 13, type: 'figure', label: 'Figure 2.3.1' }],
      evidence: [[]],
    }
    turns.push({ id: turn, question, answer })
    return route.fulfill({ json: answer })
  })
  await page.route('**/ui/book-visual?*', route => route.fulfill({ status: 404 }))

  await page.goto('/')
  const input = page.getByRole('textbox', { name: 'Question' })
  await input.fill('Can you show some diagram?')
  await input.press('Enter')
  await expect(page.getByText('Which topic or concept would you like a diagram for?')).toBeVisible()
  await page.reload()
  await expect(page.getByText('Which topic or concept would you like a diagram for?')).toBeVisible()
  await input.fill('Gradient descent')
  await input.press('Enter')
  await expect(page.getByText("Searched for: Show the book's figure for Gradient descent.")).toBeVisible()
  await page.getByRole('button', { name: 'Open Figure 2.3.1 on PDF page 13' }).click()
  await expect(page.locator('[data-pdf-page="13"] canvas')).toBeVisible()
  expect(turns.map(turn => turn.question)).toEqual(['Can you show some diagram?', 'Gradient descent'])
})
