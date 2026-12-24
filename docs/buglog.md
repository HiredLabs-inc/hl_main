# Buglog

Master index of all bugs for Hired Labs (hl_main). Feature and infrastructure
work is tracked separately in [backlog.md](backlog.md).

## How this works

| Phase | Meaning | Individual doc lives in |
|---|---|---|
| Reported | One-line report; a single row here, no doc yet | — |
| Triaged | Investigated; root cause and fix written up | [`bugfixes/open/`](bugfixes/open/) |
| Fixing | Fix underway | [`bugfixes/open/`](bugfixes/open/) |
| Closed | Fixed or Won't Fix | [`bugfixes/closed/`](bugfixes/closed/) |

**Conventions**

- **IDs:** `BUG-001`, `BUG-002`, … — sequential, never reused. Next free ID: **BUG-057**.
- **File names:** `<ID>-<kebab-slug>.md`, e.g. `bugfixes/open/BUG-050-onboarding-empty-profile.md`.
- **Triaging a report:** copy [`templates/bugfix-template.md`](templates/bugfix-template.md)
  into `bugfixes/open/`, fill it in, and link it from the row (moving the row to *Triaged*).
- **Changing phase:** update the doc's `Status:` line, move the row to the matching
  section below, and when closing, `git mv` the doc into `bugfixes/closed/` and fix
  the link — all in one commit.
- **Approval:** a doc is approved when it's marked `agreed <date>` on its
  `Status:` line and in its row's Status here. Drafts read `draft N, <date>`.
  A human's explicit instruction to implement also approves a doc; if it's still
  a draft, the agent asks the human to confirm in chat, then marks it agreed.
  Merging a doc's PR doesn't approve it. Nothing is built from an unapproved doc.
- **Severity:** **Critical** means prod is down or data is being lost. **High**
  means a security or data risk, or a crash on a normal path. **Medium** means a
  crash on an edge path, or something broken that people use. **Low** means
  cleanup, dead code or tooling. Mark anything not reproduced as *Suspected*.

---

## Reported

| ID | Title | Area | Doc | Updated | Status |
|---|---|---|---|---|---|
| BUG-053 | "Find new jobs" gets Google's "unusual traffic" page instead of job results, and Google now redirects to a newer results page than `cold_apply/jobs.py` expects. Seen from a dev machine; prod not checked | cold_apply | — | 2026-12-23 | Reported · Medium |
| BUG-054 | Suspected: jobs saved by "Find new jobs" have no company, because the scraper stores it as `company` and `make_job_from_google` reads `company_detail` (`cold_apply/jobs.py`) | cold_apply | — | 2026-12-23 | Reported · Medium |
| BUG-056 | Rates ignore the skill: `RecommendationCreateView` passes a `Skill` object to `recommend` and `ref_rate_recommend`, which compare it with names such as "Tech Support", so every skill gets the general steps (`rates/views.py`, `rates/rate_core/core_utils.py`) | rates | — | 2026-12-24 | Reported · Medium |

## Triaged

| ID | Title | Area | Doc | Updated | Status |
|---|---|---|---|---|---|
| BUG-050 | Opening the onboarding form saves an empty Profile, so abandoned signups show in People with only an email | userprofile | [BUG-050](bugfixes/open/BUG-050-onboarding-empty-profile.md) | 2026-12-11 | Triaged · draft 1, 2026-12-11 |

## Fixing

| ID | Title | Area | Doc | Updated | Status |
|---|---|---|---|---|---|

## Closed

| ID | Title | Area | Doc | Updated | Status |
|---|---|---|---|---|---|
| BUG-001 | Deletes and keyword refresh run on GET links, so they're open to CSRF | cold_apply | [BUG-001](bugfixes/closed/BUG-001-deletes-and-keyword-refresh-run-on.md) | 2026-10-16 | Fixed |
| BUG-002 | Views only require login; any self-signup can use them | rates, releases | [BUG-002](bugfixes/closed/BUG-002-rates-and-releases-views-only-require.md) | 2026-10-16 | Fixed |
| BUG-003 | `handle_onboard_complete` can raise IntegrityError for an existing participant | userprofile | [BUG-003](bugfixes/closed/BUG-003-handle-onboard-complete-can-raise-integrityerror.md) | 2026-10-16 | Fixed |
| BUG-004 | `home_view` returns 500 for a non-staff user with no Participant | cold_apply | [BUG-004](bugfixes/closed/BUG-004-home-view-500-for-non-staff.md) | 2026-10-16 | Fixed |
| BUG-005 | `Profile.service_package` hard-codes `default=1` | userprofile | [BUG-005](bugfixes/closed/BUG-005-profile-service-package-hard-codes-default.md) | 2026-10-16 | Fixed |
| BUG-006 | `manage.py` defaults to prod settings | settings | [BUG-006](bugfixes/closed/BUG-006-manage-py-defaults-to-prod-settings.md) | 2026-10-16 | Fixed |
| BUG-007 | `PRODUCTION` is only defined in `cloud.py` | settings | [BUG-007](bugfixes/closed/BUG-007-production-setting-only-defined-in-cloud.md) | 2026-10-16 | Fixed |
| BUG-008 | `work_task` crashes on a missing task and swallows task errors | background_tasks | [BUG-008](bugfixes/closed/BUG-008-work-task-crashes-on-a-missing.md) | 2026-10-17 | Fixed |
| BUG-009 | `OverviewDeleteView.get_success_url` crashes when no job matches | cold_apply | [BUG-009](bugfixes/closed/BUG-009-overviewdeleteview-get-success-url-can-crash.md) | 2026-10-16 | Fixed |
| BUG-010 | Suspected: `JobUpdateView.get_success_url` with no `?from=` | cold_apply | [BUG-010](bugfixes/closed/BUG-010-suspected-jobupdateview-get-success-url-without.md) | 2026-10-17 | Won't Fix |
| BUG-011 | Dead or broken code: `ConfigureTailoredResumeView`, `create_interaction`, unreachable branches | cold_apply | [BUG-011](bugfixes/closed/BUG-011-dead-or-broken-code-in-cold.md) | 2026-10-16 | Fixed |
| BUG-012 | Two stale test modules never run | tests | [BUG-012](bugfixes/closed/BUG-012-stale-test-modules-never-run.md) | 2026-10-16 | Fixed |
| BUG-013 | `load_dev_data` creates two superusers with the same email | dev data | [BUG-013](bugfixes/closed/BUG-013-load-dev-data-creates-two-superusers.md) | 2026-10-16 | Fixed |
| BUG-014 | `npm install` rewrites `package-lock.json` | frontend | [BUG-014](bugfixes/closed/BUG-014-npm-install-rewrites-package-lock-json.md) | 2026-10-16 | Fixed |
| BUG-016 | Every push to `develop` deploys to stage; needs a `staging` branch | infra | [BUG-016](bugfixes/closed/BUG-016-every-push-to-develop-deploys-to.md) | 2026-10-17 | Fixed |
| BUG-017 | `asgi.py` defaults to `hl_main.settings`, which isn't a valid settings module | settings | [BUG-017](bugfixes/closed/BUG-017-asgi-py-defaults-to-an-invalid.md) | 2026-10-17 | Fixed |
| BUG-018 | Stage deploy fails at `start-sql` when the stopped database takes too long to start | infra | [BUG-018](bugfixes/closed/BUG-018-stage-deploy-fails-at-start-sql.md) | 2026-10-18 | Fixed |
| BUG-019 | Suspected: a request can hit a closed database connection (one 500 on stage sign-up) | settings | [BUG-019](bugfixes/closed/BUG-019-a-request-can-hit-a-closed.md) | 2026-10-23 | Fixed |
| BUG-020 | Suspected: `ColdApplyAccessTest` setup sometimes fails with a value too long for a 50-character column | tests | [BUG-020](bugfixes/closed/BUG-020-flaky-cold-apply-test-data-value.md) | 2026-10-18 | Fixed |
| BUG-021 | Every staff user can open DD214s (veteran status page and Django admin) | userprofile | [BUG-021](bugfixes/closed/BUG-021-every-staff-user-can-open-dd214s.md) | 2026-10-19 | Fixed |
| BUG-022 | Do Not Contact badge is never shown to staff | cold_apply | [BUG-022](bugfixes/closed/BUG-022-do-not-contact-badge-is-never.md) | 2026-10-19 | Fixed |
| BUG-023 | Participant page shows blank phone and email | cold_apply | [BUG-023](bugfixes/closed/BUG-023-participant-page-shows-blank-phone-and.md) | 2026-10-19 | Fixed |
| BUG-024 | Participants with no current step don't appear on the pipeline | cold_apply | [BUG-024](bugfixes/closed/BUG-024-participants-with-no-current-step-dont.md) | 2026-10-19 | Fixed |
| BUG-025 | "Highest Education" is just the first Education row | cold_apply | [BUG-025](bugfixes/closed/BUG-025-highest-education-is-just-the-first.md) | 2026-10-19 | Fixed |
| BUG-026 | Pipeline registration date prints the month where the minutes should be | cold_apply | [BUG-026](bugfixes/closed/BUG-026-pipeline-date-prints-the-month-where.md) | 2026-10-19 | Fixed |
| BUG-027 | Veteran status button is superuser-only but the view allows any staff | cold_apply | [BUG-027](bugfixes/closed/BUG-027-veteran-status-button-is-superuser-only.md) | 2026-10-19 | Fixed |
| BUG-028 | Suspected: Profile admin search raises FieldError (`user`, `nickname`) | userprofile | [BUG-028](bugfixes/closed/BUG-028-profile-admin-search-raises-fielderror.md) | 2026-10-19 | Fixed |
| BUG-029 | Dead or misleading code in the staff pages (`staff.html` navbar, `index.html`, Bootstrap script, URL typo) | cold_apply | [BUG-029](bugfixes/closed/BUG-029-dead-or-misleading-code-in-the.md) | 2026-10-19 | Fixed |
| BUG-030 | Any logged-in user can create companies, titles, positions, concentrations and locations, and list locations | cold_apply | [BUG-030](bugfixes/closed/BUG-030-any-logged-in-user-can-create.md) | 2026-10-23 | Fixed |
| BUG-031 | Suspected: new signups can land in Nurture, because phases and steps share order values | userprofile | [BUG-031](bugfixes/closed/BUG-031-new-signups-can-land-in-the.md) | 2026-10-19 | Fixed |
| BUG-032 | Participant page said "Not a Veteran Veteran (None)" for a veteran with no service branch | cold_apply | [BUG-032](bugfixes/closed/BUG-032-participant-page-says-not-a-veteran.md) | 2026-10-19 | Fixed |
| BUG-033 | `load_dev_data` sometimes crashes: a Faker country name is longer than `rates.Country.name` (50) | cold_apply | [BUG-033](bugfixes/closed/BUG-033-load-dev-data-sometimes-crashes-on.md) | 2026-10-20 | Fixed |
| BUG-034 | Board: a moved card that no longer matches the filters stays until the board refreshes | pipeline | [BUG-034](bugfixes/closed/BUG-034-board-keeps-a-moved-card-that.md) | 2026-10-20 | Fixed |
| BUG-035 | Board card moved into a column of more than 25 could appear twice after "Show more" | pipeline | [BUG-035](bugfixes/closed/BUG-035-board-card-can-appear-twice-after.md) | 2026-10-20 | Fixed |
| BUG-036 | Board: a one-line card's hover preview shows behind its open Move menu | pipeline | [BUG-036](bugfixes/closed/BUG-036-one-line-cards-preview-shows-behind.md) | 2026-10-20 | Fixed |
| BUG-037 | "Completed" and "Withdrawn" did the same thing, and ended enrollments couldn't be changed | pipeline | [BUG-037](bugfixes/closed/BUG-037-completed-and-withdrawn-basically-do-the.md) | 2026-10-21 | Fixed |
| BUG-038 | AI bullet and overview generation called the retired Vertex `text-bison@001` model | cold_apply | [BUG-038](bugfixes/closed/BUG-038-ai-text-generation-uses-a-retired.md) | 2026-10-23 | Fixed |
| BUG-039 | `load_dev_data` sometimes crashes on a duplicate Faker company name (`resume.Organization.name` is unique) | dev data | [BUG-039](bugfixes/closed/BUG-039-load-dev-data-sometimes-crashes-on.md) | 2026-10-21 | Fixed |
| BUG-040 | `/resume/resumes/<pk>` had no login check and always returned a 500 (undefined `overview`) | resume | [BUG-040](bugfixes/closed/BUG-040-resume-index-view-has-no-auth.md) | 2026-10-22 | Fixed |
| BUG-041 | `ConfirmApplicationView` is dead code: no URL, no template, no auth | cold_apply | [BUG-041](bugfixes/closed/BUG-041-confirmapplicationview-is-dead-code.md) | 2026-10-22 | Fixed |
| BUG-042 | Release-notes links show to all staff, but plain staff get a 403 | staff UI | [BUG-042](bugfixes/closed/BUG-042-release-notes-links-show-to-staff.md) | 2026-10-22 | Fixed |
| BUG-043 | NLTK tokenizer/tagger code needs data the image doesn't include (only `stopwords` is baked in) | cold_apply | [BUG-043](bugfixes/closed/BUG-043-nltk-tokenizer-tagger-code-needs-data.md) | 2026-10-23 | Fixed |
| BUG-044 | Changing resume overview returns error 500 | cold_apply | [BUG-044](bugfixes/closed/BUG-044-changing-resume-overview-returns-error-500.md) | 2026-10-23 | Fixed |
| BUG-045 | Changing bullet points in resume preview returns error 500 | cold_apply | [BUG-045](bugfixes/closed/BUG-045-changing-bullet-points-in-resume-preview.md) | 2026-10-23 | Fixed |
| BUG-046 | Delete bullet on resume preview does nothing | cold_apply | [BUG-046](bugfixes/closed/BUG-046-delete-bullet-on-resume-preview-does.md) | 2026-10-23 | Fixed |
| BUG-047 | "Back to configuration" button on resume preview does nothing | cold_apply | [BUG-047](bugfixes/closed/BUG-047-back-to-configuration-button-on-resume.md) | 2026-10-23 | Fixed |
| BUG-048 | "Generate PDF" button on resume preview does nothing | cold_apply | [BUG-048](bugfixes/closed/BUG-048-generate-pdf-button-on-resume-preview.md) | 2026-10-23 | Fixed |
| BUG-049 | Some generated bullets and rewrites are cut off, because Gemini's thinking uses up the 1024-token output limit | cold_apply | [BUG-049](bugfixes/closed/BUG-049-geminis-thinking-cuts-off-generated-resume.md) | 2026-10-23 | Fixed |
| BUG-051 | NLTK cold-start hang on stage (formerly hotfix-01) | cold_apply, infra | [BUG-051](bugfixes/closed/BUG-051-nltk-cold-start-hang-on-stage.md) | 2026-10-23 | Fixed |
| BUG-052 | Boot camp tests fail once their fake-clock logins expire | tests | [BUG-052](bugfixes/closed/BUG-052-expired-test-logins.md) | 2026-12-23 | Fixed |
| BUG-055 | Five tests fail depending on the clock or the machine's speed | tests | [BUG-055](bugfixes/closed/BUG-055-clock-dependent-tests.md) | 2026-12-23 | Fixed |
