export type Rule = 'R7-v1' | 'R7-v2' | null
export type Status = 'queued' | 'acquiring' | 'completed' | 'partial' | 'cancelled'
export type DecisionAction = 'acknowledge' | 'dismiss'

export interface Decision {
  action: DecisionAction
  reason: string
  version: number
}

export interface Report {
  scope?: string
  classification: 'verified defect' | 'potential defect' | 'inconclusive' | 'refuted'
  inputs: number[]
  expected: boolean[] | null
  base: boolean[][]
  head: boolean[][]
  violations_cents?: number[] | null
  limitations?: string[]
  error?: string
  coverage?: { base: number[][]; head: number[][] }
  pytest_exit_codes?: { base: number[]; head: number[] }
  python?: string
  base_sha256?: string
  head_sha256?: string
  harness_sha256?: string
  inputs_sha256?: string
  interpreter_sha256?: string
  dependencies_sha256?: string
  python_runtime_sha256?: string
  image_sha256?: string | null
}

export interface Snapshot {
  id: string
  status: Status
  rule: Rule
  version: number
  stale: boolean
  report: Report | null
  report_sha256: string | null
  decisions: Decision[]
}

const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/

export function parseRunHash(hash: string): string | null {
  const id = hash.startsWith('#run=') ? hash.slice(5) : ''
  return uuid.test(id) ? id : null
}

// Only these two LF-normalized files have a source view in this workspace.
export function shippingFiles(report: Report | null) {
  return report?.base_sha256 === 'f6599f2cc77c7def2601e40637a2098ffca188b9cb9bacbce97de0f2c88961d5'
    && report.head_sha256 === '13ed102e2c427009aca1c01d77cbbdbf8cd9c4a154dfb22cb26f45aabe6224a4'
}

const replayErrors = new Map([
  ['fixture timeout', 'The shipping tests reached their time limit before finishing.'],
  ['fixture cancelled', 'The shipping tests were cancelled.'],
  ['fixture trust check failed', 'Veritas could not verify the sample files, test script or Python installation.'],
  ['fixture environment unavailable', 'Veritas could not prepare the local test environment.'],
  ['fixture execution failed', 'The shipping test process failed to complete.'],
  ['invalid fixture output', 'The test script returned unreadable results.'],
  ['fixture observations inconclusive', 'The recorded attempts do not establish a consistent outcome.'],
])

export function replayError(error: string) {
  return replayErrors.get(error) ?? error
}

export const ruleLabels = {
  'R7-v1': 'Free delivery at $50 or more',
  'R7-v2': 'Free delivery over $50',
  none: 'No approved rule',
}

export const statusLabels: Record<Status, string> = {
  queued: 'Queued', acquiring: 'Running', completed: 'Completed',
  partial: 'Partial', cancelled: 'Cancelled',
}

export function isActive(status: Status) {
  return status === 'queued' || status === 'acquiring'
}

const findingLabels = {
  'verified defect': 'Verified defect',
  'potential defect': 'Potential defect',
  inconclusive: 'Inconclusive',
  refuted: 'Refuted',
}

export function verdictFor(run: Snapshot) {
  return run.report ? findingLabels[run.report.classification] : statusLabels[run.status]
}

export function titleFor(run: Snapshot) {
  switch (run.report?.classification) {
    case 'verified defect': return '$50 orders lost free delivery'
    case 'potential defect': return 'Delivery changed at the $50 boundary'
    case 'refuted': return 'Only orders over $50 qualify for free delivery'
    case 'inconclusive': return 'Delivery comparison is inconclusive'
    default: return 'Shipping threshold replay'
  }
}

export function decisionAvailable(run: Snapshot) {
  return run.status === 'completed' && !run.stale && run.report !== null
}

export const decisionLabels: Record<DecisionAction, string> = {
  acknowledge: 'Acknowledged', dismiss: 'Dismissed',
}

export const amount = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

export function caseResults(report: Report | null) {
  return (report?.inputs ?? []).map((cents, index) => {
    const expected = report?.expected?.[index] ?? null
    const base = (report?.base ?? []).flatMap(row => typeof row[index] === 'boolean' ? [row[index]] : [])
    const head = (report?.head ?? []).flatMap(row => typeof row[index] === 'boolean' ? [row[index]] : [])
    const result = base.length < 2 || head.length < 2
      ? 'Incomplete'
      : report?.violations_cents?.includes(cents)
        ? 'Violation'
        : [...base, ...head].every(value => value === base[0]) ? 'Unchanged' : 'Changed'
    return { cents, expected, base, head, result }
  })
}

export function attemptLabel(values: boolean[]) {
  if (values.length === 0) return 'Unavailable'
  if (values.every(value => value === values[0])) return values[0] ? 'Free delivery' : 'Delivery charged'
  return 'Mixed outcomes'
}
