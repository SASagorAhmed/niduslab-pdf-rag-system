export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '')
export function apiUrl(path: string): string {
  if (!API_BASE_URL) return path
  return API_BASE_URL + (path.startsWith('/') ? path : '/' + path)
}
export const PDF_URL = apiUrl('/reference/Machine_Learning_Essentials.pdf')

const DEVICE_ID_KEY = 'nidus-device-id'
const DEVICE_CONSENT_KEY = 'nidus-device-consent'
const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
export type DeviceConsent = 'granted' | 'declined' | null
let sessionDeviceId: string | null = null

export function getDeviceConsent(): DeviceConsent {
  try {
    const raw = localStorage.getItem(DEVICE_CONSENT_KEY)
    if (raw === 'granted' || raw === 'declined') return raw
  } catch { /* Storage unavailable. */ }
  return null
}

export function getStoredDeviceId(): string | null {
  try {
    const raw = localStorage.getItem(DEVICE_ID_KEY)
    if (raw && UUID_V4.test(raw)) return raw
  } catch { /* Storage unavailable. */ }
  return sessionDeviceId
}

export function saveDeviceId(value: string | null) {
  if (!value || !UUID_V4.test(value)) return
  sessionDeviceId = value
  if (getDeviceConsent() !== 'granted') return
  try { localStorage.setItem(DEVICE_ID_KEY, value) } catch { /* Storage unavailable. */ }
}

export function ensurePersistentDeviceId(): string {
  const existing = getStoredDeviceId()
  const chosen = existing ?? crypto.randomUUID()
  sessionDeviceId = chosen
  if (getDeviceConsent() === 'granted') {
    try { localStorage.setItem(DEVICE_ID_KEY, chosen) } catch { /* Storage unavailable. */ }
  }
  return chosen
}

export function setDeviceConsent(choice: 'granted' | 'declined') {
  try { localStorage.setItem(DEVICE_CONSENT_KEY, choice) } catch { /* Storage unavailable. */ }
  if (choice === 'granted') {
    const chosen = getStoredDeviceId() ?? crypto.randomUUID()
    sessionDeviceId = chosen
    try { localStorage.setItem(DEVICE_ID_KEY, chosen) } catch { /* Storage unavailable. */ }
  } else {
    sessionDeviceId = null
    try { localStorage.removeItem(DEVICE_ID_KEY) } catch { /* Storage unavailable. */ }
  }
}

function historyHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra ?? {}) }
  if (getDeviceConsent() !== 'declined') {
    const id = getStoredDeviceId() ?? ensurePersistentDeviceId()
    if (id) headers['X-Nidus-Device'] = id
  }
  return headers
}
export type Source = { section: string; page: number; type: 'text' | 'table' | 'figure' | 'formula'; label: string }
export type RelatedTopic = { title: string; source_index: number }
export type SuggestedQuestion = { question: string; source_index: number }
export type Figure = { figure_number: string; caption: string; pdf_page: number; asset_reference: string }
export type PipelineStep = { stage: string; label: string; ms: number }
export type PipelineTrace = { total_ms: number; cached?: boolean; steps: PipelineStep[]; client_total_ms?: number }
export type Answer = { answer: string; sources: Source[]; evidence?: string[][]; book_passages?: string[];
  related_topics?: RelatedTopic[]; suggested_questions?: SuggestedQuestion[]; figures?: Figure[];
  clarification?: string | null; search_interpretation?: string | null; insufficient?: boolean;
  route?: string | null; conversational_reply?: string | null; pipeline_trace?: PipelineTrace | null }
export type Turn = { id: string; question: string; answer?: Answer; error?: string; created_at?: string; answered_at?: string }
export type ChatSummary = { id: string; title: string; created_at?: string; updated_at?: string }
export type Chat = ChatSummary & { turns: Turn[]; draft?: boolean }

function isSource(value: unknown): value is Source {
  if (!value || typeof value !== 'object') return false
  const s = value as Source
  return Object.keys(s).length === 4 && typeof s.section === 'string' && !!s.section.trim()
    && Number.isInteger(s.page) && s.page >= 1 && s.page <= 48
    && ['text', 'table', 'figure', 'formula'].includes(s.type)
    && typeof s.label === 'string' && (s.type === 'figure' || s.type === 'table' ? !!s.label.trim() : !s.label)
}

export async function ask(question: string, saved?: { conversation: string; turn: string }, history: Turn[] = []): Promise<Answer> {
  let response: Response
  try {
    const options: RequestInit = { method: saved ? 'PUT' : 'POST',
      headers: saved ? historyHeaders({ 'Content-Type': 'application/json' }) : { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ question }), signal: AbortSignal.timeout(90000) }
    const context = history.filter(turn => turn.answer).slice(-5).map(turn => ({
      question: turn.question.slice(0, 4096),
      answer: [turn.answer!.conversational_reply, turn.answer!.answer].filter(Boolean).join('\n').slice(0, 4096),
      clarification: turn.answer!.clarification,
      sources: turn.answer!.sources,
    }))
    const uiOptions = !saved && context.length ? { ...options, body: JSON.stringify({ question, context }) } : options
    response = await fetch(apiUrl(saved ? '/ui/history/' + saved.conversation + '/turns/' + saved.turn : '/ui/ask'), uiOptions)
    if (!saved && (response.status === 404 || response.status === 405)) response = await fetch(apiUrl('/ask'), options)
  } catch {
    throw new Error('Could not reach the assistant. Check the backend and try again.')
  }
  if (!response.ok) {
    if (saved && [401, 404, 409, 503].includes(response.status)) {
      throw new Error('The question could not be saved to chat history. Reload the page and try again.')
    }
    if (response.status === 502) {
      const failure = await response.json().catch(() => null)
      if (failure?.detail === 'The answer could not be verified.') {
        throw new Error('The assistant could not complete citation verification against the book. Please try again.')
      }
      if (failure?.detail === "Today's Gemini daily quota has been reached. Please try again after the quota resets.") {
        throw new Error("Today's Gemini daily quota has been reached. Local calculations and table lookups still work; please try again after the quota resets.")
      }
      throw new Error('The answer provider is temporarily unavailable. Please try again.')
    }
    throw new Error(response.status === 422 ? 'Check your question and try a shorter version.' : 'The assistant is temporarily unavailable. Please try again.')
  }
  const data: unknown = await response.json().catch(() => null)
  if (!data || typeof data !== 'object' || typeof (data as Answer).answer !== 'string'
      || !Array.isArray((data as Answer).sources) || !(data as Answer).sources.every(isSource)) {
    throw new Error('The assistant returned an invalid response. Please try again.')
  }
  const { answer, sources, evidence } = data as Answer
  const valid = Array.isArray(evidence) && evidence.length === sources.length
    && evidence.every(quotes => Array.isArray(quotes) && quotes.every(q => typeof q === 'string' && q.trim()))
  const { book_passages, related_topics, suggested_questions } = data as Answer
  const { clarification, search_interpretation, insufficient } = data as Answer
  const { route, conversational_reply, pipeline_trace } = data as Answer
  const validTrace: PipelineTrace | undefined = pipeline_trace && typeof pipeline_trace === 'object'
    && typeof pipeline_trace.total_ms === 'number' && Number.isFinite(pipeline_trace.total_ms)
    && Array.isArray(pipeline_trace.steps)
    ? {
        total_ms: pipeline_trace.total_ms,
        cached: pipeline_trace.cached === true,
        steps: pipeline_trace.steps.filter(s => s && typeof s.stage === 'string' && typeof s.label === 'string'
          && typeof s.ms === 'number' && Number.isFinite(s.ms)),
      }
    : undefined
  function linked<T extends { source_index: number }>(items: T[] | undefined, label: (item: T) => unknown) {
    return Array.isArray(items) ? items.filter(item => item && Number.isInteger(item.source_index)
      && item.source_index >= 0 && item.source_index < sources.length && typeof label(item) === 'string').slice(0, 3) : []
  }
  return { answer, sources, figures: (data as Answer).figures, evidence: valid ? evidence : undefined,
    clarification: typeof clarification === 'string' ? clarification : undefined,
    search_interpretation: typeof search_interpretation === 'string' ? search_interpretation : undefined,
    insufficient: insufficient === true,
    route, conversational_reply, pipeline_trace: validTrace,
    book_passages: sources.length && Array.isArray(book_passages)
      ? book_passages.filter(p => typeof p === 'string' && valid && evidence.some(quotes => quotes.includes(p))) : [],
    related_topics: linked(related_topics, item => item.title),
    suggested_questions: linked(suggested_questions, item => item.question) }
}

async function historyRequest<T>(path = '', method = 'GET', body?: object, timeoutMs = 15000): Promise<T> {
  let response: Response
  try {
    const headers = historyHeaders(body ? { 'Content-Type': 'application/json' } : undefined)
    response = await fetch(apiUrl('/ui/history' + path), {
      method, cache: 'no-store', credentials: 'include', signal: AbortSignal.timeout(timeoutMs),
      headers: Object.keys(headers).length ? headers : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error('Chat history is temporarily unavailable. Please try again.')
  }
  if (!response.ok) throw new Error('Chat history is temporarily unavailable.')
  saveDeviceId(response.headers.get('X-Nidus-Device'))
  return response.status === 204 ? undefined as T : await response.json() as T
}

export const history = {
  list: async (query = ''): Promise<ChatSummary[]> => {
    try {
      return await historyRequest<ChatSummary[]>('?q=' + encodeURIComponent(query), 'GET', undefined, 12000)
    } catch (firstError) {
      if (query) throw firstError
      await new Promise(resolve => setTimeout(resolve, 600))
      return historyRequest<ChatSummary[]>('?q=', 'GET', undefined, 15000)
    }
  },
  restore: (id: string) => historyRequest<Chat>('/' + id),
  create: (id: string) => historyRequest<void>('/' + id, 'PUT'),
  rename: (id: string, title: string) => historyRequest<void>('/' + id, 'PATCH', { title }),
  delete: (id: string) => historyRequest<void>('/' + id, 'DELETE'),
  clear: () => historyRequest<void>('', 'DELETE'),
  async pdf(id: string): Promise<Blob> {
    const headers = historyHeaders()
    const response = await fetch(apiUrl('/ui/history/' + id + '/export.pdf'), {
      cache: 'no-store', credentials: 'include', signal: AbortSignal.timeout(30000),
      headers: Object.keys(headers).length ? headers : undefined,
    })
    if (!response.ok || !response.headers.get('Content-Type')?.startsWith('application/pdf')) {
      throw new Error('The conversation PDF could not be downloaded.')
    }
    return response.blob()
  },
}
