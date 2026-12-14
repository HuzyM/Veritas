# Proposed system and data design
One deployable Python package with separate API and worker processes. React/TypeScript static client served same-origin, FastAPI endpoints, SQLAlchemy transactions, Alembic migrations and one PostgreSQL instance. The runner is a separate trust boundary. Development agents have no runtime role. See [decisions](docs/adr/0001-foundation.md).

## One investigation
1. CLI fixture replay or authenticated GitHub intake resolves an authorized installation, repository, PR, base/head SHA and policy. Verify delivery before parsing. Persist receipt, run, enqueue and initial event atomically. Acknowledge only after commit within GitHub's ten-second window [10], target p95 under two seconds locally. On outage fail promptly, reconcile missing deliveries with a permitted manual resync.
2. Worker claims one ready row in a short transaction using FOR UPDATE SKIP LOCKED [11], increments epoch and sets a 60-second lease. Renew every 15 seconds. Never hold a lock through network or model work. Load immutable blobs by exact SHA, check limits and permission again. New head supersedes prior run. Deny access on revocation.
3. Record changed lines, bounded static diagnostics and fixture baseline. Index symbols, select context and run the chosen investigation mode. Keep partial results on failure. No empty success if analysis was skipped.
4. Policy checks each tool request. Execute only manifest-bound cases. Compare paired runs, apply evidence rules, persist report and append events in one transition. Human triage records a separate decision. Reconnect by sequence or fetch complete snapshot.
5. On crash reclaim expired leases. Each checkpoint compare-and-swaps run version, active epoch, status and lease validity. Reject stale workers and duplicate operation results. Keep external calls outside the transaction. Reconcile uncertain provider charges before retry. At-least-once work does not guarantee exactly-once calls.

## Relational model
UUID primary keys unless composite below. Scope every resource by workspace and enforce composite foreign keys across ownership boundaries. UTC timestamps, integer token counts and integer USD micro-units. Restrict service roles, never authorize by UUID alone.

| Relation | Keys, payload and indexes |
|---|---|
| workspace, member, session | Unique membership per principal, hashed revocable session with expiry, one local owner initially |
| repository, pull_request | Installation and immutable provider repo ID unique per workspace, active flag, PR number unique within repo, current base/head |
| delivery | Unique provider delivery ID, payload digest, received time, linked run. Conflicting digest rejected |
| investigation | Unique repo, PR, base, head, policy and run variant. Objective, status, version, duration, cancellation, limits and usage. Explicit rerun uses new authorized variant. Index repo and created time |
| job, checkpoint | Ready time, epoch, lease, attempts, error. Partial indexes on pending availability and running expiry. Unique run and step checkpoint with schema version and typed JSON state |
| symbol, context_ref | Repo, SHA, path, lines, qualified name, text digest. B-tree scope and name, add search index after measurement. Run links ranked chunks |
| assignment, hypothesis, invocation | Parent task, objective, role, hypothesis revision, typed input digest, attempts, status, duration and metering. Unique run and operation key |
| artifact, execution, evidence | Scoped content hash, bounded bytes initially in database, environment and harness digests, attempts, outcomes, provenance, expected result source. Append only for normal roles |
| finding, decision, event | Classification and limitations, evidence join, actor and decision reason, append-only event sequence unique per run. Index run and classification |

Keep structured state and evidence references, never model conversation as authoritative state. Store new report versions instead of overwriting prior evidence. Source snippets and artifacts expire after seven days by proposed default. Mark expired references visibly. Minimized audit metadata expires after 30 days. Revoke reads immediately on removal, purge scoped content via privileged retention job. Audit retention and backup deletion before hosting.

## Observability and scaling
Correlate request, run, step and attempt IDs. Measure queue age, lease loss, duplicate suppression, rejection reasons, partial coverage, p95 latency, token totals and estimated cost. Structured logs first, export OpenTelemetry only to an approved destination. Bound queue depth and per-repo concurrency. Scale workers after profiling. Revisit queue when contention hurts intake, object storage when artifacts dominate backup time.

## Implemented local slice, 14 December 2026
For the public shipping fixture, backend/api.py and backend/worker.py use backend/store.py. A single investigation row combines receipt, job, lease and terminal JSON report. Every mutation producing a visible version appends the matching run_event in the same transaction. Heartbeats extend the lease without creating events. A job restarts from the fixture boundary after lease loss. This fixed task has no external effects or paid operations. A fresh workspace limits each demo. Sessions are in memory and require login after API restart. Evidence survives restart.

The full relational model above, intermediate reasoning stages, persistent membership, retention, telemetry and multi-repository processing remain planned. See ADR 0006 for this implementation boundary.
