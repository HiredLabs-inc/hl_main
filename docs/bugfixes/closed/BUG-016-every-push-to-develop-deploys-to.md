# BUG-016: Every push to `develop` deploys to stage

- **Status:** Fixed
- **Severity:** Low
- **Area:** infra
- **Reported:** 2026-10-17
- **Updated:** 2026-10-17
- **Related:** `infra/bug-016-staging-branch`, 2d09d63; on develop

## Symptoms

- **Problem:** by design, every push to `develop` builds and deploys to the GCP staging environment, including small commits such as bug-log updates.

## Root Cause

- **Where:** stage Cloud Build trigger, `deploy_branch = "develop"` in `infra/terraform/envs/stage/main.tf`

## Fix

- **Fix idea:** create a `staging` branch, point the stage trigger at it instead of `develop`, and update `infra/README.md` and `infra/cloudbuild/deploy.yaml` comments to match.
- **Fix notes:** bug-log commits never deployed: the trigger's `ignored_files` already skips pushes that only change `**/*.md`. Code merges did deploy. The stage trigger now watches `^staging$` (reviewed plan: 1 in-place change to `hl-stage-deploy`). Promote with `git push origin develop:staging`. Checked 2026-10-17: the trigger shows `^staging$`, and pushing develop (525b396) started no build. The first push of `staging` also started no build, probably because its head commit changed only `.md` files, which `ignored_files` skips. If a promotion only adds docs commits, run `gcloud builds triggers run hl-stage-deploy --branch=staging --project=hl-main-stage`. A full deploy from `staging` succeeded in build d4ecb19b (see BUG-018).

## Changelog

- 2026-10-17 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`infra/bug-016-staging-branch`, 2d09d63; on develop). Applied 2026-10-17: `hl-stage-deploy` now watches `^staging$`, and `origin/staging` exists · **Found:** 2026-10-17 · **Type:** design, not a code defect
