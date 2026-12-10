import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { ArrowRight, ArrowUp, BookOpen, Check, ChevronDown, Clock, Copy, Download, Ellipsis, FileText, FlaskConical, FunctionSquare, Image as ImageIcon, Menu, MessageSquare, Moon, Pencil, Plus, Settings, Sun, Table2, Trash2, X } from 'lucide-react'
import { flushSync } from 'react-dom'
import book from './page-labels.json'
import { ask, getDeviceConsent, getStoredDeviceId, history, PDF_URL, setDeviceConsent } from './api'
import type { Answer, Chat, DeviceConsent, Source, Turn } from './api'
import { conversationJson, conversationText, download, formatDurationMs, formattedDate } from './chatExport'
import HistoryDialog from './HistoryDialog'
import BookVisual from './BookVisual'

type Selection = { key: string; source: Source; quotes: string[] }
type HistoryAction = { kind: 'rename' | 'delete'; target: Chat } | { kind: 'clear' }
type ExportAction = 'pdf' | 'txt' | 'json' | 'copy' | 'print'
const Reader = lazy(() => import("./Reader"))
const MarkdownAnswer = lazy(() => import("./MarkdownAnswer"))
const id = () => crypto.randomUUID()
const blank = (): Chat => ({ id: id(), title: 'New conversation', created_at: new Date().toISOString(), turns: [], draft: true })
const prompts = [
  { icon: FlaskConical, title: 'Explore a concept', question: 'What is overfitting?' },
  { icon: ImageIcon, title: 'Read a figure', question: 'Loan tree: income above 40k, debt ratio 0.5. Approve?' },
  { icon: FunctionSquare, title: 'Work a calculation', question: 'House-price model: 70 m², 5 years old. Price?' },
]
const sourceIcons = { text: FileText, table: Table2, figure: ImageIcon, formula: FunctionSquare }

function showBookSections(answer: Answer) {
  const passages = answer.book_passages ?? []
  const prose = answer.answer.trim()
  if (!passages.some(passage => passage.trim() !== prose)) return false
  if (answer.sources.some(source => source.type === 'formula')) return true
  return passages.length > 1 && (prose.length >= 400 || prose.split(/\n\s*\n/).length > 1)
}
function restore(): Chat[] {
  try {
    const saved = JSON.parse(localStorage.getItem('nidus-chats-v1') ?? '[]') as Chat[]
    if (Array.isArray(saved) && saved.length) return saved.map(c => ({ ...c, turns: c.turns.filter(t => t.answer || t.error) }))
  } catch { /* Start a fresh local conversation when storage is unavailable. */ }
  return [blank()]
}

const SERVER_CACHE_KEY = 'nidus-server-cache-v1'
function readServerCache(): Chat[] {
  if (getDeviceConsent() === 'declined') return []
  const dev = getStoredDeviceId()
  if (!dev) return []
  try {
    const parsed = JSON.parse(localStorage.getItem(SERVER_CACHE_KEY) ?? 'null') as { deviceId?: string; chats?: Chat[] } | null
    if (parsed && parsed.deviceId === dev && Array.isArray(parsed.chats) && parsed.chats.length) {
      return parsed.chats.map(c => ({ ...c, draft: false, turns: Array.isArray(c.turns) ? c.turns.filter(t => t.answer || t.error) : [] }))
    }
  } catch { /* Ignore corrupted or unavailable cache. */ }
  return []
}
function writeServerCache(list: Chat[]) {
  if (getDeviceConsent() === 'declined') return
  const dev = getStoredDeviceId()
  if (!dev) return
  try {
    const persisted = list.filter(c => !c.draft).slice(0, 25)
    localStorage.setItem(SERVER_CACHE_KEY, JSON.stringify({ deviceId: dev, chats: persisted }))
  } catch { /* Storage quota is browser-managed. */ }
}
function clearServerCache() {
  try { localStorage.removeItem(SERVER_CACHE_KEY) } catch { /* Ignore storage errors. */ }
}

export default function App() {
  const [chats, setChats] = useState<Chat[]>(() => {
    const cached = readServerCache()
    return cached.length ? cached : [blank()]
  })
  const [active, setActive] = useState(() => {
    const cached = readServerCache()
    return cached.length ? cached[0].id : ''
  })
  const [mode, setMode] = useState<'loading' | 'server' | 'local'>('loading')
  const [historyNotice, setHistoryNotice] = useState('')
  const [historyBusy, setHistoryBusy] = useState(false)
  const [action, setAction] = useState<HistoryAction>()
  const [actionError, setActionError] = useState('')
  const [titleInput, setTitleInput] = useState('')
  const [notification, setNotification] = useState<{ text: string; error?: boolean }>()
  const [printText, setPrintText] = useState('')
  const [search, setSearch] = useState('')
  const [matches, setMatches] = useState<string[]>()
  const [searchVersion, setSearchVersion] = useState(0)
  const [input, setInput] = useState('')
  const [pending, setPending] = useState(false)
  const [elapsedSec, setElapsedSec] = useState(1)
  const [syncSec, setSyncSec] = useState(1)
  const [showPageLoader, setShowPageLoader] = useState(false)
  const [consent, setConsent] = useState<DeviceConsent>(() => getDeviceConsent())
  const [reader, setReader] = useState(false)
  const [page, setPage] = useState(1)
  const [labels, setLabels] = useState<string[]>(book.labels)
  const [selected, setSelected] = useState<Selection>()
  const [nav, setNav] = useState(false)
  const [settings, setSettings] = useState(false)
  const [expand, setExpand] = useState(() => localStorage.getItem('nidus-expand') === 'true')
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    try {
      const saved = localStorage.getItem('nidus-theme')
      if (saved === 'dark' || saved === 'light') return saved
    } catch { /* Default to light theme when storage is unavailable. */ }
    return 'light'
  })
  const [copy, setCopy] = useState('')
  const inFlight = useRef(false)
  const userInteracted = useRef(false)
  const loadedChats = useRef<Set<string>>(new Set(readServerCache().filter(c => c.turns.length > 0).map(c => c.id)))
  const modeRef = useRef<'loading' | 'server' | 'local'>('loading')
  const initPromise = useRef<Promise<'server' | 'local'>>(Promise.resolve('server'))
  const scroll = useRef<HTMLDivElement>(null)
  const textarea = useRef<HTMLTextAreaElement>(null)
  const chat = chats.find(c => c.id === active) ?? chats[0]

  useEffect(() => { modeRef.current = mode }, [mode])

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('nidus-theme', theme) } catch { /* Ignore storage errors. */ }
  }, [theme])

  useEffect(() => {
    if (!pending) { setElapsedSec(1); return }
    const started = performance.now()
    setElapsedSec(1)
    const timer = window.setInterval(() => setElapsedSec(Math.floor((performance.now() - started) / 1000) + 1), 250)
    return () => window.clearInterval(timer)
  }, [pending])

  useEffect(() => {
    if (mode !== 'loading' && !historyBusy) { setSyncSec(1); return }
    const started = performance.now()
    setSyncSec(1)
    const timer = window.setInterval(() => setSyncSec(Math.floor((performance.now() - started) / 1000) + 1), 250)
    return () => window.clearInterval(timer)
  }, [mode, historyBusy])

  useEffect(() => {
    if (mode !== 'loading') { setShowPageLoader(false); return }
    const timer = window.setTimeout(() => setShowPageLoader(true), 150)
    return () => window.clearTimeout(timer)
  }, [mode])

  useEffect(() => {
    let cancelled = false
    async function initialize(): Promise<'server' | 'local'> {
      if (getDeviceConsent() === 'declined') {
        if (!userInteracted.current) {
          const local = restore()
          setChats(local); setActive(local[0].id)
        }
        modeRef.current = 'local'
        setMode('local')
        setHistoryNotice('Device sync is off. Conversations stay only in this browser.')
        return 'local'
      }
      let entries: Awaited<ReturnType<typeof history.list>>
      try { entries = await history.list() }
      catch {
        if (cancelled) return 'local'
        if (!userInteracted.current) {
          const local = restore()
          setChats(local); setActive(local[0].id)
        }
        modeRef.current = 'local'
        setMode('local')
        setHistoryNotice('Server history unavailable. New messages stay in this browser.')
        return 'local'
      }
      if (cancelled) return 'server'
      const cachedById = new Map(readServerCache().map(c => [c.id, c]))
      const hydrateEntry = (entry: Awaited<ReturnType<typeof history.list>>[number]): Chat => {
        const hit = cachedById.get(entry.id)
        if (hit && hit.turns.length > 0 && hit.updated_at === entry.updated_at) {
          loadedChats.current.add(entry.id)
          return { ...entry, turns: hit.turns }
        }
        return { ...entry, turns: [] }
      }
      const first = entries[0]
      if (first) {
        if (userInteracted.current) {
          setChats(current => {
            const seen = new Set(current.map(c => c.id))
            return [...current, ...entries.filter(e => !seen.has(e.id)).map(hydrateEntry)]
          })
        } else {
          const cachedFirst = hydrateEntry(first)
          let initial: Chat = cachedFirst
          if (!loadedChats.current.has(first.id)) {
            try {
              initial = await history.restore(first.id)
              loadedChats.current.add(first.id)
            } catch {
              initial = { ...first, turns: [] }
              if (!cancelled) setHistoryNotice('Could not open the latest conversation. Select it to retry.')
            }
          }
          if (cancelled) return 'server'
          const rest = entries.slice(1).map(hydrateEntry)
          if (userInteracted.current) {
            setChats(current => {
              const seen = new Set(current.map(c => c.id))
              const extras = [initial, ...rest].filter(e => !seen.has(e.id))
              return [...current, ...extras]
            })
          } else {
            setChats([initial, ...rest])
            setActive(first.id)
          }
        }
      }
      modeRef.current = 'server'
      setMode('server')
      // Silently pre-warm up to 3 uncached recent chats in the background for 0ms instant switching.
      const toPrefetch = entries.slice(1, 4).filter(e => !loadedChats.current.has(e.id))
      if (toPrefetch.length) {
        void (async () => {
          for (const entry of toPrefetch) {
            if (cancelled || modeRef.current !== 'server') break
            if (loadedChats.current.has(entry.id)) continue
            try {
              const restored = await history.restore(entry.id)
              if (cancelled) break
              loadedChats.current.add(entry.id)
              setChats(cs => cs.map(c => c.id === entry.id && c.turns.length === 0 ? restored : c))
            } catch { /* Ignore background prefetch errors; click will retry on demand. */ }
          }
        })()
      }
      return 'server'
    }
    initPromise.current = initialize()
    return () => { cancelled = true }
  }, [consent])
  useEffect(() => {
    if (mode === 'local') {
      try { localStorage.setItem('nidus-chats-v1', JSON.stringify(chats)) } catch { /* Storage quota is browser-managed. */ }
    } else if (mode === 'server') {
      writeServerCache(chats)
    }
  }, [chats, mode])
  useEffect(() => {
    const query = search.trim()
    setMatches(undefined)
    if (mode !== 'server' || !query) return
    let cancelled = false
    const timer = setTimeout(() => {
      void history.list(query).then(results => {
        if (!cancelled) setMatches(results.map(c => c.id))
      }).catch(() => {
        if (!cancelled) setHistoryNotice('Could not search chat history.')
      })
    }, 200)
    return () => { cancelled = true; clearTimeout(timer) }
  }, [search, mode, searchVersion])
  useEffect(() => { scroll.current?.scrollTo(0, scroll.current.scrollHeight) }, [chat])
  useEffect(() => {
    const clearPrint = () => setPrintText('')
    window.addEventListener('afterprint', clearPrint)
    return () => window.removeEventListener('afterprint', clearPrint)
  }, [])
  useEffect(() => { if (textarea.current) { textarea.current.style.height = 'auto'; textarea.current.style.height = Math.min(textarea.current.scrollHeight, 130) + 'px' } }, [input])

  function switchChat(next: string) {
    setActive(next); setInput(''); setNav(false); setSelected(undefined); setReader(false); setPrintText('')
  }
  async function selectChat(next: string) {
    if (next === chat.id) { setNav(false); return }
    const existing = chats.find(c => c.id === next)
    if (mode === 'local' || existing?.draft || loadedChats.current.has(next) || (existing && existing.turns.length > 0)) {
      loadedChats.current.add(next)
      setHistoryNotice('')
      return switchChat(next)
    }
    setHistoryBusy(true)
    try {
      const restored = await history.restore(next)
      loadedChats.current.add(next)
      setChats(cs => cs.map(c => c.id === next ? restored : c))
      switchChat(next)
      setHistoryNotice('')
    } catch { setHistoryNotice('Could not restore this conversation.') }
    finally { setHistoryBusy(false) }
  }
  function newChat() {
    userInteracted.current = true
    const next = blank()
    setChats(cs => [next, ...cs])
    switchChat(next.id)
    textarea.current?.focus()
  }
  function openAction(next: HistoryAction) {
    setActionError('')
    if (next.kind === 'rename') setTitleInput(next.target.title)
    setAction(next)
  }
  async function manageHistory() {
    if (!action || historyBusy) return
    const title = titleInput.trim()
    if (action.kind === 'rename' && !title) return
    setActionError('')
    setHistoryBusy(true)
    try {
      if (action.kind === 'rename') {
        const target = action.target
        if (mode === 'server') await history.rename(target.id, title)
        setChats(cs => cs.map(c => c.id === target.id ? { ...c, title, updated_at: new Date().toISOString() } : c))
        setNotification({ text: 'Conversation renamed.' })
      } else if (action.kind === 'clear') {
        if (mode === 'server') { await history.clear(); clearServerCache(); loadedChats.current.clear() }
        else localStorage.removeItem('nidus-chats-v1')
        const fresh = blank()
        setChats([fresh])
        switchChat(fresh.id)
        setSearch('')
        setNotification({ text: 'All chats cleared.' })
      } else {
        const target = action.target
        if (mode === 'server') await history.delete(target.id)
        loadedChats.current.delete(target.id)
        if (target.id === active) {
          const fresh = blank()
          setChats(cs => [fresh, ...cs.filter(c => c.id !== target.id)])
          switchChat(fresh.id)
        } else setChats(cs => cs.filter(c => c.id !== target.id))
        setNotification({ text: 'Conversation deleted.' })
      }
      setSearchVersion(v => v + 1)
      setAction(undefined)
    } catch {
      setActionError('Could not save this change. Try again.')
    }
    finally { setHistoryBusy(false) }
  }
  async function exportConversation(format: ExportAction) {
    setHistoryBusy(true)
    try {
      if (format === 'pdf') download(await history.pdf(chat.id), chat, format)
      else {
        const snapshot = mode === 'server' ? await history.restore(chat.id) : chat
        if (format === 'json') download(new Blob([conversationJson(snapshot)], { type: 'application/json' }), snapshot, format)
        else {
          const content = conversationText(snapshot)
          if (format === 'txt') download(new Blob([content], { type: 'text/plain;charset=utf-8' }), snapshot, format)
          if (format === 'copy') await navigator.clipboard.writeText(content)
          if (format === 'print') {
            flushSync(() => setPrintText(content))
            window.print()
          }
        }
      }
      if (format === 'copy') setNotification({ text: 'Conversation copied.' })
      if (format === 'pdf' || format === 'txt' || format === 'json') setNotification({ text: format.toUpperCase() + ' download started.' })
    } catch { setNotification({ text: 'Could not ' + (format === 'copy' || format === 'print' ? format + ' this conversation.' : 'download this conversation.'), error: true }) }
    finally { setHistoryBusy(false) }
  }
  async function send(value: string) {
    const question = value.trim()
    if (!question || inFlight.current || historyBusy) return
    userInteracted.current = true
    inFlight.current = true
    setPending(true)
    setInput('')
    const turn = { id: id(), question, created_at: new Date().toISOString() }
    const target = chat.id
    const priorTurns = chat.turns
    const wasDraft = !!chat.draft
    setChats(cs => cs.map(c => c.id === target ? { ...c, title: c.turns.length || c.title !== 'New conversation' ? c.title : question.slice(0, 255), turns: [...c.turns, turn] } : c))
    let result: Pick<Turn, 'answer' | 'error'>
    const sendStarted = performance.now()
    try {
      const resolvedMode = modeRef.current === 'loading' ? await initPromise.current : modeRef.current
      if (resolvedMode === 'server' && wasDraft) {
        await history.create(target)
        setChats(cs => cs.map(c => c.id === target ? { ...c, draft: false } : c))
      }
      const answer = await ask(question, resolvedMode === 'server' ? { conversation: target, turn: turn.id } : undefined, priorTurns)
      const clientTotalMs = Math.round(performance.now() - sendStarted)
      if (answer.pipeline_trace) {
        answer.pipeline_trace = { ...answer.pipeline_trace, client_total_ms: clientTotalMs }
      }
      result = { answer }
      setSearchVersion(v => v + 1)
    }
    catch (error) { result = { error: error instanceof Error ? error.message : 'The question could not be sent.' } }
    setChats(cs => cs.map(c => c.id === target ? { ...c, turns: c.turns.map(t => t.id === turn.id ? { ...t, ...result } : t) } : c))
    inFlight.current = false
    setPending(false)
  }
  function openSource(key: string, source: Source, quotes: string[]) {
    setSelected({ key, source, quotes }); setPage(source.page); setReader(true)
  }
  async function copyAnswer(turn: Turn) {
    try { await navigator.clipboard.writeText(turn.answer!.answer); setCopy(turn.id) }
    catch { setCopy(turn.id + '-error') }
  }

  function handleConsent(choice: 'granted' | 'declined') {
    const wasLocal = modeRef.current === 'local'
    setDeviceConsent(choice)
    setConsent(choice)
    if (choice === 'declined') {
      clearServerCache()
      loadedChats.current.clear()
      modeRef.current = 'local'
      setMode('local')
      setHistoryNotice('Device sync is off. Conversations stay only in this browser.')
      setNotification({ text: 'Using browser-only session mode.' })
    } else {
      setHistoryNotice('')
      if (wasLocal) {
        modeRef.current = 'loading'
        setMode('loading')
      }
      setNotification({ text: 'Anonymous device ID saved for chat history sync.' })
    }
  }

  const busy = pending || historyBusy
  const canExport = mode === 'server' ? !chat.draft : chat.turns.length > 0
  const historyEntries = chats.filter(c => mode === 'server' ? !c.draft : c.turns.length)
  const visibleHistory = historyEntries.filter(c => !search.trim() || (mode === 'server' && matches
    ? matches.includes(c.id)
    : [c.title, ...c.turns.map(t => t.question)].some(value => value.toLowerCase().includes(search.trim().toLowerCase()))))

  return <div className={'app ' + (reader ? 'with-reader ' : '') + (printText ? 'printing-conversation' : '')}>
    {nav && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setNav(false)}/>}
    <aside className={'sidebar ' + (nav ? 'sidebar-open' : '')} aria-label="Navigation">
      <div className="brand"><span className="brand-icon"><BookOpen size={21}/></span><div>NidusLab<small>AI Assistant</small></div></div>
      <button className="new-chat" disabled={busy} onClick={() => void newChat()}><Plus size={17}/> New chat</button>
      <nav><button className="nav-item" onClick={() => { setSelected(undefined); setPage(1); setReader(true); setNav(false) }}><BookOpen size={16}/> Reference book</button></nav>
      <div className="history"><h2>Chat history</h2>
        <input className="history-search" type="search" aria-label="Search conversations" placeholder="Search conversations" maxLength={255} value={search} onChange={e => setSearch(e.target.value)}/>
        <p aria-live="polite" hidden={!historyNotice}>{historyNotice}</p>
        {mode === 'loading' ? <div className="history-skeleton" aria-label="Loading conversations"><span/><span/><span/></div> : <>
          {!visibleHistory.length && <p>{search.trim() ? 'No matching conversations.' : 'Your conversations will appear here.'}</p>}
          {visibleHistory.map(c => <div className="history-row" key={c.id}>
            <button className={'history-item ' + (c.id === active ? 'active' : '')} disabled={busy} aria-label={c.title} title={c.title} onClick={() => void selectChat(c.id)}><MessageSquare size={15}/><span>{c.title}{c.created_at && <time dateTime={c.created_at}>{formattedDate(c.created_at)}</time>}</span></button>
            <details className="history-menu">
              <summary className="icon" aria-label={'Actions for ' + c.title}><Ellipsis size={18}/></summary>
              <div className="history-menu-items">
                <button disabled={busy} onClick={e => { e.currentTarget.closest('details')!.open = false; openAction({ kind: 'rename', target: c }) }}><Pencil size={14}/> Rename</button>
                <button disabled={busy} className="danger-text" onClick={e => { e.currentTarget.closest('details')!.open = false; openAction({ kind: 'delete', target: c }) }}><Trash2 size={14}/> Delete</button>
              </div>
            </details>
          </div>)}
        </>}
      </div>
      <button className="nav-item settings" onClick={() => { setSettings(true); setNav(false) }}><Settings size={17}/> Settings</button>
    </aside>

    <main className="chat">
      <header className="topbar">
        {(mode === 'loading' || historyBusy) && <div className="top-progress" role="progressbar" aria-label="Loading"/>}
        <button className="icon mobile-menu" aria-label="Open navigation" onClick={() => setNav(true)}><Menu size={21}/></button>
        <span className="topbar-title">Research workspace{(mode === 'loading' || historyBusy) && <span className="mini-loader" role="status" aria-live="polite"><span className="mini-spinner" aria-hidden="true"/><span>Syncing</span><span className="mini-timer">{syncSec}s</span></span>}</span>
        <div className="topbar-actions">
          <button className="book-toggle theme-toggle" type="button" aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}>
            {theme === 'dark' ? <Sun size={16}/> : <Moon size={16}/>}<span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
          </button>
          {canExport && <details className="export-menu">
            <summary className="book-toggle"><Download size={16}/> Export</summary>
            <div className="history-menu-items">
              {([['pdf', 'Download PDF'], ['txt', 'Download TXT'], ['json', 'Download JSON'], ['copy', 'Copy conversation'], ['print', 'Print conversation']] as const).map(([format, label]) =>
                <button key={format} disabled={busy || (format === 'pdf' && mode !== 'server')} onClick={e => { e.currentTarget.closest('details')!.open = false; void exportConversation(format) }}>{label}</button>)}
            </div>
          </details>}
          <button className="book-toggle book-btn" onClick={() => { if (reader) setReader(false); else { setPage(selected?.source.page ?? 1); setReader(true) } }}><BookOpen size={16}/><span>{reader ? 'Close reader' : 'Open book'}</span></button>
        </div>
      </header>
      <div className="conversation" ref={scroll} aria-label="Conversation">
        {mode === 'loading' && showPageLoader && chat.turns.length === 0 ? <section className="page-loader" role="status" aria-live="polite">
          <div className="loader-ring" aria-hidden="true"><BookOpen size={26}/></div>
          <h2>Loading NidusLab…</h2>
          <p>Syncing your workspace and textbook references… {syncSec}s</p>
        </section> : chat.turns.length === 0 ? <section className="welcome">
          <div className="welcome-icon"><BookOpen strokeWidth={1.65} size={36}/></div>
          <h1>Ask the book.</h1>
          <p>Explore <em>Machine Learning Essentials</em> with answers you can trace back to the original page.</p>
          <div className="prompts">{prompts.map(({ icon: Icon, title, question }) => <button key={title} disabled={busy} onClick={() => void send(question)}><Icon size={17}/><span><strong>{title}</strong><small>{question}</small></span><ArrowRight className="prompt-arrow" size={15}/></button>)}</div>
        </section> : <div className="messages">
          {chat.turns.map(turn => <article key={turn.id} className="turn">
            <div className="question">{turn.question}</div>
            <section className="reply" aria-label="Assistant answer">
              <div className="reply-icon"><BookOpen size={17}/></div>
              <div className="reply-body">
                {turn.error ? <div className="reply-error" role="alert">{turn.error} <button disabled={pending} onClick={() => setInput(turn.question)}>Edit question</button></div> : turn.answer ? <>
                  {turn.answer.pipeline_trace && (() => {
                    const trace = turn.answer!.pipeline_trace!
                    const networkMs = typeof trace.client_total_ms === 'number'
                      ? Math.max(0, Math.round(trace.client_total_ms - trace.total_ms))
                      : 0
                    const displayTotal = networkMs >= 100 && typeof trace.client_total_ms === 'number'
                      ? trace.client_total_ms
                      : trace.total_ms
                    const allSteps = networkMs >= 100
                      ? [...trace.steps, { stage: 'network_db', label: 'Network & database round-trip', ms: networkMs }]
                      : trace.steps
                    const denom = Math.max(displayTotal, 1)
                    return <details className="trace-panel" aria-label="Response analysis timing">
                      <summary className="trace-summary">
                        <Clock size={13}/>
                        <span>{trace.cached ? 'Cached' : 'Thought for'} {formatDurationMs(displayTotal)}{allSteps.length > 0 ? ' · ' + allSteps.length + (allSteps.length === 1 ? ' step' : ' steps') : ''}</span>
                        <ChevronDown size={13} className="trace-chevron"/>
                      </summary>
                      <ol className="trace-steps">
                        {allSteps.map(step => {
                          const pct = Math.min(100, Math.max(3, Math.round((step.ms / denom) * 100)))
                          return <li key={step.stage} className={'trace-step' + (step.stage === 'network_db' ? ' trace-step-muted' : '')}>
                            <div className="trace-step-row">
                              <span className="trace-step-label">{step.label}</span>
                              <span className="trace-step-ms">{formatDurationMs(step.ms)}</span>
                            </div>
                            <div className="trace-bar" aria-hidden="true"><span className="trace-bar-fill" style={{ width: pct + '%' }}/></div>
                          </li>
                        })}
                      </ol>
                    </details>
                  })()}
                  {turn.answer.conversational_reply && <p>{turn.answer.conversational_reply}</p>}
                  {turn.answer.search_interpretation && <small className="search-interpretation">Searched for: {turn.answer.search_interpretation}</small>}
                  {showBookSections(turn.answer) && <>
                    <section className="book-followups" aria-label="WHAT THE BOOK SAYS">
                      <h3>WHAT THE BOOK SAYS</h3>
                      {turn.answer.book_passages?.map(passage => <blockquote key={passage}>{passage}</blockquote>)}
                    </section>
                    <h3 className="book-followup-heading">NIDUSLAB EXPLANATION</h3>
                  </>}
                  <div className="markdown"><Suspense fallback={<p>{turn.answer.answer}</p>}><MarkdownAnswer content={turn.answer.answer.replace(/\n(?=Substitute:|Step \d+:|Result:)/g, '\n\n')}/></Suspense></div>
                  {turn.answer.sources.some(source => source.type === 'figure' || source.type === 'table') &&
                    <div className="book-visuals" aria-label="Original book visuals">
                      {turn.answer.sources.map((source, index) => {
                        if (source.type !== 'figure' && source.type !== 'table') return null
                        const key = turn.id + '-' + index
                        return <BookVisual key={key} source={source} open={() => openSource(key, source, turn.answer?.evidence?.[index] ?? [])}/>
                      })}
                    </div>}
                  {turn.answer.sources.length > 0 && <details className="references" ref={node => { if (node && !node.dataset.initialized) { node.open = expand; node.dataset.initialized = "true" } }}>
                    <summary><BookOpen size={17}/> View References ({turn.answer.sources.length}) <ChevronDown size={16} className="reference-chevron"/></summary>
                    {!showBookSections(turn.answer) && !!turn.answer.book_passages?.length &&
                      <div className="book-followups" aria-label="Supporting passages">
                        {turn.answer.book_passages.map(passage => <blockquote key={passage}>{passage}</blockquote>)}
                      </div>}
                    <div className="reference-list">{turn.answer.sources.map((source, i) => {
                      const key = turn.id + '-' + i, Icon = sourceIcons[source.type], printed = labels[source.page - 1]
                      return <div key={key} className={'reference ' + (selected?.key === key ? 'selected' : '')}>
                        <span className="reference-icon"><Icon size={17}/></span><div><strong>{source.section}</strong><small>{source.type} · PDF page {source.page}{printed && printed !== String(source.page) ? ' · Printed ' + printed : ''}{source.label ? ' · ' + source.label : ''}</small></div>
                        <button onClick={() => openSource(key, source, turn.answer?.evidence?.[i] ?? [])} aria-pressed={selected?.key === key}>View Page <ArrowRight size={14}/></button>
                      </div>
                    })}</div>
                  </details>}
                  {!!turn.answer.related_topics?.length && <section className="book-followups" aria-label="Related Topics">
                    <h3>Related Topics</h3>
                    <div className="book-followup-links">{turn.answer.related_topics.map(topic => <button key={topic.title}
                      type="button" disabled={pending} onClick={() => void send("What does the book say about " + topic.title + "?")}
                      title={turn.answer?.sources[topic.source_index]?.section}>{topic.title}</button>)}</div>
                  </section>}
                  {!!turn.answer.suggested_questions?.length && <section className="book-followups" aria-label="Suggested Questions">
                    <h3>Suggested Questions</h3>
                    <div className="book-followup-links">{turn.answer.suggested_questions.map(item => <button key={item.question}
                      type="button" disabled={pending} onClick={() => { setInput(item.question); textarea.current?.focus() }}
                      title={turn.answer?.sources[item.source_index]?.section}>{item.question}</button>)}</div>
                  </section>}
                  <button className="icon copy" aria-label="Copy answer" title="Copy answer" onClick={() => void copyAnswer(turn)}>{copy === turn.id ? <Check size={16}/> : <Copy size={16}/>}</button>{copy === turn.id + '-error' && <small role="status">Clipboard unavailable.</small>}
                </> : pending ? <div className="thinking" role="status" aria-live="polite"><span className="thinking-spinner" aria-hidden="true"/><span className="thinking-label">Thinking…</span><span className="thinking-timer">{elapsedSec}s</span></div>
                  : <div className="reply-error">No answer was saved. <button onClick={() => setInput(turn.question)}>Edit question</button></div>}
              </div>
            </section>
          </article>)}
        </div>}
      </div>
      {consent === null && <aside className="consent-bar" role="region" aria-label="Device history permission">
        <div className="consent-text">
          <strong>Save chat history on this device?</strong>
          <span>NidusLab stores only a random anonymous device ID in this browser to keep your chats synced — no personal data is collected.</span>
        </div>
        <div className="consent-actions">
          <button type="button" className="consent-secondary" onClick={() => handleConsent('declined')}>Session only</button>
          <button type="button" className="consent-primary" onClick={() => handleConsent('granted')}>Allow &amp; save</button>
        </div>
      </aside>}
      <footer className="composer-wrap">
        <form className="composer" onSubmit={e => { e.preventDefault(); void send(input) }}><textarea ref={textarea} aria-label="Question" placeholder="Ask a question about the book…" rows={1} maxLength={4096} value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(input) }
        }}/><button type="submit" aria-label="Send question" disabled={busy || !input.trim()}><ArrowUp size={21}/></button></form>
        <small>Answers use Machine Learning Essentials. Open a reference to check the source.</small>
      </footer>
    </main>

    {reader && <Suspense fallback={<aside className="reader"><p className="loading-text">Opening reference reader…</p></aside>}><Reader url={PDF_URL} page={page} setPage={setPage} selection={selected} close={() => setReader(false)} setLabels={setLabels}/></Suspense>}
    {settings && <div className="modal-backdrop" onClick={() => setSettings(false)}><section className="settings-modal" role="dialog" aria-modal="true" aria-label="Settings" onClick={e => e.stopPropagation()}><header><h2>Settings</h2><button className="icon" aria-label="Close settings" onClick={() => setSettings(false)}><X size={18}/></button></header><div className="settings-list"><label><input type="checkbox" checked={expand} onChange={e => { setExpand(e.target.checked); localStorage.setItem('nidus-expand', String(e.target.checked)) }}/> Expand references by default</label><label><input type="checkbox" checked={theme === 'dark'} onChange={e => setTheme(e.target.checked ? 'dark' : 'light')}/> Dark mode</label><label><input type="checkbox" checked={consent !== 'declined'} onChange={e => handleConsent(e.target.checked ? 'granted' : 'declined')}/> Save anonymous device ID for synced history</label></div><p>{mode === 'server' ? 'Saved conversations are linked to this browser via an anonymous device ID.' : 'Local history is saved only in this browser.'}</p>
      <button className="danger-text clear-history" disabled={busy} onClick={() => { setSettings(false); openAction({ kind: 'clear' }) }}>Clear All Chats</button>
    </section></div>}
    {action && <HistoryDialog title={action.kind === 'rename' ? 'Rename conversation' : action.kind === 'delete' ? 'Delete conversation?' : 'Clear all chat history?'} close={() => { if (!historyBusy) setAction(undefined) }}>
      <form onSubmit={e => { e.preventDefault(); void manageHistory() }}>
        {action.kind === 'rename'
          ? <label className="rename-field">Conversation title<input autoFocus value={titleInput} onChange={e => setTitleInput(e.target.value)} maxLength={255} disabled={historyBusy}/></label>
          : <p>{action.kind === 'delete'
            ? <>“{action.target.title}” and its messages, citations, and figure metadata will be permanently deleted.</>
            : <>All {mode === 'local' ? 'locally stored' : 'saved'} conversations for this browser, their messages, citations, and figures will be permanently deleted.</>}</p>}
        {actionError && <p className="danger-text" role="alert">{actionError}</p>}
        <div className="history-dialog-actions">
          <button type="button" autoFocus={action.kind !== 'rename'} disabled={historyBusy} onClick={() => setAction(undefined)}>Cancel</button>
          <button type="submit" className={action.kind === 'rename' ? 'history-primary' : 'history-danger'} disabled={historyBusy || (action.kind === 'rename' && !titleInput.trim())}>
            {action.kind === 'rename' ? 'Save name' : action.kind === 'delete' ? 'Delete conversation' : 'Delete all chats'}
          </button>
        </div>
      </form>
    </HistoryDialog>}
    {notification && <div className={'history-toast' + (notification.error ? ' danger-text' : '')}>
      <span aria-live="polite">{notification.text}</span><button className="icon" aria-label="Dismiss notification" onClick={() => setNotification(undefined)}><X size={16}/></button>
    </div>}
    <div className="print-conversation">{printText}</div>
  </div>
}
