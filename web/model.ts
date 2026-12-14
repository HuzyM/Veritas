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

export const ruleLabels = {
  'R7-v1': 'R7-v1 · At least $50',
  'R7-v2': 'R7-v2 · More than $50',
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
    case 'refuted': return 'Delivery follows the revised threshold'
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
