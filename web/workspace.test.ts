import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, createRun, getEventBatch, submitIntake, startSession, writeDecision } from './api'
import base from '../fixtures/demo/base.py?raw'
import head from '../fixtures/demo/head.py?raw'
import { replayError, shippingFiles, ruleLabels, caseResults, decisionAvailable, parseRunHash, titleFor } from './model'
import type { Snapshot } from './model'

const id = 'a17f7822-9d3c-4e78-bf30-d991999f0b64'
const run: Snapshot = {
  id, status: 'completed', stale: false, rule: 'R7-v1', version: 3,
  report_sha256: 'a'.repeat(64), decisions: [],
  report: {
    classification: 'verified defect',
    inputs: [4999, 5000, 5001],
    expected: [false, true, true],
    base: [[false, true, true], [false, true, true]],
    head: [[false, false, true], [false, false, true]],
    violations_cents: [5000],
  },
}

afterEach(() => vi.unstubAllGlobals())

describe('review evidence', () => {
  it('explains interrupted tests and preserves unfamiliar errors', () => {
    expect(replayError('fixture timeout')).toContain('time limit')
    expect(replayError('fixture trust check failed')).toContain('verify')
    expect(replayError('other failure')).toBe('other failure')
  })

  it('only names known sources and distinguishes the two free delivery rules', async () => {
    async function digest(source: string) {
      const bytes = new TextEncoder().encode(source.replaceAll('\r\n', '\n'))
      const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
      return Array.from(hash, n => n.toString(16).padStart(2, '0')).join('')
    }
    const report = { ...run.report!, base_sha256: await digest(base), head_sha256: await digest(head) }
    expect(shippingFiles(report)).toBe(true)
    expect(shippingFiles({ ...report, head_sha256: report.base_sha256 })).toBe(false)
    expect(shippingFiles(run.report)).toBe(false)
    expect(ruleLabels['R7-v1']).toContain('$50 or more')
    expect(ruleLabels['R7-v2']).toContain('over $50')
  })

  it('shows the server-supplied finding and displays both repeats at the boundary', () => {
    expect(titleFor(run)).toBe('$50 orders lost free delivery')
    expect(caseResults(run.report)[1]).toEqual({
      cents: 5000, expected: true, base: [true, true], head: [false, false], result: 'Violation',
    })
  })

  it('preserves absent requirements and missing attempts in partial evidence', () => {
    expect(caseResults({
      inputs: [5000], expected: null, base: [[true]], head: [],
      classification: 'inconclusive', error: '<failure>',
    })[0]).toEqual({
      cents: 5000, expected: null, base: [true], head: [], result: 'Incomplete',
    })
  })

  it('offers decisions on eligible runs and disables them for stale or partial runs', () => {
    expect(decisionAvailable(run)).toBe(true)
    expect(decisionAvailable({ ...run, stale: true })).toBe(false)
    expect(decisionAvailable({ ...run, status: 'partial' })).toBe(false)
    expect(decisionAvailable({ ...run, report: null })).toBe(false)
  })

  it('accepts opaque identifier fragments and rejects fragments containing paths', () => {
    expect(parseRunHash('#run=' + id)).toBe(id)
    expect(parseRunHash('#run=../../session')).toBeNull()
    expect(parseRunHash('#main-content')).toBeNull()
  })
})

describe('same-origin API', () => {
  it('sends a bounded fixture request with CSRF and a caller-supplied idempotency key', async () => {
    const fetcher = vi.fn().mockResolvedValue(Response.json({ id }, { status: 202 }))
    vi.stubGlobal('fetch', fetcher)
    await expect(createRun('csrf', null, 'retry-key')).resolves.toEqual({ id })
    const [url, request] = fetcher.mock.calls[0]
    expect(url).toBe('/v1/investigations')
    expect(request.credentials).toBe('same-origin')
    const headers = new Headers(request.headers)
    expect(headers.get('x-csrf-token')).toBe('csrf')
    expect(headers.get('idempotency-key')).toBe('retry-key')
    expect(JSON.parse(request.body)).toEqual({ fixture: 'shipping', rule: null })
  })

  it('sends the exact displayed version for a local decision and reports a conflict', async () => {
    const fetcher = vi.fn().mockResolvedValue(Response.json({}, { status: 409 }))
    vi.stubGlobal('fetch', fetcher)
    await expect(writeDecision('csrf', id, 3, 'dismiss', 'Reviewed boundary'))
      .rejects.toMatchObject({ status: 409 })
    expect(fetcher.mock.calls[0][0]).toBe('/v1/investigations/' + id + '/decisions')
    expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual({
      finding: 'shipping', version: 3, action: 'dismiss', reason: 'Reviewed boundary',
    })
  })

  it('reports expired sessions without exposing the server response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ message: '<script>' }, { status: 401 })))
    await expect(startSession('fixture password')).rejects.toBeInstanceOf(ApiError)
    await expect(startSession('fixture password')).rejects.toMatchObject({ message: 'Sign in to continue.' })
  })
})

describe('offline synthetic intake', () => {
  it.each(['manual', 'reconcile'] as const)('calls the %s route with fixed fixture identifiers', async operation => {
    const receipt = { id, base: 'a'.repeat(40), head: 'b'.repeat(40) }
    const fetcher = vi.fn().mockResolvedValue(Response.json(receipt, { status: 202 }))
    vi.stubGlobal('fetch', fetcher)
    await expect(submitIntake('csrf', operation)).resolves.toEqual(receipt)
    const [url, request] = fetcher.mock.calls[0]
    expect(url).toBe('/v1/intake/' + operation)
    expect(request.credentials).toBe('same-origin')
    expect(new Headers(request.headers).get('x-csrf-token')).toBe('csrf')
    expect(JSON.parse(request.body)).toEqual({ repository: 1, pr: 1 })
  })
})

describe('bounded live trace batches', () => {
  it('resumes using the last cursor and reads progress in order', async () => {
    const sse = ': keepalive\r\n\r\nid: 2\r\nevent: progress\r\ndata: {"seq":2,"status":"acquiring"}\r\n\r\n'
      + 'id: 3\r\nevent: progress\r\ndata: {"seq":3,"status":"completed"}\r\n\r\n'
    const fetcher = vi.fn().mockResolvedValue(new Response(sse, { headers: { 'Content-Type': 'text/event-stream' } }))
    vi.stubGlobal('fetch', fetcher)
    const signal = new AbortController().signal
    await expect(getEventBatch(id, '1', signal)).resolves.toEqual([
      { cursor: '2', type: 'progress', status: 'acquiring' },
      { cursor: '3', type: 'progress', status: 'completed' },
    ])
    expect(new Headers(fetcher.mock.calls[0][1].headers).get('last-event-id')).toBe('1')
    expect(fetcher.mock.calls[0][1].signal).toBe(signal)
  })

  it('replaces a future cursor with a snapshot and rejects incomplete batches', async () => {
    const headers = { 'Content-Type': 'text/event-stream' }
    const fetcher = vi.fn()
      .mockResolvedValueOnce(new Response('id: 3\nevent: snapshot\ndata: ' + JSON.stringify(run) + '\n\n', { headers }))
      .mockResolvedValueOnce(new Response('id: 4\nevent: progress\ndata: {"seq":4,"status":"acquiring"}', { headers }))
    vi.stubGlobal('fetch', fetcher)
    const signal = new AbortController().signal
    await expect(getEventBatch(id, '99', signal)).resolves.toEqual([
      { cursor: '3', type: 'snapshot', snapshot: run },
    ])
    await expect(getEventBatch(id, '3', signal)).rejects.toBeInstanceOf(ApiError)
  })
})
