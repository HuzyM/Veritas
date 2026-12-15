import original from '../fixtures/demo/base.py?raw'
import proposed from '../fixtures/demo/head.py?raw'
import { reportUrl } from './api'
import type { TraceEvent } from './api'
import { amount, attemptLabel, caseResults, decisionAvailable, decisionLabels, isActive, replayError, ruleLabels, shippingFiles, statusLabels } from './model'
import type { Report, Snapshot } from './model'
import { Badge, Icon, Notice } from './ui'

const summaries = {
  'verified defect': 'Expected free delivery at $50.00. The proposed code charged for delivery in both tests. Orders at $49.99 and $50.01 were unaffected.',
  'potential defect': 'Both repeats show a delivery change at $50. No approved requirement was supplied to determine whether it is a regression.',
  refuted: 'Both tests correctly excluded $50.00 and included $50.01 under the revised rule.',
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

function Diff({ report }: { report: Report }) {
  if (!shippingFiles(report)) return <Notice title="Code comparison unavailable">
    The report lacks matching file fingerprints for this sample.
  </Notice>
  const [signature, before] = original.split(/\r?\n/)
  const after = proposed.split(/\r?\n/)[1]
  return <section className="evidence-section">
    <div className="section-heading"><h2>Code change</h2><span>Line numbers · original / proposed</span></div>
    <div className="diff">
      <div className="diff-heading"><Icon name="file" /><strong>Original</strong> fixtures/demo/base.py</div>
      <div className="diff-heading"><Icon name="file" /><strong>Proposed</strong> fixtures/demo/head.py</div>
      <pre aria-label="Original and proposed line numbers for free_delivery">
        <span className="code-line"><span>1</span><span>1</span><span> </span><code>{signature}</code></span>
        <span className="code-line removed"><span>2</span><span> </span><span>−</span><code>{before}</code></span>
        <span className="code-line added"><span> </span><span>2</span><span>+</span><code>{after}</code></span>
      </pre>
    </div>
    <p className="diff-note">Line 2 of <code>free_delivery</code> changed from “at least” (≥) to “more than” (&gt;). 5,000 cents is $50.</p>
  </section>
}

export function ReplayEvidence({ report, openCases }: { report: Report; openCases: (entry: Case) => void }) {
  const rows = caseResults(report)
  return <>
    <Diff report={report} />
    <section className="evidence-section">
      <div className="section-heading">
        <h2>Test results</h2>
        <span>Attempts · {report.base.length} original · {report.head.length} proposed</span>
      </div>
      <table className="test-results">
        <thead><tr><th scope="col">Order</th><th scope="col">Original</th><th scope="col">Proposed</th><th scope="col">Result</th></tr></thead>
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
      <thead><tr><th scope="col">Version</th><th scope="col">Attempt 1</th><th scope="col">Attempt 2</th></tr></thead>
      <tbody>
        <tr><th scope="row">Original</th><td>{delivery(entry.base[0] ?? null)}</td><td>{delivery(entry.base[1] ?? null)}</td></tr>
        <tr><th scope="row">Proposed</th><td>{delivery(entry.head[0] ?? null)}</td><td>{delivery(entry.head[1] ?? null)}</td></tr>
      </tbody>
    </table>
  </>
}

function attempt(report: Report, key: 'base' | 'head', index: number) {
  const exit = report.pytest_exit_codes?.[key][index]
  const lines = report.coverage?.[key][index]
  const result = exit === 0 ? 'Passed' : exit === 1 ? 'Failed' : exit === undefined ? 'No result' : 'Test error'
  return result + (lines?.length ? ' · lines ' + lines.join(', ') : ' · coverage unavailable')
}

function Provenance({ run }: { run: Snapshot }) {
  const report = run.report
  if (!report) return null
  const files = shippingFiles(report)
  const harness = report.harness_sha256 === '4168ccd1dfe7246c5d2bb504f808b997ee931c093fe36aeee9bc7d3ba03099a7'
  const digests = [
    ['Report', run.report_sha256], ['Original file', report.base_sha256], ['Proposed file', report.head_sha256],
    ['Order amounts', report.inputs_sha256], ['Test script', report.harness_sha256],
    ['Python executable', report.interpreter_sha256], ['Python runtime', report.python_runtime_sha256],
    ['Dependencies', report.dependencies_sha256], ['Isolation image', report.image_sha256],
  ]
  return <details className="provenance">
    <summary>How this was tested</summary>
    <div className="provenance-body">
      {harness && <p><code>fixtures/demo/pytest_harness.py</code> checks each order{report.expected ? ' against the approved rule' : ' without an approved rule'}.</p>}
      {(report.coverage || report.pytest_exit_codes) && <table className="test-results">
        <thead><tr><th scope="col">Version</th><th scope="col">Attempt 1</th><th scope="col">Attempt 2</th></tr></thead>
        <tbody>{(['base', 'head'] as const).map(key => <tr key={key}>
          <th scope="row">{files ? key + '.py' : key === 'base' ? 'Original' : 'Proposed'}</th>
          <td>{attempt(report, key, 0)}</td><td>{attempt(report, key, 1)}</td>
        </tr>)}</tbody>
      </table>}
      <p className="diff-note">This sample compares two local files. No Git branches were compared.</p>
      {report.limitations && <ul>{report.limitations.map(item => <li key={item}>{item}</li>)}</ul>}
      <details>
        <summary>Run ID, environment and SHA-256 fingerprints</summary>
        <p>Use these fingerprints to check whether two reports used identical files or settings.</p>
        <dl className="digests">
          <div><dt>Run ID</dt><dd><code>{run.id}</code></dd></div>
          <div><dt>Rule ID</dt><dd>{run.rule ?? 'No approved rule'}</dd></div>
          <div><dt>Scope</dt><dd>{report.scope ?? 'Unavailable'}</dd></div>
          <div><dt>Python build</dt><dd>{report.python ?? 'Unavailable'}</dd></div>
          {digests.map(([label, digest]) =>
            <div key={label}><dt>{label}</dt><dd><code>{digest ?? 'Unavailable'}</code></dd></div>)}
        </dl>
      </details>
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
      {run.report?.error && <p>{replayError(run.report.error)}</p>}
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
        <span className="muted">Run version {run.version}</span>
      </div>
      {run.decisions.map(decision => <div className="activity-row" key={decision.version}>
        <span className="activity-icon"><Icon name="check" /></span>
        <div><strong>{decisionLabels[decision.action]}</strong><p>{decision.reason}</p></div>
        <span className="muted">Run version {decision.version}</span>
      </div>)}
    </section>
  </>
}

const ruleDescriptions = {
  'R7-v1': 'Shipping requirement 7 · version 1. Exactly $50 qualifies.',
  'R7-v2': 'Shipping requirement 7 · version 2. Exactly $50 does not qualify.',
  none: 'A change in behavior alone cannot establish a defect.',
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
      {shippingFiles(run.report) && <div><dt>Change</dt><dd><code>head.py</code> · line 2</dd></div>}
    </dl>
    <section className="inspector-section">
      <h2>Free delivery policy</h2>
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
        <code>Event {event.cursor}</code>
      </li>)}
    </ol> : <p className="muted">Run events appear here when the local API returns them.</p>}
  </>
}
