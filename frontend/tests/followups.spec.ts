import { expect, test } from '@playwright/test'

test('book sections and follow-ups keep references and use the chat workflow', async ({ page }) => {
  const questions: string[] = []
  const quote = 'Definition 3.3.1 (Overfitting).'
  await page.route('**/ui/ask', async route => {
    questions.push(route.request().postDataJSON().question)
    await route.fulfill({json: questions.length === 1 ? {
      answer: 'The model learns noise in the training data.',
      sources: [{section:'3.3 Overfitting', page:16, type:'text', label:''}],
      evidence:[[quote]], book_passages:[quote],
      related_topics:[{title:'Overfitting',source_index:0},{title:'Invalid',source_index:6}],
      suggested_questions:[{question:'How does the book explain Overfitting?',source_index:0}],
    } : {answer:"I don't know. This information is not available in the provided book.", sources:[]}})
  })
  await page.goto('/')
  const input = page.getByRole('textbox', {name:'Question'})
  await input.fill('Why do models learn noise?')
  await page.getByLabel('Send question').click()
  await expect(page.getByText('The model learns noise in the training data.')).toBeVisible()
  await expect(page.getByRole('heading', {name:'WHAT THE BOOK SAYS'})).toHaveCount(0)
  await page.getByText('View References (1)').click()
  await expect(page.getByLabel('Supporting passages')).toContainText(quote)
  await expect(page.getByRole('button', {name:'Invalid'})).toHaveCount(0)
  await page.getByRole('button', {name:'How does the book explain Overfitting?'}).click()
  await expect(input).toHaveValue('How does the book explain Overfitting?')
  await page.getByRole('button', {name:'Overfitting',exact:true}).click()
  await expect(page.getByText(/I don't know/)).toBeVisible()
  expect(questions).toEqual(['Why do models learn noise?', 'What does the book say about Overfitting?'])
  await expect(page.getByRole('heading',{name:'Related Topics'})).toHaveCount(1)
})
