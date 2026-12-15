# Runtime contracts | proposed v1
## State and routing
queued → acquiring → baseline → investigating → verifying → reporting → completed or partial. Failed and cancelled are terminal. Superseded runs become historical and cannot approve current work. A delayed retry stores resume stage and next eligible time. A budget stop yields partial with a reason. Never infer a clean bill of health from incomplete coverage.

A deterministic controller owns scheduling, ACLs, reservations, retries, evaluation and reporting. One investigator can request more context, formulate a hypothesis, propose a bounded case, inspect an observed result, refine or stop. Example: a boundary edit leads to a lookup of its caller, then a threshold case. A conflicting rule triggers clarification in the report instead of more guesses. In delegated mode the investigator can hand a specific hypothesis to a test specialist. Pass minimal context and remaining allowance. Run at most two independent branches with separate assignments and atomic shared reservations. Join by hypothesis ID and evidence digest. Conflicts remain visible. No recursive delegation.

## Typed messages
All requests use strict versioned schemas, reject extra fields, resolve opaque references under server scope and validate sizes. Derive workspace, actor and permissions from authenticated state. UUID identifiers, SHA-256 artifact digests, immutable Git object IDs and UTC timestamps.

| Record | Mandatory fields and constraints |
|---|---|
| RunState | run, repository, PR, base/head, objective, stage, version, epoch, assignments, context IDs, hypotheses, invocation IDs, artifacts, results, evidence, findings, retries, errors, decision status, usage, elapsed time and checkpoint sequence |
| AgentAction | assignment, hypothesis, one tagged choice of search(query), read(symbol_id), propose_case(function_id, bounded_inputs), delegate(hypothesis_id), inspect(result_id), finish(summary, refs). No arbitrary paths, SQL or commands |
| ToolResult | operation, status, typed reference IDs, bounded observation, error code, retryability, duration and digest. Only trusted adapters create execution evidence |
| ModelAdapter | request with prompt version, model revision, scoped context, response schema, deadline and token cap. Return validated action, usage, provider request ID and finish status. Keep deterministic substitutes separate |
| Evidence | source, rule ID and revision, applicable SHA pair, input, harness and image digests, per-attempt observations, artifact links, limitations |
| Finding | claim, location, severity, class, support and contradiction IDs, coverage limits and proposed next check. Only policy assigns class |

## Evidence rules
Verified defect requires an independently approved applicable oracle and repeatable violation. For a regression require matching environment and case, two fresh passing base and two failing head results for the asserted behavior, valid harness and no unresolved conflicts. Existing base failures do not establish a new regression. Potential defect means a specific plausible issue lacks decisive evidence. Recommendation means an improvement with no asserted breach. Inconclusive means missing or contradictory evidence prevents judgment. Suppress refuted hypotheses with an audit reason. Never promote by voting, model confidence, coverage or generated test failure alone.

## Retrieval and limits
Filter by principal, repo and pinned revision before ranking. Chunk by AST symbol with path, signature, lines, parent and digest. Split oversized symbols by statement boundaries. Seed changed symbols, callers, tests and named rules. Rank exact identifier then lexical overlap and proximity with stable path tie-breaks. Deduplicate and pack up to 6,000 context tokens per call within total cap. Evaluate recall@5 before considering scoped embeddings and reciprocal-rank fusion. No global cross-repo cache.

Initial caps per run: 50 changed files, 256 KiB/file, 2 MiB total, 8 tool actions, 4 model calls, 20k total input tokens, 3k output, 120 seconds, 15 seconds per fixture attempt, 64 KiB output per attempt and two no-progress steps. Default paid cap zero. Stop at first limit. Reserve estimated worst-case cost before calls, settle actual usage with price revision and refuse unknown pricing. One schema repair, up to two transient retries with jitter and Retry-After within all caps. Invalid tests are rejected, missing dependencies never installed dynamically, missing context yields partial and contradictory runs inconclusive. Cancel before each tool and before persistence, terminate children and discard late responses. On provider outage preserve deterministic results.

## HTTP surface
Same-origin authenticated JSON under /v1 except the signature-authenticated hook. Validate membership on every request including streams and artifacts. Errors return code, safe message, request ID and retryable flag. 401 unauthenticated, 404 inaccessible resource, 409 stale or conflicting key, 422 invalid input, 429 throttled, 503 unavailable.

| Method and path | Input → result |
|---|---|
| POST /session, DELETE /session | Local owner credential → rotated cookie or revoke. No default password |
| GET /repositories | Authorized repositories and sync state, cursor paginated |
| POST /hooks/github | Raw signed PR opened, reopened or synchronize → 202 receipt ID, duplicate returns existing receipt, ignored event 204 |
| POST /investigations | Repo ID, PR number or approved fixture ID, mode and Idempotency-Key → 202 run ID. Server resolves SHAs |
| GET /investigations/{id} | State, currentness, coverage, findings and usage |
| GET /investigations/{id}/events | SSE with Last-Event-ID, per-run sequence and snapshot fallback |
| GET /investigations/{id}/artifacts/{key} | Scoped evidence or 410 expired |
| POST /investigations/{id}/cancel | Idempotent cancellation request → 202 or current terminal state |
| POST /investigations/{id}/decisions | Finding, expected version, acknowledge or dismiss, reason → 201 local audit record only |

## Implemented fixture API
Only HTTPS loopback with exact Host, matching Origin on mutations and no cross-origin reads. POST /v1/session with JSON {"password":"<local owner credential>"} returns csrf and a Secure HttpOnly SameSite Strict cookie. Use X-CSRF-Token and the cookie on later writes. A new login or process restart invalidates the previous session. DELETE /v1/session revokes it. The demo generates a temporary credential in memory.

POST /v1/investigations with Idempotency-Key and {"fixture":"shipping","rule":"R7-v1"} returns 202 and id. R7-v2 is intentional change. Null or omitted rule means missing evidence. The same key and rule return the existing ID, a different rule conflicts. GET /v1/investigations/{id} returns id, rule, status, version, report and report_sha256. Events use GET .../events with optional Last-Event-ID and bounded SSE batches of 100. Reconnect after EOF. A cursor gap or future cursor gets a snapshot. GET .../artifacts/report serves the checked report or 404. POST .../cancel fences the worker. Only queued, acquiring, completed, partial and cancelled are used. All other routes above remain proposed.

## Workspace API
GET /v1/investigations returns runs, newest 30 first. Snapshots include stale and decisions, oldest to newest within the latest 30 decisions. POST /v1/investigations/{id}/decisions accepts JSON with finding "shipping", integer version from the snapshot, action "acknowledge" or "dismiss" and a trimmed reason of 1–500 characters. Requires the same session, Origin and CSRF protections as cancellation. Returns 201 with the next version, 404 for missing scope and 409 for stale, unfinished or changed evidence. Each accepted decision advances the event sequence. A completed status can repeat without another replay. Evidence and classification stay unchanged.

## Simulated intake
Only the connected workspace enables this adapter. POST /v1/intake/manual and POST /v1/intake/reconcile require the owner session, matching Origin, CSRF and exactly {"repository":1,"pr":1}. Both return 202 with the stored receipt and immutable base and head. The fixed local adapter supplies the revision. No request chooses an origin or executable.

POST /v1/hooks/github accepts the simulation envelope in tests/test_intake.py. Require one X-GitHub-Delivery UUID, X-GitHub-Event and X-Hub-Signature-256 header. The signature covers the exact body up to 16 KiB. A missing Origin is permitted only on this signed route. A foreign Origin is rejected. Opened, reopened or synchronize pull requests yield 202. Ignored signed events yield 204. Invalid signatures yield 403, conflicting delivery bytes or revision pins 409, inaccessible installations 404. The simulated monotonic revision field is a test contract. A real provider adapter would need to resolve current state independently.

## Read-only preview routes
The preview serves a single recorded synthetic run. Its method and path allowlist includes the application shell and assets, POST and DELETE session, GET investigations, snapshot, progress and report. No hooks, manual intake, replay creation, cancellation or decision routes. The same session and origin rules apply. The displayed source revision and sample run ID identify different objects.
