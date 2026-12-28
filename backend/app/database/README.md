# Database Layer (PostgreSQL + SQLAlchemy + Psycopg)

Persists investigation history to the existing local PostgreSQL server configured via `DATABASE_URL`.

## Models

- `Repository` (`repositories`) — GitHub repository metadata
- `Investigation` (`investigations`) — workflow run investigation metadata (`run_id` uses `BigInteger`)
- `Diagnosis` (`diagnoses`) — AI root-cause diagnosis linked 1:1 to `Investigation`
- `InvestigationLog` (`investigation_logs`) — sanitized, size-capped log excerpts linked N:1 to `Investigation`

No access tokens, credentials, or unbounded raw logs are stored.
