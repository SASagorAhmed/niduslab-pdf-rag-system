import { useEffect, useState } from 'react'
import { apiUrl } from './api'
import type { Source } from './api'

type OriginalVisual = {
  caption: string
  table: { headers: string[]; rows: string[][]; axis_labels?: { rows?: string; columns?: string } } | null
}

export default function BookVisual({ source, open }: { source: Source; open: () => void }) {
  const query = new URLSearchParams({ kind: source.type, page: String(source.page), label: source.label, section: source.section })
  const url = apiUrl('/ui/book-visual?' + query.toString())
  const [original, setOriginal] = useState<OriginalVisual>()
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setOriginal(undefined)
    setFailed(false)
    void fetch(url, { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]) }).then(async response => {
      if (!response.ok) throw new Error('Original visual unavailable')
      const data = await response.json() as OriginalVisual
      if (!controller.signal.aborted) setOriginal(data)
    }).catch(() => {
      if (!controller.signal.aborted) setFailed(true)
    })
    return () => controller.abort()
  }, [url])

  return <figure className="book-visual">
    <figcaption>
      <button type="button" onClick={open} aria-label={'Open ' + source.label + ' on PDF page ' + source.page}>
        <strong>{source.label}</strong><span>PDF page {source.page}</span>
      </button>
      {original?.caption && <p>{original.caption}</p>}
    </figcaption>
    {failed ? <p className="visual-unavailable">Original visual unavailable. Open the PDF reference above.</p>
      : original?.table ? <div className="book-table-scroll" onClick={open} tabIndex={0} role="region" aria-label={source.label + ' data'}>
        <table aria-label={source.label}>
          {original.table.axis_labels && <caption>
            {original.table.axis_labels.rows && <>Rows: {original.table.axis_labels.rows} </>}
            {original.table.axis_labels.columns && <>Columns: {original.table.axis_labels.columns}</>}
          </caption>}
          <thead><tr>{original.table.headers.map((header, column) => <th scope="col" key={column}>{header}</th>)}</tr></thead>
          <tbody>{original.table.rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column}>{cell}</td>)}</tr>)}</tbody>
        </table>
      </div> : original && <button className="book-visual-image" type="button" onClick={open} aria-label={'View original ' + source.label}>
        <img src={url + '&image=true'} alt={source.label + '. ' + original.caption} loading="lazy" onError={() => setFailed(true)}/>
      </button>}
  </figure>
}
