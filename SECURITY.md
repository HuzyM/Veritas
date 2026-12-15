# Proposed safety boundary and execution decision
**Default deny.** No isolation has been implemented or verified. Until independent acceptance, execute only project-authored, reviewed, hash-pinned demonstration fixtures. A valid webhook, owner identity or model output cannot confer execution trust.

## Threats, controls and independent checks
| Exposure | Control | Required negative check |
|---|---|---|
| Forged events, replay, stale installation | Verify raw HMAC-SHA256 in constant time, bound body, validate action and installation, deduplicate, recheck permissions | Changed bytes, repeated delivery and revoked access |
| Credential or tenant leakage | GitHub App metadata, Contents read and PR read only. Short-lived scoped tokens in API adapter, OS secret storage, scoped queries, redact output | Other workspace ID, revoked token, planted dummy secret absent from logs and model input |
| SQL, HTML and browser actions | Parameterized queries, allowlisted sort, escaped plain text, CSP, secure HttpOnly SameSite session, CSRF token and Origin checks | Cross-user read, unsafe markup rendered inert, invalid origin denied |
| SSRF, hostile source and dependencies | Fixed GitHub API origin, IDs instead of supplied URLs, disable redirects, cap sizes and paths, skip links, submodules, archives and binaries. No imports, plugins, install hooks or project configuration from input | Reject remote paths, oversized data and unknown dependencies |
| Prompt injection, tool escalation, cost | Treat code, comments, logs and tool results as untrusted data. Minimize context and deny external model transmission by default. Typed allowlist, policy and atomic reservations outside AI | Embedded instructions cannot change scope, invoke shell, alter evidence or exceed caps |
| Forged evidence or approvals | Trusted coordinator hashes artifacts, checks provenance and records external exit status. Guest output is data. No GitHub write credentials or publishing tool | Changed digest, stale result and model approval denied |
| Exhaustion and parser risk | Bound file count, bytes, nesting, process resources, output, concurrency and wall time. Disable AST or external parsing of untrusted inputs if resource isolation unavailable [18] | Large or malformed data yields explicit partial report |

## Execution tiers
1. Authorized source snapshots are inert. Permit bounded text comparison. Model sharing requires explicit data authorization. No pytest discovery, configuration loading or execution for unknown hashes.
2. Reconstruct both approved snapshots from an offline reviewed manifest. Validate every file, harness and environment digest. A fixed adapter accepts only finite bounded primitive test vectors for registered functions. No expressions, dynamic imports or shell. Compute expected values from a separately reviewed rule. Ignore model expectations for verification. Use fresh temporary workspaces, clean environment, pinned offline dependencies, disabled pytest plugin autoload, fixed arguments and external timeout. Never expose service secrets. Reject mismatches and report skipped checks. Free-form generated code stays inert.
3. Future ADR, excluded from MVP. Compare gVisor's application kernel and compatibility trade-offs [13] with disposable Firecracker microVMs on dedicated patched Linux/KVM [12]. Prefer a fresh jailed microVM per revision and attempt for hostile execution, conditional on independent review. Docker alone is insufficient. No Windows or nested virtualization assumption. Require immutable offline images, no NIC, no host shares, sockets, credentials, metadata, database or other jobs. Enforce CPU, memory, PID, disk, wall and output caps externally. Destroy on exit or crash. No host fallback.

Independent reviewers must witness benign canary isolation tests for every denied resource, cleanup, cancellation, quota, digest and failure path. Record platform and image versions, results and residual risks. Require explicit owner authorization before changing tiers. A passing test cannot prove perfect containment.

## Rollout
Local fixture replay requires no public service. Use explicit authenticated manual GitHub fetch if inbound connectivity is unavailable. Signed live webhooks require a separately approved HTTPS endpoint. No tunnel, installation, publishing or payment is authorized. Future repository writes require exact action, diff digest, current SHA, actor, expiry and one-use approval rechecked at execution.

## Local implementation limits, 14 December
Demo.ps1 expects the local Docker Desktop Linux pipe and a dedicated container. Database setup uses its local admin key. The demo API and worker receive different scoped logins. The disposable integration tests use the test database owner. Never point tests at real data. Stop all services before migration. Revision 0002 hashes existing development reports as found, without validating earlier provenance. A SHA-256 over run ID and canonical report detects changed content on read. A privileged database writer can replace both. No signed custody claim.

Only the fixed reviewed shipping fixture is allowed. The runner pins source, harness, interpreter executable, runtime DLL and reconstructed dependency sources. Host Windows and standard library remain trusted. Temporary directories, timeouts, hash checks and disabled plugins do not isolate hostile code. No new execution tier, arbitrary source, generated tests, provider traffic or external credentials. Keep the private pilot offline with a human reviewer. The older backend.replay CLI is a separate synthetic control.

## Local review boundary
Migration 0003 adds scoped append-only review decisions for the API role. Decisions contain owner-entered text. Keep secrets out of reasons. The client serves the reviewed production build from memory with self-only scripts, styles and requests. The browser check uses a synthetic timeout control and a real pinned replay. Never proxy the workspace server or expose it to another device. A private read-only preview needs its own restricted surface.

## Synthetic intake boundary
Only POST /v1/hooks/github may omit Origin and session authentication when intake is configured. It requires a valid raw-body signature under a fresh in-process random key. Foreign origins remain denied. Event and delivery headers are outside the signature. Revision deduplication also applies across different delivery IDs. This offline contract does not establish live GitHub authenticity or freshness. Do not register a webhook or expose the loopback API. The API role can insert receipts, the worker receives no intake grants. A privileged database operator remains trusted.

## Read-only preview boundary
The loopback preview retains the session, Host, Origin, CSP and scoped evidence controls and explicitly allowlists only session operations, static UI and synthetic evidence reads. No intake adapter, database credentials or worker. It uses a temporary self-signed certificate. Keep browser trust changes limited to the verified session. Never proxy this listener. The owner deferred Mac access. A future network configuration, access control review and device verification require separate authority.

Live intake remains disabled. Bound the number and lifetime of delivery aliases before enabling it. A new unsigned delivery UUID may add a row for the same authenticated body although the receipt remains unique.
