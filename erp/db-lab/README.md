# Row-storage migration lab — not an operating database migration

This isolated PostgreSQL 17 prototype exercises separate stock rows, row locks, deterministic locking order, idempotency, atomic movement/settlement and audit event consistency, plus lossless JSON snapshot decomposition/reconstruction. The GitHub test service is disposable and does not access the company's database.

Do not deploy this lab SQL to Supabase. Production adoption requires real immutable transaction identifiers and migration mapping; authenticated employee authorization with RLS and server-derived actor; historical date replay and sequence/LOT mapping; production genealogy, price/tax snapshots, stocktake, reversals, QC claim atomicity, linked financial settlement, personal data separation, rollback, data reconciliation and old-client write cutover. The stock lab accepts canonical LOT keys and delta amounts rather than the full production domain model. Its test is not a production or UI concurrency test.

The present company snapshot retains compare-and-swap conflict protection and must not be replaced by last-write-wins. Migrate only after isolated reconciliation and actual end-to-end production-shaped concurrency testing succeed.
