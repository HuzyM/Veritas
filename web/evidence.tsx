import { reportUrl } from './api'
import type { TraceEvent } from './api'
import { amount, attemptLabel, caseResults, decisionAvailable, decisionLabels, isActive, ruleLabels, statusLabels } from './model'
import type { Report, Snapshot } from './model'
import { Badge, Icon, Notice } from './ui'

const summaries = {
  'verified defect': 'The base meets the approved inclusive threshold. The head charges delivery on an order of exactly $50 in both repeats.',
  'potential defect': 'Both repeats show a delivery change at $50. No approved requirement was supplied to determine whether it is a regression.',
  refuted: 'Both head repeats match the revised requirement, which limits free delivery to orders over $50.',
  inconclusive: 'The available observations do not support a verdict. Check the missing evidence below.',
}

type Case = ReturnType<typeof caseResults>[number]

function money(cents: number) {
  return amount.format(cents / 100)
}

function delivery(value: boolean | null) {
  return value === null ? 'Unavailable' : value ? 'Free delivery' : 'Delivery charged'
}

function Outcome({ values }: { values: boolean[] }) {
  const label = attemptLabel(values)
  return <span className="outcome" title={label}>{label === 'Free delivery' ? 'Free' : label === 'Delivery charged' ? 'Charged' : label}</span>
}

function Diff() {
  return <section className="evidence-section">
    <h2>Code change</h2>
    <div className="diff">
      <div className="diff-heading"><Icon name="file" /><strong>Shipping fixture</strong><span>Base → Head</span></div>
      <pre aria-label="Pinned shipping fixture change"><code>
        <span className="code-line"><span aria-hidden="true">1</span>def free_delivery(cents: int) -&gt; bool:</span>
        <span className="code-line removed"><span aria-hidden="true">−</span>    return cents <mark>&gt;=</mark> 5000</span>
        <span className="code-line added"><span aria-hidden="true">+</span>    return cents <mark>&gt;</mark> 5000</span>
      </code></pre>
    </div>
  </section>
}

export function ReplayEvidence({ report, openCases }: { report: Report; openCases: (entry: Case) => void }) {
  const rows = caseResults(report)
  return <>
    <Diff />
    <section className="evidence-section">
      <div className="section-heading">
        <h2>Test results</h2>
        <span>{report.base.length} base · {report.head.length} head attempts</span>
      </div>
      <table className="test-results">
        <thead><tr><th scope="col">Order</th><th scope="col">Base</th><th scope="col">Head</th><th scope="col">Result</th></tr></thead>
        <tbody>
          {rows.map(row => <tr key={row.cents} data-violation={row.result === 'Violation' || undefined}>
            <th scope="row"><button type="button" className="test-amount" onClick={() => openCases(row)}>{money(row.cents)}</button></th>
            <td><Outcome values={row.base} /></td>
            <td><Outcome values={row.head} /></td>
            <td><span className={row.result === 'Violation' ? 'negative' : 'muted'}>{row.result}</span></td>
          </tr>)}
        </tbody>
      </table>
    </section>
  </>
}

export function CaseEvidence({ entry }: { entry: Case }) {
  return <>
    <dl className="case-expectation"><dt>Approved expected outcome</dt><dd>{entry.expected === null ? 'No approved rule' : delivery(entry.expected)}</dd></dl>
    <table className="test-results">
      <thead><tr><th scope="col">Revision</th><th scope="col">Attempt 1</th><th scope="col">Attempt 2</th></tr></thead>
      <tbody>
        <tr><th scope="row">Base</th><td>{delivery(entry.base[0] ?? null)}</td><td>{delivery(entry.base[1] ?? null)}</td></tr>
        <tr><th scope="row">Head</th><td>{delivery(entry.head[0] ?? null)}</td><td>{delivery(entry.head[1] ?? null)}</td></tr>
      </tbody>
    </table>
  </>
}

function Provenance({ run }: { run: Snapshot }) {
  const report = run.report
  if (!report) return null
  const digests = [
    ['Report', run.report_sha256], ['Base', report.base_sha256], ['Head', report.head_sha256],
    ['Inputs', report.inputs_sha256], ['Harness', report.harness_sha256],
    ['Interpreter', report.interpreter_sha256], ['Runtime', report.python_runtime_sha256],
    ['Dependencies', report.dependencies_sha256], ['Isolation image', report.image_sha256],
  ]
  return <details className="provenance">
    <summary>Provenance and limitations</summary>
    <div className="provenance-body">
      {report.scope && <p>{report.scope}</p>}
      {report.limitations && <ul>{report.limitations.map(item => <li key={item}>{item}</li>)}</ul>}
      {report.python && <p>{report.python}</p>}
      {(report.coverage || report.pytest_exit_codes) && <table className="test-results provenance-table">
        <thead><tr><th scope="col">Revision</th><th scope="col">Pytest exit codes</th><th scope="col">Executed lines per attempt</th></tr></thead>
        <tbody>{(['base', 'head'] as const).map(revision => <tr key={revision}>
          <th scope="row">{revision === 'base' ? 'Base' : 'Head'}</th>
          <td>{report.pytest_exit_codes?.[revision].join(', ') || 'Unavailable'}</td>
          <td>{report.coverage?.[revision].map(lines => lines.join(', ')).join(' / ') || 'Unavailable'}</td>
        </tr>)}</tbody>
      </table>}
      <dl className="digests">{digests.map(([label, digest]) =>
        <div key={label}><dt>{label}</dt><dd><code>{digest ?? 'Unavailable'}</code></dd></div>)}</dl>
    </div>
  </details>
}

const waiting: Partial<Record<Snapshot['status'], string>> = {
  queued: 'The replay is waiting for the local worker to claim it.',
  acquiring: 'The local worker is running the pinned shipping comparison.',
  cancelled: 'This investigation was cancelled. A replay can be started from Investigations.',
}

export function RunDetail({ run, latest, openCases, openRun }: {
  run: Snapshot; latest?: Snapshot; openCases: (entry: Case) => void; openRun: (id: string) => void
}) {
  return <>
    {run.stale && <Notice title="Historical evidence">
      A newer investigation uses this rule. Local decisions are disabled for this run.
      {latest && <button className="text-action" type="button" onClick={() => openRun(latest.id)}>Open latest run <Icon name="arrow" /></button>}
    </Notice>}
    {run.status === 'partial' && <Notice title="Partial investigation">
      {run.report?.error && <p>{run.report.error}</p>}
      Missing attempts and unverified results remain visible as incomplete.
    </Notice>}
    {run.report ? <>
      <p className="summary">{summaries[run.report.classification]}</p>
      <ReplayEvidence report={run.report} openCases={openCases} />
      <Provenance run={run} />
    </> : <section className="run-placeholder">
      <span className="empty-icon"><Icon name={run.status === 'cancelled' ? 'close' : 'activity'} /></span>
      <h2>{statusLabels[run.status]}</h2>
      <p>{waiting[run.status] ?? 'No evidence report is available for this investigation.'}</p>
    </section>}
    <section className="evidence-section activity">
      <h2>Activity</h2>
      <div className="activity-row">
        <span className="activity-icon"><Icon name="branch" /></span>
        <span>Investigation {statusLabels[run.status].toLowerCase()}</span>
        <span className="muted">v{run.version}</span>
      </div>
      {run.decisions.map(decision => <div className="activity-row" key={decision.version}>
        <span className="activity-icon"><Icon name="check" /></span>
        <div><strong>{decisionLabels[decision.action]}</strong><p>{decision.reason}</p></div>
        <span className="muted">v{decision.version}</span>
      </div>)}
    </section>
  </>
}

const ruleDescriptions = {
  'R7-v1': 'Orders of at least $50 qualify for free delivery.',
  'R7-v2': 'Orders over $50 qualify for free delivery.',
  none: 'No approved requirement was supplied for this run.',
}

export function Inspector({ run, review, cancel, trace }: {
  run: Snapshot; review: () => void; cancel: () => void; trace: () => void
}) {
  const rule = run.rule ?? 'none'
  return <aside className="inspector" aria-label="Investigation properties">
    <h2 className="inspector-title">Properties</h2>
    <dl>
      <div><dt>Finding</dt><dd><Badge run={run} /></dd></div>
      <div><dt>Status</dt><dd>{statusLabels[run.status]}</dd></div>
      <div><dt>Run ID</dt><dd className="run-id"><code>{run.id}</code></dd></div>
    </dl>
    <section className="inspector-section">
      <h2>Requirement</h2>
      <span className="rule-mark"><Icon name="shield" />{ruleLabels[rule]}</span>
      <p>{ruleDescriptions[rule]}</p>
    </section>
    <section className="inspector-section workspace-actions">
      <h2>Actions</h2>
      {!document.querySelector('meta[name=preview]') && decisionAvailable(run) && <button className="button primary" type="button" onClick={review}><Icon name="check" />Review finding</button>}
      {isActive(run.status) && <button className="button danger-button" type="button" onClick={cancel}>Cancel investigation</button>}
      <button className="button subtle" type="button" onClick={trace}><Icon name="activity" />View trace</button>
      {run.report && <a className="button subtle" href={reportUrl(run.id)} target="_blank" rel="noopener noreferrer"><Icon name="file" />Report JSON<Icon name="arrow" /></a>}
    </section>
  </aside>
}

export function TraceEvidence({ events, state }: { events: TraceEvent[]; state?: string }) {
  const labels: Record<string, string> = {
    connecting: 'Connecting', live: 'Live', reconnecting: 'Reconnecting',
    finished: 'Run finished', unavailable: 'Trace unavailable',
  }
  return <>
    <p role="status" className="trace-state">{labels[state ?? 'connecting']}</p>
    {events.length ? <ol className="trace">
      {events.map(event => <li key={event.cursor}>
        <span className="activity-icon"><Icon name={event.type === 'snapshot' ? 'refresh' : 'activity'} /></span>
        <span>{event.type === 'snapshot' ? 'Snapshot · ' + statusLabels[event.snapshot.status] : statusLabels[event.status]}</span>
        <code>#{event.cursor}</code>
      </li>)}
    </ol> : <p className="muted">Run events appear here when the local API returns them.</p>}
  </>
}
