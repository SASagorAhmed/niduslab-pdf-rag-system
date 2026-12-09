import { useCallback, useEffect, useRef, useState } from 'react'
import { BookOpen, ChevronLeft, ChevronRight, Maximize, Minus, Plus, X } from 'lucide-react'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/TextLayer.css'
import { mapEvidence } from './evidence'
import type { Mark, Rect } from './evidence'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import type { Source } from './api'
import book from './page-labels.json'

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl

export default function Reader({ url, page, setPage, selection, close, setLabels }: {
  url: string; page: number; setPage: (page: number) => void; selection?: { key: string; source: Source; quotes: string[] }
  close: () => void; setLabels: (labels: string[]) => void
}) {
  const [count, setCount] = useState(0)
  const [zoom, setZoom] = useState(1)
  const [draft, setDraft] = useState(String(page))
  const [width, setWidth] = useState(490)
  const [ratio, setRatio] = useState<number>()
  const [expanded, setExpanded] = useState(false)
  const [error, setError] = useState('')
  const [file, setFile] = useState<{ data: Uint8Array }>()
  const [textReady, setTextReady] = useState<{ page: number; failed?: boolean }>()
  const [mapped, setMapped] = useState<{ key: string; marks: Mark[] }>()
  const sheet = useRef<HTMLDivElement>(null)
  const source = selection?.source
  const visibleSelection = source?.page === page ? selection : undefined
  const layout = String(page)
  const onTextReady = useCallback(() => setTextReady(previous => previous?.page === page && !previous.failed ? previous : { page }), [page])
  const onTextError = useCallback(() => setTextReady({ page, failed: true }), [page])
  const mapKey = visibleSelection ? visibleSelection.key + ':' + layout : ''
  const marks = mapped?.key === mapKey ? mapped?.marks ?? [] : []
  const loadError = "The reference PDF could not be opened. Check the local file and reopen the reader."
  const onDocumentError = useCallback(() => setError(loadError), [loadError])
  const onDocumentReady = useCallback(async (pdf: import("pdfjs-dist").PDFDocumentProxy) => {
    if (pdf.numPages !== 48) { setError('The reference PDF must contain 48 pages.'); return }
    setCount(pdf.numPages)
    try { setLabels(await pdf.getPageLabels() ?? []) } catch { setLabels([]) }
  }, [setLabels])
  const onPageReady = useCallback((pdfPage: import("pdfjs-dist").PDFPageProxy) => {
    const viewport = pdfPage.getViewport({ scale: 1 })
    setRatio(viewport.width / viewport.height)
  }, [])
  const panel = useRef<HTMLElement>(null)
  const scroller = useRef<HTMLDivElement>(null)
  useEffect(() => { setDraft(String(page)); scroller.current?.scrollTo(0, 0) }, [page])
  useEffect(() => {
    const el = scroller.current
    if (!el) return
    const observer = new ResizeObserver(() => setWidth(Math.max(130, el.clientWidth - 36)))
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  useEffect(() => {
    const onEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') setExpanded(false) }
    window.addEventListener('keydown', onEscape)
    return () => window.removeEventListener('keydown', onEscape)
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        const response = await fetch(url, { signal: controller.signal })
        if (!response.ok) throw new Error()
        const data = await response.arrayBuffer()
        const digest = await crypto.subtle.digest('SHA-256', data)
        const hash = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('')
        if (hash !== book.sha256) throw new Error()
        if (!controller.signal.aborted) setFile({ data: new Uint8Array(data) })
      } catch {
        if (!controller.signal.aborted) setError(loadError)
      }
    }
    void load()
    return () => controller.abort()
  }, [url, loadError])
  useEffect(() => {
    if (!visibleSelection || textReady?.page !== page || !sheet.current) return
    if (textReady.failed) { setMapped({ key: mapKey, marks: [] }); return }
    const surface = sheet.current
    const layer = surface.querySelector<HTMLElement>('.react-pdf__Page__textContent')
    if (!layer?.querySelector('span[role=presentation]')) return
    const task = requestAnimationFrame(() => {
      const result = mapEvidence(layer, surface, page, visibleSelection.quotes)
      setMapped(previous => previous?.key === mapKey && previous.marks.length && !result.length
        ? previous : { key: mapKey, marks: result })
      const first = result[0]?.lines[0]
      const scroll = scroller.current
      if (first && scroll) {
        const y = surface.getBoundingClientRect().top - scroll.getBoundingClientRect().top
          + scroll.scrollTop + first.y * surface.clientHeight
        scroll.scrollTo({ top: Math.max(0, y - 24) })
      }
    })
    return () => cancelAnimationFrame(task)
  }, [visibleSelection, textReady, layout, page, mapKey])
  const position = (r: Rect) => ({ left: r.x * 100 + '%', top: r.y * 100 + '%',
    width: r.width * 100 + '%', height: r.height * 100 + '%' })
  const jump = (value: number) => {
    if (Number.isInteger(value) && value >= 1 && value <= count) setPage(value)
    setDraft(String(Number.isInteger(value) && value >= 1 && value <= count ? value : page))
  }
  async function fullscreen() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else if (panel.current?.requestFullscreen) await panel.current.requestFullscreen()
      else setExpanded(v => !v)
    } catch { setExpanded(v => !v) }
  }
  return <aside ref={panel} className={'reader' + (expanded ? ' reader-full' : '')} aria-label="PDF reader">
    <header className="reader-head"><div className="reader-title"><BookOpen size={18}/><div><strong>Reference reader</strong><small>Machine Learning Essentials</small></div></div><button className="icon" aria-label="Close reader" onClick={close}><X size={19}/></button></header>
    <div className="tools">
      <button className="icon" title="Previous page" aria-label="Previous page" disabled={page <= 1 || !count} onClick={() => jump(page - 1)}><ChevronLeft size={17}/></button>
      <form className="page-form" onSubmit={e => { e.preventDefault(); jump(Number(draft)) }}><input aria-label="PDF page number" inputMode="numeric" value={draft} onChange={e => setDraft(e.target.value)} onBlur={() => jump(Number(draft))}/><span>/ {count || '…'}</span></form>
      <button className="icon" title="Next page" aria-label="Next page" disabled={!count || page >= count} onClick={() => jump(page + 1)}><ChevronRight size={17}/></button>
      <span className="tool-divider"/>
      <button className="icon" aria-label="Zoom out" disabled={zoom <= .5} onClick={() => setZoom(v => Math.max(.5, v - .25))}><Minus size={16}/></button>
      <button className="fit" onClick={() => setZoom(1)} title="Fit to width" aria-label="Fit to width">{zoom === 1 ? 'Fit' : Math.round(zoom * 100) + '%'}</button>
      <button className="icon" aria-label="Zoom in" disabled={zoom >= 2.5} onClick={() => setZoom(v => Math.min(2.5, v + .25))}><Plus size={16}/></button>
      <button className="icon ml-auto" aria-label="Fullscreen reader" onClick={fullscreen}><Maximize size={16}/></button>
    </div>
    {visibleSelection && <div className="reader-source">{source?.label || source?.section} · PDF page {page}
      {(!visibleSelection.quotes.length || (mapped?.key === mapKey && !marks.length)) && <span> · Evidence highlight unavailable</span>}
    </div>}
    <div ref={scroller} className="pdf-scroll">
      {error ? <p role="alert" className="reader-error">{error}</p> : <Document file={file} noData={<p className="loading-text">Loading the original PDF…</p>} loading={<p className="loading-text">Opening reference book…</p>} error={<p className="reader-error" role="alert">{loadError}</p>} onSourceError={onDocumentError} onLoadError={onDocumentError} onLoadSuccess={onDocumentReady}>
        {count > 0 && <div ref={sheet} className="pdf-sheet" style={{ width: width * zoom, aspectRatio: ratio }} data-pdf-page={page}><Page key={layout} pageNumber={page} onLoadSuccess={onPageReady} width={width} scale={zoom} renderAnnotationLayer={false} renderTextLayer onRenderTextLayerSuccess={onTextReady} onRenderTextLayerError={onTextError} loading={<p className="loading-text">Rendering page {page}…</p>} error={<p role="alert">This page could not be rendered.</p>}/>
          {marks.length > 0 && <div className="evidence-overlay" aria-hidden="true">{marks.map(mark =>
            <div key={mark.quote} data-evidence-page={mark.page}>
              {mark.frame && <span className="evidence-frame" style={position(mark.frame)}/>}
              {mark.lines.map((line, i) => <span key={i} className={'evidence-mark' + (
                source?.type === 'formula' || /\d\s*(?:[×=−÷%]|\.\d)/u.test(mark.quote) ? ' evidence-underline' : ''
              )} style={position(line)}/>)}
            </div>
          )}</div>}
        </div>}
      </Document>}
    </div>
  </aside>
}