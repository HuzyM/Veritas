# Veritas | Local development preview
Huzy approved the MVP, architecture, investigation strategy and prototype direction on 13 December 2026. Development PRs may merge autonomously into staging after all applicable checks and reviews pass. Huzy approves each main merge and separately approves each production deployment or rollback. The original product proposal follows this setup guide.

See [development](docs/DEVELOPMENT.md), [release procedures](docs/RELEASE.md) and [changes](CHANGELOG.md).

## Phase 2 local demo

Use PowerShell 7.4+, Git for Windows with OpenSSL under Program Files, Windows x64 CPython 3.13.3, uv 0.13.1, Node 22.15.0, pnpm 11.24.0 and Docker Desktop in the local Linux context. Stop old workers and APIs before migration. The PostgreSQL 16 Alpine digest in Demo.ps1 must already be cached.

```powershell
uv lock --check
uv sync --frozen --no-build
pnpm.cmd install --frozen-lockfile --ignore-scripts --store-dir .pnpm-store
pwsh -NoProfile -File .\Demo.ps1
```

Compare [the captured result](examples/phase2.json). Expect two passing base attempts, two failing head attempts and one violation at 5,000 cents. The script logs in over loopback HTTPS on port 18443, queues a replay, stops the API, starts a separate worker and new API, authenticates again and retrieves progress and evidence. API and worker exit automatically. Each demo leaves synthetic history in a fresh workspace in the dedicated veritas database in `veritas-local-dynamic`. Docker assigns a free loopback port each time the container starts. The launcher checks it before connecting. Inspect it with `docker port veritas-local-dynamic 5432/tcp`. Stop PostgreSQL with `docker stop veritas-local-dynamic` when finished. Preserve container and volume together. The key lives inside the container. No backup or automatic expiry yet.

The first dynamic launch creates a fresh database. The earlier `veritas-p2-local` container, its key and its history stay separate. Keep that container and volume if you need the earlier demo history.

The approved frontend remains separate through Phase 2. See [HTTP contract](docs/AGENTS_AND_API.md) and [testing](docs/QUALITY.md). Run `uv run --no-sync python -m backend.checks` for the offline aggregate, including the prototype rebuild and verdict controls.

## Try the preview

Open Veritas-Frontend.html from the distribution or [the workspace](prototype/Veritas-Workspace.html) from source. No server or installation is required. In the demo, open Investigations, filter to Verified, then open VER-184. Compare the two $50 attempts against R7. Press P then 2 to set High priority. The verdict should stay Verified. Press T for the simulated trace. Reload to reset edits.

The source ZIP uses a fictional reviewer. Rebuild with `node prototype/build.cjs` and compare prototype/Veritas-Workspace.html to the distributed HTML. For browser checks run `node prototype/workspace-smoke.cjs` and `node prototype/check.cjs` from the extracted root. Open workspace-smoke.html in a wide desktop window and responsive-check.html for the two smaller frames. Check for 16 desktop passes and both no-overflow messages. These generated pages are temporary.

Open prototype/Veritas-Workspace.html directly in a browser for the new interactive workspace. Press ? for shortcuts. Run node prototype/build.cjs to rebuild from workspace.js, workspace.css and trace.js. For the earlier scenario explorer, open prototype/Veritas.html. Toggle Include requirement R7 and compare the verdicts. This is fictional, in-memory UI data. It does not read the separate CLI report.

From the extracted project root with Python 3.13.3 and Node 22.15.0 run the following. Use the synced environment.

```powershell
uv run --no-sync python -m unittest discover -s tests
node --test prototype/*.test.cjs
python -m backend.replay
```

The earlier CLI compares two pinned project fixtures under three synthetic policies and prints JSON. See examples/replay.json for captured output. This is a development harness, with no arbitrary Python input, pytest integration, database, GitHub connection or live agents. Never replace fixtures with downloaded content. See SECURITY.md before extending execution.

## Approved product direction
**AI proposes. Software verifies. Humans decide.** Help a Python maintainer decide whether a pull request broke an agreed behavior. Start with one local reviewer, one authorized GitHub repository and a controlled pytest demonstration. Make each claim inspectable even when the correct answer is “we don't know.” The following describes intended release behavior.

## The demonstration
A fictional rule R7, approved before review, grants free delivery on orders of at least 5,000 cents. A PR changes >= to >. Run identical cases at 4,999, 5,000 and 5,001 against both pinned revisions. If only the head charges delivery at 5,000 twice in fresh runs and R7 still applies, show the violation and link its artifacts. Remove R7 and the same observation supports a potential issue. Replace R7 with an approved stricter threshold and the change is intentional. A timeout justifies no behavioral conclusion. These are design examples.

## Why this product
Reviewers must separate useful comments from speculation and distinguish regressions from intended changes. This is a demand hypothesis. Vendor documentation establishes competitive overlap, not market demand or comparative accuracy. Source numbers resolve in [Research](docs/RESEARCH.md).

| Product | Documented strength | Implication |
|---|---|---|
| GitHub Copilot [1] | Project context in PR review | Repository search alone gives little reason to switch |
| CodeRabbit [2] | PR unit test generation | Show where expected results came from |
| SonarQube [3] | New-code quality standards | Complement existing gates with behavioral evidence |
| Snyk [4] | PR checks and fixes | Leave dependency remediation to existing tools |
| Semgrep [5] | Diff-aware scanning | Reuse checks and keep rule alerts distinct from proven behavior |
| Qodo [6] | Multi-agent review | Compare delegation against simpler approaches |
| Cursor Bugbot [7] | Cloud agents test fixes in VMs | Execution alone is insufficient differentiation |

**Bet to test.** A reviewer can decide faster and as accurately with a requirement, exact inputs, repeat outcomes, provenance and limitations together. Recruit five Python maintainers with consent, counterbalance matched cases against ordinary PR comments, measure correct verdicts, time and trust errors. Target four of five correctly explaining both verified and unsupported cases and a 20% lower median decision time without lower accuracy. Small pilot only. If teams lack written rules, prioritize capturing reviewer-approved examples. If replay adds no value, revisit scope before infrastructure spending.

## Proposed release contract
- R1. Authenticate one local user, connect an explicitly authorized repository read-only, ingest and deduplicate a real PR, pin revisions and flag stale or inaccessible runs.
- R2. Compare deterministic diagnostics, trusted fixture pytest results and coverage. Retrieve relevant Python symbols and tests. Show exact skipped work on unsupported inputs.
- R3. Demonstrate real bounded investigation, tool choice, refinement and test-case generation. Exercise optional specialist delegation on the same benchmark. Model access requires separate authorization.
- R4. Classify every finding, expose replay inputs and immutable evidence, log local decisions and require separate human permission for external effects. No write path in MVP.
- R5. Recover leased jobs, support cancellation, meter cost and stream resumable progress. Default to no outbound model traffic and deny untrusted execution.
- R6. Provide accessible review UI, reproducible evaluations, working CI, documented local setup and independently reviewed controls. [Plan](PLANS.md) defines acceptance.

**Deferred** arbitrary repository or generated Python execution, automated repairs, PR comments, merge blocking, multi-tenant hosting, extra languages, deep dependency graphs, embeddings, continuous mutation runs, standalone analytics, paid deployment and autonomous security investigations. No claim of exhaustive review. Limited execution, code privacy, installation friction and missing specifications are adoption risks. Start with an owner-controlled demo PR so the full path is demonstrable without opening execution to arbitrary sources.

## Approved choices
| Decision | Recommendation and consequence | Alternative and cost |
|---|---|---|
| Product | Approve R1–R6, including a fixture-only execution MVP. Real repositories outside the manifest receive limited review | Require general execution at launch, adding a separate runner program and blocking early proof |
| System | One Python codebase, separate API and worker, PostgreSQL and React/Vite. One operational database | Distributed services or managed workflows add deployment and reconciliation work |
| AI | Compare four modes, default to the simplest passing strategy. Use constrained test data | Mandatory specialist on every run increases latency and spend without measured benefit |
| UX | Approve prototyping an evidence-first workspace | A dashboard-first path delays review of the actual claim. Visual sign-off remains separate |

Approval started P1 locally. It grants no permission for paid calls, external changes, credential use, public endpoints or untrusted execution.

## Effort and operating assumptions
Planning estimate for one engineer with agent support, not a delivery guarantee. Foundation and replay 6–10 engineer-days, intake and UI 5–9, investigation and comparison 7–12, evaluation and release review 5–9. Total 23–40 excluding approvals, recruiting, infrastructure problems and strong isolation. Re-estimate after P1. Budget a development target of four logical CPUs, 8 GB free RAM and 10 GB free disk. Verify locally. At 5 MB retained per run × 20 runs/day × 7 days allow 700 MB plus database, images and overhead.

Local fixtures target $0 incremental service fees on existing hardware. Illustrative USD rates only, not a quote. At $2/M input and $10/M output, 20k input + 3k output costs $0.07 per AI investigation, $42 for 600. Forty cases × three AI modes × three repeats costs $25.20 at those assumptions. Cap at $0.10/run and $36 per pilot after separate approval. CI minutes, infrastructure, electricity, retries beyond budget and external hosting are excluded. Check actual model, currency, data terms and quotas before use.

## Reading order
[Plan](PLANS.md) · [Architecture](ARCHITECTURE.md) · [Safety](SECURITY.md) · [Agent contracts](docs/AGENTS_AND_API.md) · [Quality and evaluations](docs/QUALITY.md) · [Design](docs/DESIGN.md) · [Decisions](docs/adr/0001-foundation.md) · [Engineering guide](ENGINEERING_GUIDE.md) · [Progress](PROGRESS.md) · [Development instructions](AGENTS.md)

## Public context inspection
Run `uv run --no-sync python -m backend.context` from the root. The offline command lists the pinned shipping function and its test, excerpts, line numbers, digests, skipped files and recall for both revisions. It accepts no repository input. See ENGINEERING_GUIDE.md for limitations.

## Local investigation workspace
Use the locked setup above and run `pnpm.cmd run build`, then `pwsh -NoProfile -File ./Demo.ps1 -Workspace`. Enter a unique temporary password of 20–512 characters at the private prompt. Open https://127.0.0.1:18443 on this PC. Compare the temporary certificate SHA-256 with the console before trusting this session. Stop on mismatch. Do not install a root certificate or change system trust.

Sign in, choose New investigation and start R7-v1. Inspect $50, both attempts, Report JSON and View trace. Acknowledge or dismiss with a reason. A second run for the same rule makes the first historical even if the second is cancelled. The last 30 runs and last 30 decisions per run are shown. Use the investigation fragment to revisit older runs in the same workspace. Reload requires sign-in. Sign out to revoke the session. Press Enter in the launcher to stop both services. The next launch creates a new workspace. This mode can run only the reviewed shipping fixture. Keep it on loopback.

Run `pnpm.cmd run test:web` and `pwsh -NoProfile -File ./Demo.ps1 -BrowserTest` for client and installed Windows Edge checks. The browser test uses a disposable profile pinned to the temporary certificate key and writes local screenshots under reports. Run `pnpm.cmd run lint` for ESLint and `pnpm.cmd audit` for public dependency advisories.

## Offline intake
In the connected workspace, open Synthetic intake and choose Fetch fixture PR, then Reconcile fixture PR. Both should return the same receipt and pinned revisions for repository 1, PR 1. These operations do not enqueue a replay. The demonstration uses synthetic identifiers and a per-process signing key. No GitHub App, inbound endpoint or network fetch is needed. The remaining live receipt needs separate owner authorization.

## Windows read-only preview
After a reviewed staging merge, check out its clean, verified commit. From the repository root with the locked environment installed, run `.venv\Scripts\python.exe -m backend.preview_stage --prepare RUN_ID` using the successful staging push run number. The preparation command reads the public project run and source package with GitHub CLI. Use the project-local pnpm store from setup and installed Edge. Keep the previous site until preparation succeeds. See [release controls](docs/RELEASE.md).

Double-click Start-Preview.cmd to start the prepared site offline. The console shows the revision and local address. Choose a unique temporary password of 20–512 characters at the hidden prompt. Compare the browser certificate SHA-256 with the console before entering that password. Stop on mismatch. Do not install a certificate or change system trust. Sign in to inspect the synthetic shipping report and select the $50 row for both attempts. Sign out to revoke the current session. Stop with Ctrl+C and restart with a new password to revoke access for anyone who knew the previous one. No database or worker is needed. Mac access remains deferred.
