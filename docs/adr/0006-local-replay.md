# ADR 0006 | Local fixture implementation, 14 December 2026

Within ADRs 01 and 02, one replay has one claimable step. Keep the lease and terminal report on the scoped investigation row and append events separately. This keeps each transition atomic without an additional queue. A crash repeats at most one bounded fixture replay. Revisit before adding expensive, non-repeatable steps. The public demonstration uses a single configured principal and a single hashed session. An API restart invalidates it and leaves the durable run intact. This limits session exposure but precludes horizontal API scaling. Revisit before multiple principals or processes.

Use the available local PostgreSQL 16.15 image pinned by digest. CI separately targets PostgreSQL 17. The fixture guest uses the reviewed Windows runtime and locked dependency sources. Unsupported environments fail closed. No execution tier change. No live model or repository integration.
