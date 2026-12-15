import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent as ReactKeyboardEvent, MouseEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ApiError, cancelRun, createRun, endSession, problem, startSession, writeDecision } from './api'
import { Intake } from './intake'
import { CaseEvidence, Inspector, RunDetail, TraceEvidence } from './evidence'
import { amount, caseResults, decisionLabels, ruleLabels, statusLabels, titleFor, verdictFor } from './model'
import type { DecisionAction, Rule, Snapshot } from './model'
import { Badge, Brand, Dialog, Icon, Notice } from './ui'
import { useRoute, useTrace, useWorkspace } from './use-workspace'
import './workspace.css'

const revision = document.querySelector<HTMLMetaElement>('meta[name="revision"]')?.content
const branchLabel = revision && revision === import.meta.env.VITE_STAGING_REVISION
  ? 'Git branch staging' : 'Branch unavailable'
const preview = document.querySelector('meta[name="preview"]') !== null
type Theme = 'light' | 'dark'
type Case = ReturnType<typeof caseResults>[number]
type Modal =
  | { type: 'new' | 'search' | 'shortcuts' | 'navigation' | 'intake' }
  | { type: 'decision' | 'cancel' | 'trace'; run: Snapshot }
  | { type: 'attempts'; entry: Case }

function useTheme() {
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = localStorage.getItem('veritas-theme')
    if (saved === 'light' || saved === 'dark') return saved
    return 'dark'
  })
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('veritas-theme', theme)
  }, [theme])
  return { theme, toggleTheme: () => setTheme(theme === 'dark' ? 'light' : 'dark') }
}

function SignIn({ expired, signedIn }: { expired: boolean; signedIn: (csrf: string) => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const passwordInput = useRef<HTMLInputElement>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const password = passwordInput.current!.value
    passwordInput.current!.value = ''
    setBusy(true)
    setError('')
    try {
      const { csrf } = await startSession(password)
      signedIn(csrf)
    } catch (failure) {
      setError(failure instanceof ApiError && failure.status === 401 ? 'The owner password is incorrect.' : problem(failure))
    } finally {
      setBusy(false)
    }
  }

  return <main className="sign-in" id="main-content" tabIndex={-1}>
    <div className="sign-in-card">
      <Brand />
      <h1>Sign in to Veritas</h1>
      <p>Review the pinned shipping fixture in your private workspace.</p>
      {expired && <Notice title="Session expired">Sign in again to reopen the workspace.</Notice>}
      <form onSubmit={event => void submit(event)}>
        <label htmlFor="owner-password">Owner password</label>
        <input id="owner-password" ref={passwordInput} type="password" autoComplete="current-password" maxLength={512} required />
        {error && <p className="negative" role="alert">{error}</p>}
        <button className="button primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </div>
  </main>
}

function App() {
  const { theme, toggleTheme } = useTheme()
  const [csrf, setCsrf] = useState('')
  const [expired, setExpired] = useState(false)
  const expire = useCallback(() => {
    setCsrf('')
    setExpired(true)
  }, [])
  const signedOut = () => {
    setCsrf('')
    setExpired(false)
  }
  return csrf
    ? <Workspace csrf={csrf} theme={theme} toggleTheme={toggleTheme} expire={expire} signedOut={signedOut} />
    : <SignIn expired={expired} signedIn={setCsrf} />
}

function Navigation({ listOpen, openList, showSearch, newRun, shortcuts, intake, signingOut, signOut }: {
  listOpen: boolean; openList: () => void; showSearch: () => void; newRun: () => void
  shortcuts: () => void; intake: () => void; signingOut: boolean; signOut: () => void
}) {
  return <>
    <div className="nav-brand"><Brand />
      <button type="button" className="icon-button" aria-label="Search investigations" title="Search investigations (Ctrl+K)" onClick={showSearch}><Icon name="search" /></button>
    </div>
    {!preview && <button className="button nav-new" type="button" onClick={newRun}><Icon name="plus" />New investigation</button>}
    <nav className="navigation" aria-label="Workspace">
      <button className="nav-item" type="button" onClick={openList} aria-current={listOpen ? 'page' : undefined}><Icon name="branch" />Investigations</button>
      {!preview && <button className="nav-item" type="button" onClick={intake}><Icon name="file" />Synthetic intake</button>}
    </nav>
    <footer className="nav-footer">
      <button className="nav-item" type="button" onClick={shortcuts}><Icon name="help" />Keyboard shortcuts</button>
      <button className="nav-item" type="button" disabled={signingOut} onClick={signOut}><Icon name="signout" />Sign out</button>
      <p>{preview ? 'Read-only preview' : 'Local workspace'}</p>
    </footer>
  </>
}

function RunList({ runs, selectRun }: { runs: Snapshot[]; selectRun: (id: string) => void }) {
  const [filter, setFilter] = useState('all')
  const rows = filter === 'all' ? runs : runs.filter(run => run.status === filter)
  return <>
    <div className="list-toolbar">
      <h2>Recent runs <span>{rows.length}</span></h2>
      <label className="filter-label">Status
        <select value={filter} onChange={event => setFilter(event.target.value)}>
          <option value="all">All statuses</option>
          {Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
    </div>
    {rows.length ? <ul className="records">
      {rows.map(run => <li key={run.id}>
        <a data-run-link href={'#run=' + run.id} onClick={event => onRunClick(event, run.id, selectRun)}>
          <span className="record-icon"><Icon name="branch" /></span>
          <span className="record-name"><strong>{titleFor(run)}</strong>
            <span>{ruleLabels[run.rule ?? 'none']} · <code>Run {run.id.slice(0, 8)}</code></span>
          </span>
          <span className="record-state">{run.stale && <span className="historical">Historical</span>}<Badge run={run} /></span>
          <Icon name="chevron" />
        </a>
      </li>)}
    </ul> : <p className="no-results">No investigations match this status.</p>}
  </>
}

function onRunClick(event: MouseEvent<HTMLAnchorElement>, id: string, selectRun: (id: string) => void) {
  if (!event.altKey && !event.metaKey && !event.ctrlKey && !event.shiftKey && event.button === 0) {
    event.preventDefault()
    selectRun(id)
  }
}

function Search({ runs, openRun }: { runs: Snapshot[]; openRun: (id: string) => void }) {
  const [query, setQuery] = useState('')
  const needle = query.trim().toLowerCase()
  const rows = runs.filter(run => [titleFor(run), run.id, run.rule ?? '', verdictFor(run), ruleLabels[run.rule ?? 'none']]
    .some(text => text.toLowerCase().includes(needle)))
  return <>
    <form className="search-form" onSubmit={event => {
      event.preventDefault()
      if (rows[0]) openRun(rows[0].id)
    }}>
      <label htmlFor="run-search">Search investigations</label>
      <input id="run-search" data-initial-focus type="search" value={query} onChange={event => setQuery(event.target.value)} />
    </form>
    {rows.length ? <ul className="search-results">
      {rows.map(run => <li key={run.id}><a href={'#run=' + run.id} onClick={event => onRunClick(event, run.id, openRun)}>
        <span><strong>{titleFor(run)}</strong><code>{ruleLabels[run.rule ?? 'none']} · Run {run.id.slice(0, 8)}</code></span>
        <Badge run={run} />
      </a></li>)}
    </ul> : <p className="no-results">No matching investigations.</p>}
  </>
}

function NewInvestigation({ submit, busy, error }: {
  submit: (rule: Rule, key: string) => void; busy: boolean; error: string
}) {
  const [rule, setRule] = useState<Rule>('R7-v1')
  const key = useRef<string | null>(null)
  return <form className="dialog-form" onSubmit={event => {
    event.preventDefault()
    key.current ??= crypto.randomUUID()
    submit(rule, key.current)
  }}>
    <p>Compare free delivery in base.py and head.py at $49.99, $50.00 and $50.01.</p>
    <label htmlFor="investigation-rule">Rule</label>
    <select id="investigation-rule" data-initial-focus disabled={busy} value={rule ?? 'none'} onChange={event => {
      key.current = null
      setRule(event.target.value === 'none' ? null : event.target.value as Rule)
    }}>
      {Object.entries(ruleLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select>
    {error && <p className="negative" role="alert">{error}</p>}
    <div className="dialog-actions"><button className="button primary" disabled={busy}>{busy ? 'Starting…' : 'Start investigation'}</button></div>
  </form>
}

function DecisionForm({ submit, busy, error }: {
  submit: (action: DecisionAction, reason: string) => void; busy: boolean; error: string
}) {
  const [reason, setReason] = useState('')
  const [action, setAction] = useState<DecisionAction>('acknowledge')
  return <form className="dialog-form" onSubmit={event => {
    event.preventDefault()
    if (reason.trim()) submit(action, reason.trim())
  }}>
    <p>The decision is recorded in this investigation’s local activity.</p>
    <label htmlFor="decision-action">Decision</label>
    <select id="decision-action" value={action} onChange={event => setAction(event.target.value as DecisionAction)}>
      <option value="acknowledge">Acknowledge</option>
      <option value="dismiss">Dismiss</option>
    </select>
    <label htmlFor="decision-reason">Reason</label>
    <textarea id="decision-reason" data-initial-focus rows={4} maxLength={500} required
      value={reason} onChange={event => setReason(event.target.value)} />
    {error && <p className="negative" role="alert">{error}</p>}
    <div className="dialog-actions"><button className="button primary"
      disabled={busy || !reason.trim() || error.startsWith('The investigation changed.')}>{busy ? 'Saving…' : 'Save decision'}</button></div>
  </form>
}

function Workspace({ csrf, theme, toggleTheme, expire, signedOut }: {
  csrf: string; theme: Theme; toggleTheme: () => void; expire: () => void; signedOut: () => void
}) {
  const [route, navigate] = useRoute()
  const { runs, loaded, refreshError, detailError, refreshing, selectedRun, refresh } = useWorkspace(route, expire)
  const trace = useTrace(selectedRun?.id, refresh, expire)
  const [modal, setModal] = useState<Modal | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const main = useRef<HTMLElement>(null)
  const actionInFlight = useRef(false)
  const listOpen = !selectedRun && (route === 'investigations' || (route === 'auto' && loaded))

  function openModal(next: Modal) {
    if (actionInFlight.current) return
    setError('')
    setModal(next)
  }

  function closeModal() {
    if (actionInFlight.current) return
    setModal(null)
    setError('')
  }

  function go(target: string) {
    setModal(null)
    setError('')
    navigate(target)
    requestAnimationFrame(() => {
      main.current?.scrollIntoView({ block: 'start' })
      main.current?.focus()
    })
  }

  useEffect(() => {
    function keyboard(event: KeyboardEvent) {
      const target = event.target
      if (modal || event.defaultPrevented || event.altKey || event.repeat || (
        target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))
      )) return
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k' || event.key === '/') {
        event.preventDefault()
        openModal({ type: 'search' })
      } else if (event.key === '?') {
        event.preventDefault()
        openModal({ type: 'shortcuts' })
      } else if (selectedRun && event.key.toLowerCase() === 't' && !event.ctrlKey && !event.metaKey) {
        event.preventDefault()
        openModal({ type: 'trace', run: selectedRun })
      }
    }
    addEventListener('keydown', keyboard)
    return () => removeEventListener('keydown', keyboard)
  }, [modal, selectedRun])

  function listKeyboard(event: ReactKeyboardEvent<HTMLElement>) {
    const delta = ['j', 'ArrowDown'].includes(event.key) ? 1 : ['k', 'ArrowUp'].includes(event.key) ? -1 : 0
    if (!listOpen || !delta || event.altKey || event.ctrlKey || event.metaKey) return
    const links = [...event.currentTarget.querySelectorAll<HTMLAnchorElement>('[data-run-link]')]
    const focused = links.findIndex(link => link === document.activeElement)
    if (!links.length || focused < 0 && document.activeElement !== event.currentTarget) return
    event.preventDefault()
    links[focused < 0 && delta > 0 ? 0 : (focused + delta + links.length) % links.length].focus()
  }

  async function action(operation: () => Promise<void>, refreshOnConflict?: string) {
    if (actionInFlight.current) return
    actionInFlight.current = true
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await operation()
      setModal(null)
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) expire()
      else {
        setError(problem(failure))
        if (failure instanceof ApiError && failure.status === 409 && refreshOnConflict) void refresh(refreshOnConflict)
      }
    } finally {
      actionInFlight.current = false
      setBusy(false)
    }
  }

  const navigation = {
    listOpen,
    openList: () => go('investigations'),
    showSearch: () => openModal({ type: 'search' }),
    newRun: () => openModal({ type: 'new' }),
    shortcuts: () => openModal({ type: 'shortcuts' }),
    intake: () => openModal({ type: 'intake' }),
    signingOut: busy,
    signOut: () => void action(async () => { await endSession(csrf); signedOut() }),
  }

  const run = selectedRun
  const latest = run && runs.find(item => item.rule === run.rule && !item.stale)
  const currentId = run?.id ?? (route === 'investigations' || route === 'auto' ? undefined : route)
  return <div className="shell">
    <a className="skip-link" href="#main-content" onClick={event => {
      event.preventDefault()
      main.current?.focus()
    }}>Skip to main content</a>
    <aside className="sidebar"><Navigation {...navigation} /></aside>
    <section className="workspace" aria-label="Veritas workspace">
      <header className="topbar">
        <button className="icon-button mobile-nav" type="button" aria-label="Open navigation"
          aria-expanded={modal?.type === 'navigation'} onClick={() => openModal({ type: 'navigation' })}><Icon name="menu" /></button>
        <div className="breadcrumbs">
          {preview && revision && <code title={revision}>Preview · {branchLabel} · Commit <span>{revision.slice(0,12)}</span></code>}
          <button type="button" className="trail" onClick={navigation.openList}><Icon name="branch" />Investigations</button>
        </div>
        <div className="top-actions">
          <button className="icon-button" type="button" aria-label="Refresh" title="Refresh" onClick={() => void refresh(currentId)}>
            <Icon name="refresh" />
          </button>
          <button className="icon-button" type="button" aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'} onClick={toggleTheme}><Icon name={theme === 'dark' ? 'sun' : 'moon'} /></button>
        </div>
      </header>

      <main className="main-content" id="main-content" ref={main} tabIndex={-1} onKeyDown={listKeyboard}>
        <div className="workspace-status" role="status">
          {refreshing && <span>Refreshing…</span>}
          {notice && <span>{notice}</span>}
          {run && <span className="sr-only">Investigation {statusLabels[run.status].toLowerCase()}{run.stale ? ', historical' : ''}.</span>}
        </div>
        {refreshError && <Notice title="Refresh unavailable" danger>{refreshError}</Notice>}
        {error && !modal && <Notice title="Request failed" danger>{error}</Notice>}

        {run ? <div className="detail-layout">
          <div className="detail-header">
            {preview && revision && <p className="mobile-build">Preview · {branchLabel} · Commit {revision.slice(0,12)}</p>}
            <div className="detail-meta"><span><Icon name="branch" />Shipping · Sample comparison</span>{run.stale && <span className="historical">Historical</span>}</div>
            <h1>{titleFor(run)}</h1>
          </div>
          <Inspector run={run} review={() => openModal({ type: 'decision', run })}
            cancel={() => openModal({ type: 'cancel', run })} trace={() => openModal({ type: 'trace', run })} />
          <article className="evidence">
            <RunDetail run={run} latest={latest?.id !== run.id ? latest : undefined}
              openCases={entry => openModal({ type: 'attempts', entry })} openRun={go} />
          </article>
        </div> : <section className="investigations">
          <div className="list-heading"><h1>{detailError ? 'Investigation unavailable' : 'Investigations'}</h1>
            {!preview && <button className="button primary" type="button" onClick={navigation.newRun}><Icon name="plus" />New investigation</button>}
          </div>
          {detailError
            ? <Notice title="Unable to open this investigation" danger>{detailError}</Notice>
            : runs.length
              ? <RunList runs={runs} selectRun={go} />
              : loaded
                ? <div className="run-placeholder"><span className="empty-icon"><Icon name="branch" /></span>
                  <h2>No investigations yet</h2><p>Start a replay to compare the base and head shipping thresholds.</p></div>
                : null}
        </section>}
      </main>
    </section>

    {modal?.type === 'new' && <Dialog title="New investigation" close={closeModal}>
      <NewInvestigation busy={busy} error={error} submit={(rule, key) => void action(async () => {
        const { id } = await createRun(csrf, rule, key)
        setNotice('Investigation queued.')
        go(id)
        if (route === id) void refresh(id)
      })} />
    </Dialog>}
    {modal?.type === 'cancel' && <Dialog title="Cancel investigation" close={closeModal}>
      <div className="dialog-form"><p>Stop the local worker for this run and return to the investigation.</p>
        {error && <p className="negative" role="alert">{error}</p>}
        <div className="dialog-actions"><button className="button subtle" type="button" onClick={closeModal} disabled={busy}>Keep running</button>
          <button className="button danger-button" type="button" disabled={busy} onClick={() => void action(async () => {
            await cancelRun(csrf, modal.run.id)
            setNotice('Cancellation requested.')
            await refresh(modal.run.id)
          })}>{busy ? 'Cancelling…' : 'Confirm cancellation'}</button></div>
      </div>
    </Dialog>}
    {modal?.type === 'decision' && <Dialog title="Review finding" close={closeModal}>
      <DecisionForm busy={busy} error={error} submit={(decision, reason) => void action(async () => {
        await writeDecision(csrf, modal.run.id, modal.run.version, decision, reason)
        setNotice('Decision saved. ' + decisionLabels[decision] + '.')
        await refresh(modal.run.id)
      }, modal.run.id)} />
    </Dialog>}
    {modal?.type === 'trace' && <Dialog title="Run trace" close={closeModal}>
      <TraceEvidence events={trace?.id === modal.run.id ? trace.events : []} state={trace?.state} />
    </Dialog>}
    {modal?.type === 'attempts' && <Dialog title={amount.format(modal.entry.cents / 100) + ' order attempts'} close={closeModal} wide>
      <CaseEvidence entry={modal.entry} />
    </Dialog>}
    {modal?.type === 'search' && <Dialog title="Search investigations" close={closeModal} wide>
      <Search runs={runs} openRun={go} />
    </Dialog>}
    {modal?.type === 'shortcuts' && <Dialog title="Keyboard shortcuts" close={closeModal}>
      <dl className="shortcut-list"><div><dt>Search investigations</dt><dd><kbd>Ctrl</kbd> / <kbd>⌘</kbd> <kbd>K</kbd> or <kbd>/</kbd></dd></div>
        <div><dt>Move between run links</dt><dd><kbd>J</kbd> / <kbd>K</kbd> or arrow keys</dd></div>
        <div><dt>Open run trace</dt><dd><kbd>T</kbd></dd></div>
        <div><dt>Close dialog</dt><dd><kbd>Esc</kbd></dd></div></dl>
    </Dialog>}
    {modal?.type === 'intake' && !preview && <Dialog title="Synthetic intake" close={closeModal}>
      <Intake csrf={csrf} expire={expire} />
    </Dialog>}
    {modal?.type === 'navigation' && <Dialog title="Navigation" close={closeModal} className="navigation-dialog">
      <Navigation {...navigation} />
    </Dialog>}
  </div>
}

createRoot(document.getElementById('root')!).render(<App />)
