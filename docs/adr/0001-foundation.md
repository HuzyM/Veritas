# ADR 0001-0005 | Direction accepted 2026-12-13
Context for all decisions is a single local reviewer, limited budget, reproducible evidence and untrusted source data. Each row records a separately revisitable choice.

| ID and problem | Recommendation and alternatives | Trade-off, security and revisit condition |
|---|---|---|
| 01 Delivery | Modular FastAPI app and worker share one typed domain. Compare microservices and Next.js-only backend | Python fits AST and pytest. Avoid distributed writes and duplicated contracts. Shared schema couples releases. Separate process credentials. Split when independent scaling or ownership requires it |
| 02 Recovery | PostgreSQL jobs with SQLAlchemy and Alembic over SQLite, Redis/Celery or Temporal | Atomic receipt and queue, real row locks, one backup. Polling and lease correctness cost engineering time. Fence writes and test crashes. Adopt durable engine when cross-service waits or recovery complexity justify it |
| 03 Reasoning | Typed state machine and provider adapter over LangGraph, Agents SDK or PydanticAI | Explicit policy and low overhead, more custom recovery tests. LangGraph checkpoints [14] suit complex branching, SDK handoffs suit provider-centric teams. Revisit for many parallel joins. No framework grants permissions |
| 04 Client | React, Vite, TypeScript, semantic HTML, CSS tokens and SSE over Next.js, component suite and WebSockets | Private app has little SSR need. Static build simplifies deployment. Same-origin session and resumable one-way events plus POST controls. Revisit for server rendering or bidirectional interaction |
| 05 Analysis | Python AST, lexical search, Ruff and pytest/coverage on trusted fixtures. Compare Tree-sitter, pgvector, mypy, rule scanners and mutation tools | No external embedding disclosure or extra service. Lexical misses indirect matches. Pin parser grammar, enforce resource limits. Add vectors only on measured retrieval gaps, Tree-sitter for additional languages, mutation on screened fixtures only. Strong runner is a separate decision in SECURITY.md |

Use uv and pnpm locks, pytest for backend, Vitest and Playwright for UI, GitHub Actions for reusable checks. Standard Git and Compose for local services if available. No Kafka, Kubernetes or additional datastore required. Record actual decisions and superseding evidence after approval.
