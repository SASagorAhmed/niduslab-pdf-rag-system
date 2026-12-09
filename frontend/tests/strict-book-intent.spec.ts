import { expect, test } from '@playwright/test'

test('casual and unsupported replies stay separate from the verified book sections', async ({ page }) => {
  await page.route('**/ui/history?*', route => route.fulfill({ status: 503 }))
  let sent = 0
  await page.route('**/ui/ask', async route => {
    const body = route.request().postDataJSON()
    sent++
    if (sent === 1) return route.fulfill({ json: {
      answer: 'Hello! Good to see you.', route: 'GENERAL', sources: [], evidence: [],
    } })
    if (sent === 2) return route.fulfill({ json: {
      answer: "I couldn't find sufficient information about this topic in the provided book.",
      route: 'BOOK_RELATED', insufficient: true, sources: [], evidence: [],
    } })
    if (sent === 4) return route.fulfill({ json: {
      answer: 'High bias can make a model miss the underlying pattern.\n\nHigh variance can make a model sensitive to the training sample.',
      route: 'BOOK_RELATED',
      sources: [{ section: '3.4 The Bias–Variance Trade-Off', page: 18, type: 'text', label: '' }],
      evidence: [['Evidence about bias.', 'Evidence about variance.']],
      book_passages: ['Evidence about bias.', 'Evidence about variance.'],
    } })
    if (sent === 5) return route.fulfill({ json: {
      answer: 'The learning rate sets the step size.\n\nThe gradient determines the direction of the update.',
      route: 'BOOK_RELATED',
      sources: [{ section: '2.3 Optimisation', page: 13, type: 'formula', label: '' }],
      evidence: [['new weights = old weights − learning rate × gradient', 'The learning rate sets the step size.']],
      book_passages: ['new weights = old weights − learning rate × gradient', 'The learning rate sets the step size.'],
    } })
    expect(body.context.map((turn: { question: string }) => turn.question)).toEqual(['Hello', 'What is an earthquake?'])
    return route.fulfill({ json: {
      answer: 'The update follows the negative gradient.', route: 'MIXED', conversational_reply: 'Sounds good!',
      sources: [{ section: '2.3 Optimisation', page: 13, type: 'text', label: '' }],
      evidence: [['A step is taken in the direction of the negative gradient.']],
      book_passages: ['A step is taken in the direction of the negative gradient.'],
    } })
  })
  await page.goto('/')
  const input = page.getByRole('textbox', { name: 'Question' })
  const send = async (question: string) => { await input.fill(question); await input.press('Enter') }
  await send('Hello')
  await expect(page.getByText('Hello! Good to see you.')).toBeVisible()
  await send('What is an earthquake?')
  await expect(page.getByText(/couldn't find sufficient information/)).toBeVisible()
  await expect(page.getByText(/View References/)).toHaveCount(0)
  await send('Thanks. Explain gradient descent.')
  await expect(page.getByText('Sounds good!')).toBeVisible()
  await expect(page.getByText('The update follows the negative gradient.')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'WHAT THE BOOK SAYS' })).toHaveCount(0)
  await page.getByText('View References (1)').click()
  await expect(page.getByText('text · PDF page 13')).toBeVisible()
  await send('Compare bias and variance, explaining each in detail.')
  await expect(page.getByRole('heading', { name: 'WHAT THE BOOK SAYS' })).toHaveCount(1)
  await expect(page.getByText('Evidence about variance.')).toBeVisible()
  await send('Explain the gradient descent formula and its parts.')
  await expect(page.getByRole('heading', { name: 'WHAT THE BOOK SAYS' })).toHaveCount(2)
  await expect(page.getByRole('heading', { name: 'NIDUSLAB EXPLANATION' })).toHaveCount(2)
  await expect(page.getByText('new weights = old weights − learning rate × gradient')).toBeVisible()
})
