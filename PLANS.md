# Veritas | authoritative implementation ledger
Huzy approved Phase 0 and the frontend. Public baseline 5085239. Historical local baseline 692d2f0. See PROGRESS.md for 14 December evidence. Formal phase acceptance remains open.

- P1.1 Local acceptance met. Git, clean frozen installs, Docker and PostgreSQL verified. See 91894e9 and Demo.ps1.
- P1.2 Passed. PR #1 merged at 329ca90 and all five staging jobs passed. 602d312 gates locked quality and database jobs. PR #1 exercised hosted checks and published the Windows report. First hosted Linux race fixed in 5753bff. Required aggregate and Windows report verified at a6c4c71. Reverify checks and reviews on each newer head. f711be1 adds index credential patterns and locked OSV audit. Both passed locally.
- P1.3 Public controls reviewed. Huzy moved the independent private freeze to P4.0 on 14 December 2026. Never expose the private key or cases.
- P1.4 Owner sign-off and keyboard smoke recorded. See [PR #2](https://github.com/HuzyM/Veritas/pull/2) for keyboard, reflow, native zoom and accessibility tree checks. Huzy verified spoken labels and focus return with Windows Narrator in Chrome. Preserve prototype.
- P2.1 Public exercise implemented locally in 0b63a96, c06705e and 8b044f4. Paired pytest, coverage, changed oracle, timeout, cancellation and digest rejection. See examples/phase2.json. Acceptance depends on P1.3.
- P2.2 Local implementation in 5aef0a4, 8b044f4 and 045f767. Real PostgreSQL recovery, cancellation, integrity and migration checks.
- P2.3 Local demo in 8b800cc, 8b044f4 and 045f767. HTTPS restart, reauthentication, event resume and scoped artifact checks. Acceptance depends on P1.2 and P2.1.
- PR #2 merged at 33458f7 and passed staging. PR #3 passed staging at 97c0a3f. PR #4 passed staging at 8ee8471. Huzy started P3. P4.0 must precede any AI tuning or evaluation.

## Active Phase 3 work
One session per ticket, dependencies and exit checks in the table below. Lead owns shared documentation, contracts and integration. Require independent QA, security review and staging verification for each revision.
- [VER-006](https://github.com/HuzyM/Veritas/issues/5) Lead and client engineer. P3.1 web, dependency locks, CI, API, store, additive migration, launcher, packaging and tests. Authenticated browser flow and concurrent decisions verified at c1d3016, staging 49450335380.
- [VER-007](https://github.com/HuzyM/Veritas/issues/8) Integration engineer and lead. P3.2 backend/github, API, migration, launcher, web and tests. Offline signed receipts and reconciliation merged at b5a8fd0. Real receipt awaits separate authorization.
- [VER-008](https://github.com/HuzyM/Veritas/issues/6) Analysis engineer and lead. P3.3 backend/context, offline CLI and tests. Verified 53f1867 and its source package in staging run 49393353258. Public fixture only.
- [VER-010](https://github.com/HuzyM/Veritas/issues/13) Lead, one session after VER-009. Web evidence, local server loop settings, tests and docs. Exit after accurate file and rule explanations, disconnect checks, Edge reflow, independent QA and security, CI and staging package verification.
- [VER-009](https://github.com/HuzyM/Veritas/issues/9) Lead and preview engineer. Huzy deferred Mac access on 14 December. P3.4 loopback preview, launcher, web, tests and runbook. Windows only for this delivery. Verify the selected staging artifact and denial in Edge. Cross-device verification remains deferred.

## Pre-Phase 3 workflow
- VER-005, complete, lead, one session. After VER-004, align project instructions, development and release docs, README, ledger, progress and local handoff. Verify staging-only authority, owner release gates and private preview scope by independent review and CI.
- VER-004, complete, lead, one session. Update Demo.ps1, launcher tests and docs for Docker-assigned loopback ports on the pinned local PostgreSQL image. Preserve the old container. Reject unsafe bindings, pass the database suite and replay after restart.
- VER-001, lead, [PR #1](https://github.com/HuzyM/Veritas/pull/1). CI, Git hooks, tests and documentation. Depends on reviewed local baseline. Exit after policy failures and success cases, actionlint and real PR checks. One session. Merged at 329ca90.
- VER-002, release engineer. Local build and verification rehearsal with independent tests. Depends on locked source. No live providers. Integrated under VER-001. One session.
- VER-003, lead. Audit the approved prototype for keyboard access, reflow and contrast before Phase 3. Only accessibility fixes and tests. No redesign. One session.

Each row is an independently testable delivery. Shared definition of done: intended red test witnessed, implementation green, regression and applicable CI checks pass, independent QA and safety review recorded, docs and learning guide updated. For design or research record independent review against acceptance criteria instead of code tests.

| ID / phase | Owner · requires · requirement | Deliverable and objective | Acceptance test and evidence required | Safety condition |
|---|---|---|---|---|
| P1.1 Foundation | Lead · owner approval · R6 | Initialize local Git if still empty of history, preserve docs, pin backend and web toolchains, README setup | Fresh install and version transcript, real PostgreSQL connectivity or recorded blocker | Check dependencies before install, no global changes |
| P1.2 Quality | DevOps · P1.1 · R6 | Reusable checks in .github/workflows | Seeded failing check blocks aggregate, corrected build passes, save logs | No secrets or publish token |
| P1.3 Oracle | QA · approval · R2,R6 | fixtures/demo, public rules and clean controls | Independent review of public boundary expectations | Keep holdout private from implementers and models |
| P1.4 Prototype | UX · approval · R6 | Clickable mock of two R7 states and failure paths | Keyboard walkthrough and owner visual sign-off | Fictional data labeled |
| P2.1 Replay | Backend · P1.1,P1.3 · R2,R4 | backend/evidence policy and fixture runner | Show paired results, changed oracle, timeout and unknown digest tests, save replay bundle | Hash allowlist only |
| P2.2 Durability | Data · P1.1 · R5 | backend/store, migrations and worker | Concurrent duplicate, expired lease, stale write, restart and cancel integration traces | Scope checks and fenced writes |
| P2.3 Local slice | API · P2.1,P2.2,P1.2 · R1,R4,R5 | backend/api session, replay, report and SSE | One authenticated replay survives restart, event resume and unauthorized read tests | Local binding, CSRF and artifact ACL |
| P3.1 Workspace | Frontend · P1.4,P2.3 · R4,R6 | web investigation view and local decisions | Browser trace of evidence, keyboard, cancellation, stale and partial runs | Escape all logs and code |
| P3.2 Intake | Integration · P2.3 · R1 | backend/github signed hook, manual fetch and reconciliation | Simulated duplicate, invalid signature, revocation, old event tests then authorized real PR receipt | No live access until authorized. No arbitrary execution |
| P3.3 Context | Analysis · P2.1 · R2 | backend/context symbols, lexical ranking, static and coverage adapters | Known relevant symbols returned, record recall and skipped-file list | Permission filters and parse limits |
| P3.4 Private staging preview | Lead and QA · P3.1,P2.3 · R6 | Serve verified staging on the PC and Mac through authenticated private HTTPS with synthetic data. Document URL, revision, startup, stop and access revocation | Test both devices, deny unauthorized access and verify the same revision and evidence. Record any untested device | No public ingress, exposed database, worker or live credentials. Require permission before provisioning or changing network settings |
| P4.0 Private freeze | Independent human reviewer · P3.1,P3.2,P3.3,P3.4 · R2,R6 | Freeze development, validation and holdout families per [QUALITY](docs/QUALITY.md) | Verify provenance, labels, balanced 40-case holdout and three reproducible commitment tags. Record reviewer confirmation | Keep cases and key offline outside model access. Block all AI tuning and evaluation until verified |
| P4.1 Baselines | Evaluation · P4.0 · R3,R6 | eval runner A/B, typed model adapter and budget ledger | Reproducible deterministic report, invalid output and cost reservation tests | Doubles first, approved provider only |
| P4.2 Investigator | AI · P4.1 · R3,R5 | backend/investigator adaptive tool loop and case adapter C | Observation changes next action, independent oracle rejects invented expectation, trace budget stop | No shell or generated Python |
| P4.3 Delegation | AI and QA · P4.2 · R3 | Optional specialist D and deterministic branch join | Duplicate branch, conflict and simultaneous budget tests, authorized live trace | Shared cap and minimal context |
| P5.1 Pilot | Independent QA · P4.3 · R6 | Frozen four-arm comparison and reviewer study | Publish raw denominators, uncertainty, misses and adoption decision per QUALITY.md | Authorized spend and participant consent |
| P5.2 Release | Lead and independent reviewer · P3.1,P3.2,P5.1 · R1–R6 | Local release, controlled demo PR, runbook and limitations | Clean setup, real authorized ingestion, tool trace, replay, fault tests, CI and containment report | No general execution, external writes or deployment |

## Dependencies and escalation
Likely critical path: approval → P1.1 + P1.3 → P2.1 → P3.3 → P4.0 → P4.1 → P4.2 → P4.3 → P5.1 → P5.2. P2.2 and P1.2 must join at P2.3 before P4.0. P3.1, P3.2 and P3.4 also join at P4.0. Prototype, CI, data and fixture work can overlap. Begin P3.1 and P3.2 independently once eligible. Delayed visual sign-off, GitHub permission or evaluation access may become critical. Use synthetic events and doubles to continue local work without mislabeling them as live verification.

First demo is P2.3, a replayable report before GitHub or model dependence. Second demo connects authorized intake to the workspace. Third shows adaptive investigation and the benchmark decision. A failed safety gate blocks release regardless of other scores.

## VER-003 | P1.4 follow-up
Lead and accessibility engineer, approved prototype only, one session. Keyboard, focus, contrast and reflow fixes in 76071e3. Local browser and Node results in PROGRESS.md. Native zoom and accessibility tree checks passed. Huzy confirmed the Narrator walkthrough. Merged at 33458f7.
