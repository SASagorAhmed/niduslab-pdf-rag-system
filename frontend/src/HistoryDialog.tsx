import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'

export default function HistoryDialog({ title, children, close }: {
  title: string; children: ReactNode; close: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  return <dialog ref={dialog} className="history-dialog settings-modal" aria-labelledby="history-dialog-title"
    onCancel={event => { event.preventDefault(); close() }}>
    <h2 id="history-dialog-title">{title}</h2>
    {children}
  </dialog>
}
