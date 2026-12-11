# BUG-018: Stage deploy fails at `start-sql` when the database is slow to start

- **Status:** Fixed
- **Severity:** Medium
- **Area:** infra
- **Reported:** 2026-10-17
- **Updated:** 2026-10-18
- **Related:** 40dc3c5 and d1e72cc on develop and staging

## Symptoms

- **Problem:** stage build c921841b (develop c5b2467, 2026-10-17 01:36 UTC) failed. The step that starts the stopped database gave up with `Operation ... is taking longer than expected`, so the migrate and deploy steps never ran and stage stayed on c2b679b. Any deploy that runs while the database is stopped by the nightly schedule can fail the same way.

## Root Cause

- **Where:** `infra/cloudbuild/deploy.yaml`, `start-sql` step (`gcloud sql instances patch hl-$_ENV-sql --activation-policy=ALWAYS`)

## Fix

- **Fix idea:** run the patch with `--async`, then `gcloud sql operations wait <op> --timeout=900`. Or poll until `state=RUNNABLE`. Treat "already ALWAYS" as success.
- **Fix notes:** the start operation took about 14 min (01:50–02:05 UTC), but `gcloud` stops waiting after about 5 min. The step now starts the database with `patch --async`, then checks `state` every 30 s for up to 30 min. If the patch itself fails (for example, a start is already running), the step still checks. The build timeout went from 3600s to 5400s. Tested on 2026-10-17 by rendering the step as Cloud Build would and running it against a stub `gcloud`: it succeeds once the database is running, succeeds when the patch fails, and fails after 60 checks.
- **Fix notes (2):** 40dc3c5 wasn't enough. In stage build 1c701310 (staging bb05ea1, 2026-10-17 21:38 UTC), the database reported `RUNNABLE` straight after the async patch, while its start operation (298d46f8) was still running. It reported `MAINTENANCE` soon after. `start-sql` passed in 35 s, and `migrate` failed with `OperationalError: connection failed: server closed the connection unexpectedly`. d1e72cc also waits until `gcloud sql operations list --filter='status!=DONE'` returns nothing. That filter was checked against the running operation, and the stub test now covers an early `RUNNABLE` report.

## Verification

- **Verified:** stage build d4ecb19b (staging 6ecb3a4, 2026-10-17 22:14 UTC) succeeded. `start-sql` saw `RUNNABLE` with operation 7f409908 still pending and waited until it finished. Then `migrate`, `deploy-web` and `deploy-worker` all passed. `hl-stage-web` runs image `6ecb3a4` and returns 200. The database was already running for that build. Cold start verified on 2026-10-18 by the stage deploy of b899a8e. The database had been stopped overnight, and `start-sql` saw `RUNNABLE` early with operation c1a8e6c5 pending. It kept waiting through `MAINTENANCE` until the operation finished, and the deploy then succeeded.

## Changelog

- 2026-10-17 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (40dc3c5 and d1e72cc on develop and staging). Verified by stage build d4ecb19b on 2026-10-17 · **Found:** 2026-10-17, while verifying BUG-016
