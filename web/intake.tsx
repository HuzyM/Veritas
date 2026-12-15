import { useRef, useState } from 'react'
import { ApiError, problem, submitIntake } from './api'
import type { IntakeOperation, IntakeReceipt } from './api'
import { Icon } from './ui'

export function Intake({ csrf, expire }: { csrf: string; expire: () => void }) {
  const [pending, setPending] = useState<IntakeOperation | null>(null)
  const [receipt, setReceipt] = useState<IntakeReceipt | null>(null)
  const [error, setError] = useState('')
  const inFlight = useRef(false)

  async function submit(operation: IntakeOperation) {
    if (inFlight.current) return
    inFlight.current = true
    setPending(operation)
    setReceipt(null)
    setError('')
    try {
      setReceipt(await submitIntake(csrf, operation))
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 401) expire()
      else setError(failure instanceof ApiError && failure.status === 404 ? 'Synthetic intake is unavailable in this workspace.' : problem(failure))
    } finally {
      inFlight.current = false
      setPending(null)
    }
  }

  return <div className="dialog-form">
    <p>Use the offline fixture for repository 1, PR #1. These actions record an intake receipt without executing code.</p>
    {error && <p className="negative" role="alert">{error}</p>}
    {receipt && <section className="intake-receipt" aria-label="Intake receipt">
      <h3 role="status">Intake receipt recorded</h3>
      <p>Sample PR #1 has two commit IDs. This receipt contains no branch names or file changes.</p>
      <details><summary>Receipt and commit IDs</summary>
      <dl className="digests">
        <div><dt>Receipt ID</dt><dd><code>{receipt.id}</code></dd></div>
        <div><dt>Original commit</dt><dd><code>{receipt.base}</code></dd></div>
        <div><dt>Proposed commit</dt><dd><code>{receipt.head}</code></dd></div>
      </dl></details>
    </section>}
    <div className="dialog-actions">
      <button type="button" className="button subtle" disabled={pending !== null} onClick={() => void submit('reconcile')}>
        <Icon name="refresh" />{pending === 'reconcile' ? 'Reconciling…' : 'Reconcile fixture PR'}
      </button>
      <button type="button" className="button primary" disabled={pending !== null} onClick={() => void submit('manual')}>
        {pending === 'manual' ? 'Fetching…' : 'Fetch fixture PR'}
      </button>
    </div>
  </div>
}
