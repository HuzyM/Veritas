# Development and review

## Start one task
Read AGENTS.md and SECURITY.md. Check the working tree, fetch the confirmed origin and verify the latest staging tip. Record the owner, scope, dependencies, allowed files, test, exit condition and time budget in PLANS.md. Use GitHub Issues for meaningful external tracking when connected. Link the issue to the ledger rather than maintaining competing plans.

```sh
git status --short --branch
git fetch origin
git switch -c fix/VER-007-expired-session origin/staging
```

Offline, use local staging after checking its history. Supported task prefixes are feat, fix, refactor, test, docs, chore, ci, build and perf. Reserve hotfix for the release procedure. Use a VER ticket with at least three digits and a short lowercase hyphenated slug.

## Local checks
Use [setup](../README.md) and [verification](QUALITY.md). After reviewing the hook code, run `python -I backend/governance.py install` from the primary checkout. This installs repository-local commit-msg and pre-push hooks, shared by linked worktrees. Installation declines unknown or differing hooks. Compare installed copies before an upgrade and obtain approval before replacing them. The copies do not track branch changes. Hooks guard ordinary Git operations. They cannot provide server enforcement or prevent all local history changes.

1. Prove the expected failure, implement the smallest change, run affected tests and regressions. Keep external and private inputs out of fixtures.
2. Read the entire diff, including new files. Stage explicit paths. Run `git diff --cached --check`, `git diff --cached` and `python -m backend.secret_check`. Review sensitive files manually too.
3. Commit one coherent change. Use `fix(auth): reject expired sessions`. Keep the subject near 50 characters, preferably under 72. The automated limit is 100. Use the task types except hotfix, plus style and revert. Use ! before the colon for breaking changes and explain migration in a BREAKING CHANGE footer. Add a body only to explain constraints or decisions. Never write filler such as “final changes”.
4. Push the matching task ref and open a PR against staging. Use `fix(auth): reject expired sessions [VER-007]`. Use the PR template, remove empty sections, describe why the change matters and what actually passed. Link rather than close an issue until its intended milestone on the default branch. Split large changes where practical and justify reviews above 1,000 lines excluding generated noise.
5. Give an independent reviewer the diff, base and head IDs, acceptance criteria, constraints and test outcomes. Review correctness, security, recovery, performance, design and test gaps. Record each finding as Critical, High, Medium, Low or Informational with path, consequence, proposed correction and evidence. Reproduce before changing code. Resolve findings before autonomous merge. Escalate unresolved risks to Huzy. Recheck changes and resolve conversations. Never send private content to an external review service without permission.
6. Huzy authorizes the lead to merge eligible development PRs into staging without another prompt. Check all of the following immediately before merging.

   - Same-repository task branch in HuzyM/Veritas, within authorized scope, ready for review, targeting staging and up to date with its current base.
   - All applicable checks pass, including verify, database, Windows and the required aggregate. Confirm all requested reviews have finished successfully, including independent QA and security review. Record evidence against the current head and base. Check comments and threads. No unresolved findings, change requests or pending reviews.
   - If either revision changes, repeat verification and review. Stop on missing evidence, stale results or blocked checks. Never bypass protection or queue a merge based on CI alone.
   - Recheck both revisions and supply the verified head SHA when merging. Squash into staging with a concise Conventional subject and PR reference such as `fix(auth): reject expired sessions (#42)`. Verify the merged tree, staging workflow and source package before marking the change complete or advancing the preview. Investigate failures and keep the last verified preview. After confirmed merge and authorization for deletion, remove only the completed task branch. Keep both permanent branches.

## GitHub setup and verification
The public repository is HuzyM/Veritas. The sanitized root is 5085239. Never push the private local archives or mix their ancestry into public branches. Keep main as default. Permit squash and merge commits, disable automatic branch deletion and avoid linear history on main. Protect both permanent branches with active rulesets requiring PRs, resolved threads, the successful Veritas checks aggregate from Actions and current verification. Block force pushes, direct updates and deletion. Require zero independent human approvals while retaining the independent review process above. Select squash only for staging and merge commits only for main where supported. Keep bypass permissions minimal. Require successful staging verification on main before enabling releases. Do not require missing status contexts before bootstrapping the first validated PR. Inspect actual plan, administrator permissions and exact check names first.

On 14 December 2026 GitHub returned active rulesets 29454434 and 29454436 with no bypass actors. Both require an up-to-date aggregate check from GitHub Actions (15368). Main requires staging deployment and a merge commit. Staging requires squash. Deployment environments accept only staging and main respectively. Production requires the owner as reviewer. No deployment credentials were added.

Confirm enforcement on a disposable branch with equivalent rules. Verify rejection of direct edits, failed checks, unresolved threads and incorrect merge methods without touching protected history. Confirm environment access and owner control. Record ruleset IDs and results. Local hooks and CI cannot enforce who clicked Merge. Review workflow changes carefully because PR code can change its own checks. Prefer an independently protected required workflow where available.

## Reuse
Carry over the template, review process, governance validator and its tests. Adapt the ticket regex, branch names, release provider and merge rules. Replace the Python, Node, PostgreSQL and Windows checks with the new stack's real gates. Keep environment credentials, deployment adapters and fixture allowlists project-specific.
