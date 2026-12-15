## How to interpret the offline checks

A passing process can still print an inconclusive verdict. The aggregate compares each expected verdict and rejects a stale workspace build even when individual suites pass. The fixture runner now checks a fixed harness digest before launching. Recording an interpreter digest helps explain differences between machines, but it cannot establish isolation. A private split commitment detects changed inputs under the same key. It cannot prove the reviewer assigned the right label.

# Engineering guide | design exercises
Implemented offline experiment in backend/replay.py with tests/test_replay.py. A fixed subprocess runs only the digest-checked bytes, twice per revision. A fresh directory reduces shared state but is not a sandbox. Changing the policy leaves observations constant. Tuples and per-report copies keep a caller from changing future expectations. For n inputs and r repeats the comparison work and retained results scale as O(nr), plus process startup. No concurrent writes or database here. Consider how a child timeout differs from a legitimate false result and why a digest cannot establish business intent. CLI work by Codex, requirements and direction approved by Huzy. Remaining sections are design exercises. Planned source locations are listed in PLANS.md. Huzy owns product and technical decisions. Credit implementation and reviews to their actual authors. Record approved decisions and personally performed experiments before using this project in interviews.

## Why a failing test can be wrong
A test expecting free shipping at 5,000 cents embeds an assumption. A signed-off rule makes the expectation independently checkable. A green base is historical evidence only. If the threshold was intentionally raised, a red head may be correct. Explain the difference between an observation, a hypothesis and an oracle. Which test could pass on both revisions while still missing the defect?

## Why claims need fencing
A claims a job, pauses and loses its lease. B claims epoch 8. A resumes with epoch 7. Even if both workers computed the same answer, only the active epoch should commit. Test with two real connections and a forced pause. A unique delivery ID alone cannot prevent repeated provider charges. What should happen if a model request succeeded but its receipt was lost?

## Why start with lexical retrieval
A linear scan of N source bytes costs O(N) per query for fixed patterns. Keeping the best five of M candidates with a bounded heap costs O(M log 5) time and O(5) selection space, excluding parsed trees and text. An identifier rename can break exact matching. Compare retrieval misses before paying to embed source. Why must permission filtering precede ranking?

## Learning record
For each delivered slice add source and test links, motivation, mechanism, rejected alternative, patterns, complexity, concurrency, failure and abuse cases, scaling limit, actual evidence and a counterexample question. Never describe planned work as deployed.

## From claim to report, 14 December
Read [store](backend/store.py) with [race tests](tests/test_store.py). SKIP LOCKED permits progress past a locked row. It cannot stop the former owner writing later. Each commit therefore checks workspace, run, epoch, version, state and the database clock. The crash test kills a process, advances expiry and races three claimants. Removing the expiry predicate would allow the old worker to commit before a replacement appeared. Event and report changes share one transaction, so an event failure rolls back the transition. Indexed lookup costs grow logarithmically with rows plus any locked candidates skipped.

Compare [runner](backend/runner.py) with [demo](backend/demo.py). For three fixed inputs, two revisions and two repeats, four fresh pytest processes produce twelve observations. Startup and dependency reconstruction dominate. An exit status of 1 alone could be a harness failure. Require typed observations, exact covered lines, matching exit code and independent rule before classification. R7-v2 refutes the same regression claim. See [captured run](examples/phase2.json). No conclusions about unseen code follow.

## Bounded context retrieval
Pass already authorized bytes to build_index with a server-selected principal, repository and revision. The caller must check permission before acquiring bytes and again before sharing results. Scope equality catches mixed records but cannot authenticate a caller. No persistent index or external search. At most 50 files, 256 KiB per file, 2 MiB total, 500 declarations, 80 lines and 4 KiB per excerpt. Query with search(index, "free_delivery"). Exact names precede lexical overlap with path and line ties. The five-result budget counts up to 6,000 UTF-8 bytes of text, names and paths, excluding metadata and serialization overhead.

The public shipping query should retrieve both free_delivery and test_free_delivery. A matching declaration inside a multiline string could be spurious. A dynamically resolved caller might be missed. Treat all text as inert. Inspect partial, skipped and denied before interpreting an empty result. adapt_static and adapt_coverage validate supplied observations only. For example, shipping_context("head", report) uses matching source digests to associate line observations. Even full line coverage cannot establish the expected price. No external parser, AST, model call or new execution tier.

## Workspace decisions
Migration 0003 adds review_decision and a recent-run index. Each API decision locks the workspace against concurrent enqueue operations, checks the scoped report digest and freshness, then advances the expected completed version. The decision and matching event commit together. Two requests at version 3 produce one version 4 and one conflict. Blindly retrying at version 4 could override a newer human decision, so read the activity first. The API role may append and read decisions. The worker has no decision grants. The database owner remains trusted.

The static React build uses Vite and strict TypeScript. Vitest exercises the adapter and evidence model. Playwright Core uses installed Edge and a temporary certificate key for the local browser check. The existing standalone prototype stays reproducible. The React app covers investigation review, without the fictional inbox, assignees or playback simulation.

## Intake and replay have separate authority
Migration 0004 adds repository, delivery and receipt tables. An installation-scoped lock serializes intake and revocation. Both uniqueness constraints on a new repository can race. Targeting just one in ON CONFLICT caused an intermittent duplicate error on the other. Let either constraint select the existing record and then require the exact installation under lock. Reusing a delivery ID with changed bytes is a conflict even when the JSON means the same thing.

The highest synthetic revision stays current. An older signed delivery can be retained without rolling it back. The receipt records whether the event was already late at arrival. It cannot indicate future staleness. Use IntakeService.current for that. A simulated provider observation can recover a missed delivery. The default manual fixture always has revision 1. Revocation survives service restarts within that workspace. Source snapshots, execution, provider tokens and model calls are outside this path.

## Preview acceptance
A staged source package and a locally generated build have different purposes. Compare the staging ZIP against the same committed tree before building its client. A passing unit test alone cannot establish which revision the browser sees. The browser checks the revision meta tag, visible prefix, artifact and logout. As a negative control, tests/test_preview.py changes one asset after selection and expects startup to refuse it. Failed verification must leave active.json unchanged. The preview reuses session controls and a fixed report through the store protocol. A POST to enqueue work is denied even to the authenticated owner.

## Reading a replay
Check the rule before calling a change a regression. Both runs of the proposed code can return false at 5,000 cents and fail version 1 yet pass version 2. The diff uses literal text from the two reviewed samples. The UI matches their report pins, and Vitest independently hashes LF-normalized source. If a pin is absent, withhold the diff. A failed trust check supplies intended pins, never proof of execution. Inspect recorded attempts for execution evidence.

The local HTTPS servers use Uvicorn's asyncio selector factory to avoid Windows Proactor socket cleanup after client resets. They handle sockets only. Worker subprocesses run separately. Keep exceptions visible. A client disconnect is independent of a shipping assertion failure.
