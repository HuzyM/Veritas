import { statusLabels } from './model'
import type { DecisionAction, Rule, Snapshot, Status } from './model'

const runsPath = '/v1/investigations'

function runPath(id: string) {
  return runsPath + '/' + encodeURIComponent(id)
}

export function reportUrl(id: string) {
  return runPath(id) + '/artifacts/report'
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message)
  }
}

const errorMessages: Record<number, string> = {
  401: 'Sign in to continue.',
  403: 'The local API denied this request.',
  404: 'This investigation or artifact is unavailable.',
  409: 'The investigation changed. Refresh and review the current evidence.',
  410: 'This artifact has expired.',
  413: 'The request is too large.',
  422: 'Check the values you entered and try again.',
  429: 'Too many requests. Wait briefly and try again.',
  503: 'The local store is temporarily unavailable.',
}

async function request(path: string, options: RequestInit = {}) {
  const response = await fetch(path, { ...options, credentials: 'same-origin', cache: 'no-store' })
  if (!response.ok) throw new ApiError(response.status, errorMessages[response.status] ?? 'The request failed.')
  return response
}

function responseJson<T>(response: Response): Promise<T> {
  return response.json() as Promise<T>
}

function write(path: string, method: 'POST' | 'DELETE', csrf?: string, body?: object, key?: string) {
  const headers = new Headers()
  if (body) headers.set('Content-Type', 'application/json')
  if (csrf) headers.set('X-CSRF-Token', csrf)
  if (key) headers.set('Idempotency-Key', key)
  return request(path, { method, headers, body: body ? JSON.stringify(body) : undefined })
}

export async function startSession(password: string) {
  return responseJson<{ csrf: string }>(await write('/v1/session', 'POST', undefined, { password }))
}

export async function endSession(csrf: string) {
  await write('/v1/session', 'DELETE', csrf)
}

export async function createRun(csrf: string, rule: Rule, key: string) {
  return responseJson<{ id: string }>(await write(runsPath, 'POST', csrf, { fixture: 'shipping', rule }, key))
}

export async function getRuns(signal?: AbortSignal) {
  return responseJson<{ runs: Snapshot[] }>(await request(runsPath, { signal }))
}

export async function getRun(id: string, signal?: AbortSignal) {
  return responseJson<Snapshot>(await request(runPath(id), { signal }))
}

export async function cancelRun(csrf: string, id: string) {
  await write(runPath(id) + '/cancel', 'POST', csrf)
}

export async function writeDecision(csrf: string, id: string, version: number, action: DecisionAction, reason: string) {
  await write(runPath(id) + '/decisions', 'POST', csrf, { finding: 'shipping', version, action, reason })
}

export type IntakeOperation = 'manual' | 'reconcile'

export interface IntakeReceipt {
  id: string
  base: string
  head: string
}

export async function submitIntake(csrf: string, operation: IntakeOperation) {
  return responseJson<IntakeReceipt>(await write('/v1/intake/' + operation, 'POST', csrf, { repository: 1, pr: 1 }))
}

export type TraceEvent =
  | { cursor: string; type: 'progress'; status: Status }
  | { cursor: string; type: 'snapshot'; snapshot: Snapshot }

function parseEventBatch(raw: string, id: string): TraceEvent[] {
  const text = raw.replaceAll('\r\n', '\n').replaceAll('\r', '\n')
  const blocks = text.split('\n\n')
  const incomplete = blocks.pop()?.trim()
  if (incomplete) throw new ApiError(0, 'The event batch ended early.')
  return blocks.flatMap<TraceEvent>(block => {
    const fields = block.split('\n')
    const cursor = fields.find(line => line.startsWith('id:'))?.slice(3).trim() ?? ''
    const type = fields.find(line => line.startsWith('event:'))?.slice(6).trim()
    const dataLines = fields.filter(line => line.startsWith('data:'))
    if (dataLines.length === 0) return []
    const data = JSON.parse(dataLines.map(line => line.slice(5).replace(/^ /, '')).join('\n'))
    if (/^\d{1,19}$/.test(cursor) && data && typeof data === 'object') {
      if (type === 'progress' && String(data.seq) === cursor && Object.hasOwn(statusLabels, data.status)) {
        return [{ cursor, type, status: data.status as Status }]
      }
      if (type === 'snapshot' && data.id === id && String(data.version) === cursor && Object.hasOwn(statusLabels, data.status)) {
        return [{ cursor, type, snapshot: data as Snapshot }]
      }
    }
    throw new ApiError(0, 'The event batch could not be read.')
  })
}

export async function getEventBatch(id: string, cursor: string | null, signal: AbortSignal) {
  const headers = new Headers({ Accept: 'text/event-stream' })
  if (cursor !== null) headers.set('Last-Event-ID', cursor)
  const response = await request(runPath(id) + '/events', { headers, signal })
  if (!response.headers.get('Content-Type')?.startsWith('text/event-stream')) {
    throw new ApiError(0, 'The event feed is unavailable.')
  }
  return parseEventBatch(await response.text(), id)
}

export function problem(error: unknown) {
  return error instanceof ApiError ? error.message : 'Could not reach the local Veritas service. Try again.'
}
