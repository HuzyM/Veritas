# Research and development environment
13 December 2026. Vendor sources describe supported capabilities. They do not establish performance on our cases. Numbers in the report correspond to these links.

1. [Copilot context](https://docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/code-review)
2. [CodeRabbit tests](https://kb.coderabbit.ai/articles/1134523355-configure-path-instructions)
3. [Sonar new code](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code)
4. [Snyk checks](https://docs.snyk.io/developer-tools/overview)
5. [Semgrep diff scanning](https://docs.semgrep.dev/semgrep-ci/sample-ci-configs)
6. [Qodo review](https://www.qodo.ai/partners/codex-qodo/)
7. [Bugbot execution](https://cursor.com/blog/bugbot-autofix)
8. [Codex subagents](https://developers.openai.com/codex/subagents/)
9. [Codex worktrees](https://developers.openai.com/codex/app/worktrees/)
10. [GitHub webhook guidance](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks)
11. [PostgreSQL locking](https://www.postgresql.org/docs/current/sql-select.html)
12. [Firecracker host requirements](https://github.com/firecracker-microvm/firecracker/blob/main/docs/prod-host-setup.md)
13. [gVisor security](https://gvisor.dev/docs/architecture_guide/security/)
14. [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
15. [Actions security](https://docs.github.com/en/actions/reference/security/secure-use)
16. [Codex goals](https://developers.openai.com/cookbook/examples/codex/using_goals_in_codex)
17. [Evaluation practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
18. [Python AST](https://docs.python.org/3/library/ast.html)

## Local observations
Empty Windows workspace, build 10.0.26300, eight visible logical processors. No Git repository, files, dependency manifests or repository-specific configuration at inspection. RAM query denied. Git 2.55.0, Python 3.13.3, uv 0.13.1, Node 22.15.0, pnpm 11.24.0, Compose 5.4.0. WSL, gh and Docker clients present. Docker Desktop Linux engine pipe unreachable. PostgreSQL CLI, Poetry, Ruff, pytest, mypy, Semgrep, Gitleaks and Trivy not found on PATH. Active Python lacked pytest, FastAPI, SQLAlchemy, Alembic, Ruff, mypy and Playwright. No conclusion about other environments.

Codex CLI 0.154.0 reported goals, local automation and multi_agent stable/enabled. Managed worktrees experimental/off despite --worktree help. CLI emitted a PATH alias access warning. Git worktree help available. Six parallel read-only assignments actually returned. Custom agent files are documented [8], loading here untested. Use ordinary task delegation first. After initial commit use native Git worktrees where writable. Worktrees separate edits, provide no execution security. Goals persist across turns [16]. No direct goal setter verified in this surface. Recommend a bounded goal through the approved release gates plus the ledger, with active-session execution and documented resumption as fallback. No guarantee of continuous background operation. No scheduler configured.

CLI MCP inventory included chrome-devtools, codex_app, cua_repl, node_repl, Roblox_Studio and Supabase. Relevant exposed integrations include GitHub, Figma, browser controls, search, automations and project tools. Inventory is not proof of authorization. Planning, brainstorming, TDD, security, accessibility, review and debugging guidance available. No app connected or configuration changed for this project.
