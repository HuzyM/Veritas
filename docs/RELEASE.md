# Release controls

## What runs
The single reusable checks.yml workflow runs on PRs and updates to staging or main. The verify job checks metadata, actionlint, locked installs, selected credential patterns, OSV, Ruff, strict mypy, prototype reproducibility and deterministic replay. The database job migrates Linux PostgreSQL and exercises real locks. Windows runs the full suite with a disposable local database. Require the aggregate of all three. Test XML has a seven-day retention period. The candidate job stores a source bundle for 14 days after a successful staging push. No PR job needs provider credentials. Check reports before sharing. Never run untrusted code on the owner's machine.

Development titles end with the branch ticket. Changes to the target policy require base and candidate checks. The first staging PR from 5085239 has no base checker and needs explicit manual review. A PR can change its own workflow. Require independently governed controls before relying on it as a security boundary. Hooks are advisory. Initial staging tips require a conventional subject, ordinary staging changes must be squash commits. Existing history remains intact.

## Local release rehearsal
Use a fresh output directory and the approved candidate version. The example exercises only a temporary simulation.

```powershell
uv run --no-sync python -m backend.release build reports/candidate --version v0.1.0
uv run --no-sync python -m backend.release rehearse reports/candidate
```

The source ZIP comes from the committed tree and an explicit file allowlist. It excludes development secrets by path, checks recognizable credential patterns and records version, commit, tree and SHA-256 in manifest.json. Review contents manually. A source bundle is not a production image. The rehearsal checks identical bytes in separate temporary directories with a local lock, simulated health, verification and one-use authorization. To exercise failure with a distinct previous bundle, add `--previous reports/previous --fail-health`. Expect exit 1 and the previous verified artifact still active. No signed attestations, external approvals, deployment or production readiness follow from this command.

## Activation requirements
No deployment target exists. Release PRs and main push validation fail closed without independently verified staging evidence. Do not replace that refusal with PR-provided JSON. Before activation, agree on hosting, costs, a trusted builder and artifact retention. The Windows-only demo and trusted fixture runner cannot be exposed as a hosted execution service. Obtain independent containment approval first.

| Resource | Development | Staging | Production |
|---|---|---|---|
| Application | Loopback API and worker | Isolated pre-production service | Separately approved live service |
| PostgreSQL including jobs, events and reports | veritas and veritas_test | Dedicated instance, synthetic data | Separate instance, authorized data |
| Identity and secrets | Temporary owner, local roles | staging environment and identity | production environment and identity |
| Monitoring | Local test reports | Health, worker and error signals | Health, alerts, audit and recovery records |

Do not add caches, separate queues or external AI services for this slice. Use the runtime names VERITAS_DATABASE_URL per process and VERITAS_WORKSPACE for scope. VERITAS_OWNER, DEMO_KEY and DEMO_CERT are transient demo inputs. VERITAS_API_URL and VERITAS_WORKER_URL supply scoped demo logins. VERITAS_TEST_URL is test-only. Never store live values in source, PR metadata, logs or release bundles. Separate migration, API and worker roles. Configure short-lived platform identity, registry digest, target ID, TLS, health URL, backup identifier and alert routing separately per environment. Rotate by issuing new scoped credentials, rolling consumers, verifying health, revoking old grants and reviewing logs. Never copy production data into staging.

## Protected delivery sequence once infrastructure exists
1. After a squash under the [staging merge policy](DEVELOPMENT.md) and successful staging checks, serialize deployments by environment. Build once per SHA. Store immutable artifacts and a protected manifest linking issue, PR, commit, tree, build, version, each component digest and migration revision. Run vulnerability and image scans. Retain the last verified compatible release and backups throughout the recovery window.
2. Automatically deploy those bytes to staging only. Stop incompatible workers, verify a restorable backup and run approved additive migrations. Check TLS, application liveness, authenticated database readiness, worker heartbeat, queue lag, synthetic replay, cancellation and event resume. Collect integration, E2E, scan and health receipts outside the PR. Failure or changed inputs revoke eligibility.
3. Open a same-repository staging to main PR titled `release: v0.2.0`. Choose patch for compatible fixes, minor for features and major for approved breaking changes. Record the version and changelog before building. Include significant changes, verification, artifacts, migration and rollback target. Check exact staging SHA, proposed merge tree, receipts, unresolved findings and rollback compatibility. Require owner approval for the current PR revision. Merge preserving ancestry, never squash. Reverify if either tip, proposed tree, artifact or migration changes.
4. Record merged status separately. No deployment on merge. Require fresh explicit production approval bound to the exact release, merged tree and digests. Acquire a production lock, recheck current state, consume approval once, promote the same bytes and verify health with safe smoke probes. Only then record deployed status, operator, timestamps, version tag and GitHub Release. Track errors, latency, job failures, saturation, permission denials and migration health. Escalate anomalies without logging secrets.

## Recovery and hotfix
Stop rollout on failed health. Identify active and partially updated components, pause incompatible workers and preserve evidence. Obtain explicit rollback authorization. Check schema, configuration, worker and dependency compatibility before restoring the last verified immutable artifact. If incompatible, plan a forward fix or separately authorized database recovery from a tested backup. Do not downgrade live data automatically. Verify health, reconcile leases and record recovery status.

For an emergency, branch hotfix/VER-007-session-expiry from the actually deployed source, verify independently in isolated pre-production and require protected PR, security, review, artifact and owner gates. Never include unrelated undeployed main changes. Keep the exception disabled until a trusted verifier can prove the isolated lineage. Synchronize the verified fix back to staging through a separate PR under the staging merge policy.

## Read-only preview verification
The operator first checks the exact reviewed staging merge, successful push run and source artifact. The local preparation command checks the current HuzyM/Veritas staging SHA, workflow name, event, five job results, local clean HEAD and byte-for-byte reproducibility of the source bundle before reconstructing it. Build offline in a fresh directory. Use a temporary pinned-key Edge profile to check anonymous denial, login, the revision, evidence, absence of write controls and logout. Recheck staging and the served file hashes before replacing reports/preview/active.json. A failed preparation leaves the previous reference intact. Stop an existing preview before the browser check needs its port.

The startup command rechecks file hashes and serves only the selected client assets and one fixed report using the local trusted Python installation and checkout. Keep that checkout reviewed and intact. The revision identifies the selected source for the client and evidence. Local metadata does not establish signed provenance or authorize any deployment. The machine, tools, local checkout and operator are trusted. The launcher performs no network provisioning, database operations or user account changes.
