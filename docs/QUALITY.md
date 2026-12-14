## P4.0 | Private split freeze

At the start of Phase 4, require independent human confirmation and three repeatable commitment tags before any AI tuning or evaluation. Phases 1 through 3 use public controls and synthetic tests only.

An independent reviewer must retain the real cases and random 32-byte key outside this workspace and all model inputs. On a private offline copy, pipe a version 1 JSON object into `python -m backend.seal`. Use fields version, key (lowercase hex) and cases. Each case specifies split (development, validation or holdout), family, change_sha256, oracle_sha256 and label (clean or defective). Hash paired snapshots and approved oracle material separately using a stable reviewer-defined encoding. Verify actual labels, family assignments and provenance manually before freezing.

Keep the exact input privately. Share only the three resulting tags and compare them on a repeat run with the same key. The tool checks duplicate changes, cross-split family leakage and a balanced 40-case holdout. Synthetic tests only. No real evaluation has been frozen.

# Verification and evaluation plan
No private pilot measurements yet. Use project-authored fixtures and deterministic model doubles in normal CI. Separate prompt development, validation and frozen evaluation families before tuning. Keep labels and oracle implementations outside model context. Record approved rule provenance and applicable revision before generating any case.

## Comparison protocol
Pilot 20 defective and 20 clean held-out changes across independent fixture families, including boundary, rounding, empty-input and ordering behavior. Include intentional changes and pre-existing defects. Add separate resilience cases for missing requirements, flaky outcomes, invalid vectors, worker loss and unavailable dependencies. Have an independent reviewer freeze labels and expected cases. Do not use these cases in prompt examples. Retire exposed cases before retuning.

A runs fixed checks and existing tests alone. B adds one review prompt with a fixed initial context and no iterative tools. C allows one adaptive investigator. D enables bounded specialist delegation. All receive identical snapshots, starting context, baseline evidence, classifier and runner, including automatic validation of any submitted case. A runs once plus a reproducibility replay. Repeat B–D three times with the same model revision, total cap and wall limit per run. Randomize order. Record seed when supported, parameters, prompt and index digests, dependency locks, hardware, harness, actual spend and deviations. No provider results without approval.

| Question | Scoring |
|---|---|
| Does it find real problems? | Blind reviewers match unique root causes one-to-one. Precision TP/(TP+FP), recall TP/(TP+FN), missed fraction FN/(TP+FN), clean PR false alarms per clean PR with at least one false alert counted once. Report verified separately and combined verified + potential. Track unsupported verifications even on real defects |
| Does evidence help? | Relevant symbols retrieved in top five / all labeled relevant symbols. Report accepted, executed and semantically valid cases / proposed cases separately. Mutation score = killed / eligible non-equivalent mutants, list excluded and uncertain mutants |
| Is it reliable? | Completed / started, recovered / recoverable fault injections, cancellations honored, timeouts, p50/p95 duration, tokens, cost per run and per true positive. Include partial runs and misses. Undefined denominators are N/A |
| Are fixes safe? | Deferred until remediation. Independently specified hidden cases and full regression suite, correct patches / attempted and new regressions / attempted. Passing selected tests cannot establish general correctness |

Publish counts, uncertainty clustered by fixture family, model variability and failures. Proposed gates: zero unsupported verified claims, at least one reproducible true verification, full evidence links, all critical denial and recovery tests pass. Aim ≥80% combined precision, ≥60% recall, ≥95% completion on eligible pilot runs. Promote D only with ≥10 percentage points recall gain over C, no measured precision loss, ≤1.5× mean cost and within latency cap. If uncertain, keep simpler mode and collect more cases. Demonstrate a real tool-driven run regardless. Record misses honestly. No production generalization from this pilot.

## CI and release
- On every PR and main change call reusable least-privilege GitHub Actions workflows with pinned action SHAs, lockfile installs, no PR secrets, ephemeral hosted workers and no untrusted customer execution. Require formatting, Ruff, strict mypy, pytest unit, API/schema and real PostgreSQL migration/integration/race tests, deterministic AI regressions, secret and dependency checks. Add ESLint, typecheck, Vitest, keyboard and Playwright smoke, production builds and image scanning as targets appear. Missing required checks fail. Publish sanitized test and coverage reports.
- On schedule or manual approval run mutation, load, retention, crash and broader browser checks on controlled fixtures. Real-model comparisons require separate data and spend authorization, never PR triggers. No use of privileged workflow events to execute fork code.
- Protect main with passing aggregate status, independent review and no force pushes once repository administration is authorized. Validate clean install, empty and previous schema upgrades, restore rehearsal, artifact digest, local smoke and rollback before release. No automatic deployment. Record failed checks and remediation in PROGRESS.md.

## Local verification, 14 December
To verify a restart, record `docker port veritas-local-dynamic 5432/tcp` after the suite, stop that container and run the demo. Confirm the new binding is a single 127.0.0.1 endpoint and the replay succeeds even if the assigned port changes.

After README setup, use a fresh PowerShell process for each launcher command. The test mode migrates veritas_test and runs all tests. It writes random scoped synthetic rows and exercises real process termination. Do not run concurrently with the demo on port 18443.

```powershell
pwsh -NoProfile -File .\Demo.ps1 -TestSuite
uv run --no-sync ruff check backend tests migrations
uv run --no-sync ruff format --check backend tests migrations
uv run --no-sync mypy --strict --explicit-package-bases backend tests migrations
uv run --no-sync python -m backend.checks
```

The offline aggregate runs the unittest subset and Node suite. Full pytest additionally exercises the API and PostgreSQL. Use only a new disposable database for an Alembic downgrade rehearsal. Never downgrade the demo database. No hosted CI or private evaluation evidence is implied.

Run `uv audit --locked --no-build` for public package advisories (experimental uv command using OSV) and `python -m backend.secret_check` after staging for selected private key and provider token formats in the Git index. Review unstaged and historical material separately. Passing these checks cannot establish absence of secrets or unknown vulnerabilities.
