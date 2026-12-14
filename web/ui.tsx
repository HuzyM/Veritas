import { useLayoutEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { verdictFor } from './model'
import type { Snapshot } from './model'

const icons = {
  activity: 'M2 12h4l3-7 4 14 3-7h6',
  arrow: 'M6 18 18 6M8 6h10v10',
  branch: 'M6 3v12m3 3a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm12-12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm-3 3c0 5-4 8-9 8',
  check: 'm5 12 4 4L19 6',
  chevron: 'm9 6 6 6-6 6',
  close: 'm6 6 12 12m0-12L6 18',
  code: 'm8 7-5 5 5 5m8-10 5 5-5 5m-3-14-2 18',
  file: 'M5 3h9l5 5v13H5zm9 0v6h5M8 13h8m-8 4h8',
  help: 'M9 9a3 3 0 1 1 4 3v2m0 3h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Z',
  menu: 'M3 5h18v14H3zM9 5v14',
  moon: 'M21 13a9 9 0 0 1-10-10A9 9 0 1 0 21 13Z',
  plus: 'M12 5v14M5 12h14',
  refresh: 'M20 11a8 8 0 1 0-1.7 6m2-11v5h-5',
  search: 'M16 16l5 5M18 11A7 7 0 1 1 4 11a7 7 0 0 1 14 0Z',
  shield: 'M12 22c4-2 8-5 8-10V6l-8-4-8 4v6c0 5 4 8 8 10zm-3-10 2 2 4-4',
  signout: 'M10 17l5-5-5-5m5 5H3m9-8h8v16h-8',
  sun: 'M12 3v2m0 14v2M3 12h2m14 0h2M6 6l1 1m10 10 1 1m-12 0 1-1M17 7l1-1m-2 5a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  warning: 'm12 3 10 17H2zm0 6v4m0 3h.01',
}
export type IconName = keyof typeof icons

export function Icon({ name }: { name: IconName }) {
  return <svg viewBox="0 0 24 24" aria-hidden="true" className="icon"><path d={icons[name]} /></svg>
}

export function Brand() {
  return <span className="brand"><span className="brand-mark" aria-hidden="true">V</span>Veritas</span>
}

export function Badge({ run }: { run: Snapshot }) {
  const label = verdictFor(run)
  const tone = run.report?.classification ?? run.status
  return <span className="badge" data-tone={tone}><span aria-hidden="true" />{label}</span>
}

export function Dialog({ title, close, children, wide = false, className = '' }: {
  title: string; close: () => void; children: ReactNode; wide?: boolean; className?: string
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const host = dialog.current!
    const previous = document.activeElement
    host.showModal()
    host.querySelector<HTMLElement>('[data-initial-focus]')?.focus()
    return () => {
      host.close()
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus()
    }
  }, [])

  return <dialog ref={dialog} className={'dialog ' + (wide ? 'dialog-wide ' : '') + className}
    aria-label={title} onCancel={event => { event.preventDefault(); close() }}>
    <header className="dialog-heading">
      <h2>{title}</h2>
      <button className="icon-button" type="button" aria-label="Close dialog" onClick={close}><Icon name="close" /></button>
    </header>
    <div className="dialog-body">{children}</div>
  </dialog>
}

export function Notice({ title, children, danger = false }: { title: string; children?: ReactNode; danger?: boolean }) {
  return <div className={'notice' + (danger ? ' danger' : '')} role={danger ? 'alert' : undefined}>
    <Icon name="warning" />
    <div><strong>{title}</strong>{children && <div>{children}</div>}</div>
  </div>
}
