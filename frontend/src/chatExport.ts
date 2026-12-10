import type { Chat } from './api'

export function formatDurationMs(ms: number) {
  return ms < 1000 ? Math.round(ms) + ' ms' : (ms / 1000).toFixed(2) + ' s'
}

export function formattedDate(date: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(date))
}

export function conversationText(chat: Chat) {
  const lines = [chat.title]
  if (chat.created_at) lines.push('Conversation created: ' + chat.created_at)
  for (const [index, turn] of chat.turns.entries()) {
    lines.push('', 'Question ' + (index + 1), turn.question)
    const answer = turn.answer
    if (!answer) {
      lines.push('', 'No answer was saved.')
      continue
    }
    if (answer.conversational_reply) lines.push('', answer.conversational_reply)
    if (answer.book_passages?.length) lines.push('', 'Book Answer', ...answer.book_passages)
    lines.push('', 'NidusLab Explanation', answer.answer)
    if (answer.sources.length) lines.push('', 'Verified PDF references')
    for (const [sourceIndex, source] of answer.sources.entries()) {
      lines.push([source.section, 'PDF page ' + source.page, source.type, source.label].filter(Boolean).join(' | '))
      lines.push(...(answer.evidence?.[sourceIndex] ?? []))
    }
    if (answer.figures?.length) lines.push('', 'Figure metadata')
    for (const figure of answer.figures ?? []) {
      lines.push('Figure ' + figure.figure_number + ' | PDF page ' + figure.pdf_page, figure.caption, figure.asset_reference)
    }
    if (answer.pipeline_trace && typeof answer.pipeline_trace.total_ms === 'number') {
      const trace = answer.pipeline_trace
      const total = 'Total: ' + formatDurationMs(trace.total_ms) + (trace.cached ? ' (cached)' : '')
      const steps = trace.steps.map(s => s.label + ': ' + formatDurationMs(s.ms)).join(' | ')
      lines.push('', 'Response timing', steps ? total + ' — ' + steps : total)
    }
  }
  return lines.join('\n') + '\n'
}

export function conversationJson(chat: Chat) {
  const { id, title, created_at, updated_at, turns } = chat
  return JSON.stringify({ id, title, created_at, updated_at, turns }, null, 2) + '\n'
}

export function download(blob: Blob, chat: Chat, extension: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'niduslab-' + chat.id + '.' + extension
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
}
