# DES-014: Bring hl_main into line with AGENTS.md

- **Status:** Done · agreed 2026-12-11
- **Area:** Process, Infrastructure (whole site)
- **Created:** 2026-12-10
- **Updated:** 2026-12-11
- **Related:** PR #72 (`AGENTS.md`); hl_vae's `docs/` system; DES-013 (image slimming, dev requirements); formerly IDEA-014; branch `design/IDEA-014-agents-compliance`
- **Commit:** 3259675 (PR #84, C5; C1–C4 in PRs #76, #77, #79 and #82)
- **Release:** not yet released; the release after 4.1.0

This doc is laid out like hl_vae's design template. Jeff agreed it on 2026-12-11, and C1 moved it to `docs/active/` as DES-014 (formerly IDEA-014).

## Summary

`AGENTS.md` came from hl_vae, and hl_main doesn't follow several of its rules yet. This plan closes every gap: it fills in `AGENTS.md` for hl_main, moves the docs system to hl_vae's, fixes all lint errors and adds lint to CI, routes configuration through `env`, fixes the test layout and ignored files, removes design references from code, converts all docstrings to Google style, and cleans up a stale branch and the old GCP stack.

## Motivation / Problem

An audit of `develop` at 6c81c86 (2026-12-10) found these gaps:

- **`AGENTS.md` is partly a template.** Project, the path table and Commands are empty, and the env rule names `{PROJECT}/settings/base.py`.
- **Lint fails.** `ruff check` reports 393 errors, and CI doesn't run it.
- **Configuration is read outside `env`.** `settings/dev.py`, `settings/stage.py`, `hl_main/cloudrun.py` and `hlagents/models.py` read `os.environ` directly.
- **Tests are missed.** The 26 tests in `resume/tests/resume_models_test.py` never run, because the runner only finds `test*.py`. `rates` keeps its tests in `tests.py`, not a `tests/` package.
- **Ignored files are incomplete.** `.gitignore` misses `.env.*`, `*.sqlite3` and `staticfiles/`. There's no `.env.example`, and 5 collectstatic files under `main_static/` are tracked.
- **Code references designs.** 76 lines in code, templates, migrations and config cite backlog or buglog IDs (`IDEA-011`, `BUG-030`). Four config comments cite design docs (`pyproject.toml`, `ci.yml`, `cloudbuild.yaml`, prod `main.tf`).
- **The docs system differs from hl_vae's.** hl_main uses `IDEA-` IDs, `designs/planned|in-progress|completed/`, `bug-log.md`, and long inline entries. Approval isn't recorded consistently, and there are no templates. Two entries have drifted: DES-012's doc is in `in-progress/` but the entry says Planned, and DES-008 still says "pending merge".
- **Docstrings aren't Google style.** With ruff's `D` rules (Google convention) and the missing-docstring rules left out, about 730 existing docstrings fail. Most fail on the blank line after the summary, the closing quotes, or the final full stop.
- **Leftovers.** `origin/stage` was created by mistake, and Terraform deploys from `staging`. `cloudbuild.yaml` deploys to the old hl-main-dev stack, which is gone.

**Already compliant:** `ruff format`, the agent identity (`janton42-claude` in `gh` and `git config`), deploy branches (`staging` → stage, `main` → prod), the migrations check in CI, and `tests/` packages in every app except `rates`.

If we don't do this, agents follow rules the repo contradicts. Lint errors keep piling up, and the docs workflow differs from hl_vae's for no reason.

## Goals and Non-goals

**Goals**

- Every MUST in `AGENTS.md` holds on `develop`, and CI checks what a tool can check (format, lint, migrations, tests).
- `AGENTS.md` describes hl_main, including its project-specific exceptions.
- hl_main's `docs/` follows hl_vae's system: IDs, phases, folders, file names, templates and index format.
- All existing docstrings are Google style, and ruff enforces it.

**Non-goals**

- Moving to `uv` or `pytest`. `AGENTS.md` doesn't require either. hl_main keeps `requirements.txt`, Docker Compose and `manage.py test`.
- Moving pytest, factory-boy and requests_mock out of the prod image. That belongs to DES-013's image work. This plan only adds ruff, and only to the dev image.
- Writing docstrings where none exist. `AGENTS.md` requires Google style, not a docstring on every function, and the missing-docstring rules would flag about 2,700 items.
- Renaming existing branches.

## Proposed Design

### 1. `AGENTS.md` for hl_main

- **Project:** Hired Labs site and staff tools; Django on Cloud Run, Postgres everywhere, Docker Compose locally. Path table: `hl_main/`, `hl_main/settings/`, each app (`userprofile`, `cold_apply`, `pipeline`, `bootcamp`, `hlagents`, `background_tasks`, `resume`, `rates`, `releases`), `templates/`, `static/`, `frontend/`, `infra/`, `docs/`.
- **Project-specific exceptions** to the env rule, listed under Project:
  - `manage.py`, `hl_main/wsgi.py` and `hl_main/asgi.py` call `os.environ.setdefault("DJANGO_SETTINGS_MODULE", ...)`, because it runs before settings exist.
  - Tests may patch `os.environ` or set `DJANGO_ALLOW_ASYNC_UNSAFE` (Playwright).
- **Env rule:** `{PROJECT}/settings/base.py` becomes `hl_main/settings/base.py`.
- **Commands:** build, up, migrate and `loaddata dev_seed` from `README.md`, `docker compose down` for teardown, and the pre-push line CI runs:

  ```bash
  docker compose run --rm django sh -c "ruff format . && ruff check --fix . && python manage.py check --fail-level WARNING && python manage.py makemigrations --check --dry-run && python manage.py test --noinput"
  ```

### 2. Docs system: conform to hl_vae

| hl_main today | After |
|---|---|
| `IDEA-NNN` | `DES-NNN`, same number. Each doc's Related line says "formerly IDEA-NNN", so commit messages and branch names stay traceable. Next free ID: DES-018 (C1 gave DES-015–017 to the three done designs that had no ID) |
| `docs/designed/`, `in-progress/`, `completed/` | `docs/designed/`, `docs/active/`, `docs/archive/` |
| `docs/reference/` | `docs/reference/` (hl_vae has no equivalent; source material for designs) |
| `docs/buglog.md` | `docs/buglog.md` |
| `docs/bug-fixes/{planned,in-progress}/`, `completed/` | `docs/bugfixes/open/`, `docs/bugfixes/closed/` |
| File names like `dark-mode.md` | `<ID>-<kebab-slug>.md`, e.g. `DES-010-dark-mode.md` |
| Status values Idea · Planned · In progress · Done · Dropped | hl_vae phases: Idea · Designed · In Progress · Done · Dropped. Bugs: Reported · Triaged · Fixing · Closed |
| Long per-item entries under each index | hl_vae's tables only (ID, Title, Area, Doc, Updated, Status). Each entry's What, Notes, Commit and Release move into its doc |
| No templates | `docs/templates/design-template.md` and `bugfix-template.md`, copied from hl_vae |

**Approval and done markers.** hl_vae's `Status:` header line also records approval, because `AGENTS.md` asks for `agreed <date>` in the doc and in its entry. Drafts read `- **Status:** Designed · draft N, <date>`, and approved docs read `- **Status:** Designed · agreed <date>`. The entry's row shows the same marker. Done docs add `- **Commit:**` and `- **Release:**` lines.

**Existing docs.** Each one gets hl_vae's header block (Status, Area, Created, Updated, Related, plus Commit and Release when done). Its body isn't rewritten into the template's sections. Approval is backfilled as follows:
- Docs with a known agreement commit say `agreed (see <commit>)`.
- Any other agreed doc says `agreed <date> (recorded in DES-014)`, with the agreement date the doc itself gives, or 2026-12-11 (the date C1 records it) when it gives none.

**Bugs.** All 48 buglog entries (BUG-001 to BUG-049; BUG-015 was never used) are fixed or won't-fix. BUG-050, logged on 2026-12-11, is open and moves to `bugfixes/open/`. A script turns each entry into `docs/bugfixes/closed/BUG-NNN-<slug>.md`, with the template header filled from the entry and the entry's text kept verbatim under the template's headings. `hotfix-01.md` becomes BUG-051 (closed, NLTK cold-start hang on stage), and BUG-043 links to it.

**Drift.** DES-012 becomes In Progress in `active/`, and DES-008's Tavily line shows its merge. The "How this works" text in both indexes copies hl_vae's, plus `AGENTS.md`'s approval rule.

### 3. Lint

- Keep the current rule set (`E W F I B UP DJ SIM`) and fix all 393 errors:
  1. `ruff check --fix`, safe fixes only, as one commit with no hand edits.
  2. The rest by hand, one commit per rule group. F821 (undefined name) and F811 (redefined) go first and get a test or a buglog entry if they turn out to be real bugs.
- **DJ001 (15 nullable string fields):** migrate them. Each field gets a data migration that sets `NULL` to `""`, then `AlterField` to `blank=True, default=""`. Code that checks for both is simplified (`userprofile/intake.py:80-81` excludes `applies_to=""` and `applies_to__isnull=True`; after this only the first is needed). No field gives a reason to keep `NULL`. None is unique, and null and blank mean the same thing in each.

  | Fields | Model |
  |---|---|
  | `status_reason`, `application_link` | `cold_apply/models.py` |
  | `Step.applies_to` | `pipeline/models.py` |
  | `hdi`, `zone` | `rates/models.py` |
  | 10 profile and military-service fields | `userprofile/models.py` |

- **CI:** add a `Lint` step (`ruff check .`) after `Format`, and remove the "not yet enforced" comments.
- **Test output:** a passing `manage.py test` run prints only its dots and summary.
  - Tests that trigger an expected error or warning log wrap the call in `assertLogs(<logger>, <level>)`. That keeps the traceback out of the output and checks that the error is logged. Affected: the boot camp mail failures (`bootcamp/tests/test_partners.py`, `test_schedule.py`), the hlagents provider and tool failures (`hlagents/tests/`), the volunteer invite failure (`userprofile/tests/test_volunteers.py`), the keyword analyzer fallback (`cold_apply`), and pypdf's `EOF marker not found` from a placeholder PDF.
  - `cold_apply/static/scripts/keyword_analyzer/keyword_analyzer.py` prints `Keyword analysis completed successfully` in app code. It becomes a `logger.debug` call.
  - `JobFactory.posted_at` (`cold_apply/tests/factories.py`) uses `Faker("date_time_this_year")` with no timezone, so every save warns about a naive datetime. It gets `tzinfo=timezone.utc`.

### 4. ruff in the dev image (decided)

- New `requirements-dev.txt` containing `-r requirements.txt` and `ruff==0.17.4`.
- The Dockerfile installs it only when `DJANGO_SETTINGS_MODULE` is `hl_main.settings.dev`, so stage and prod images don't get ruff.
- CI installs `requirements-dev.txt` instead of a separate `pip install ruff`, so the version lives in one place.

### 5. Configuration through `env`

| Where | Fix |
|---|---|
| `hl_main/settings/dev.py:4,5,25` (`GCP_PROJECT_ID`, `VA_API_KEY`, `POSTGRES_HOST`) | `env(...)` with the same defaults |
| `hl_main/settings/stage.py:5` (`os.environ.setdefault("SITE_ID", "2")`) | `SITE_ID = 2` after `from .cloud import *`. Same effect: the setdefault already beat any `SITE_ID` in the secret |
| `hl_main/cloudrun.py:35` (`K_SERVICE`) | `deterministic_host(service, region)`. `cloud.py` passes `env("K_SERVICE", default=None)`. Update `hl_main/tests/test_cloudrun.py` |
| `hlagents/models.py:58` (`Provider.api_key`) | Settings build `HLAGENTS_PROVIDER_KEYS = {name: env(name, default="") for name in HLAGENTS_PROVIDER_SECRETS}` in `base.py`, and again in `cloud.py` after the Secret Manager blob loads. `api_key` reads the dict |
| `hl_main/settings/base.py:18-26` | Delete the commented-out secret loader |

### 6. Tests, ignored files, design references

- **Tests:**
  - `git mv rates/tests.py rates/tests/test_rates.py`, with an `__init__.py`.
  - Rename `resume/tests/resume_models_test.py` to `test_models.py`. Tests that fail are fixed or deleted in the same commit, and real bugs go in the buglog.
- **`.gitignore`:**
  - `.env` and `.env.*` with `!.env.example`.
  - `*.sqlite3` and `*.sqlite3-journal`.
  - `staticfiles/`.
- **Static files:** `git rm --cached` the 5 `main_static/` files. CI and the Dockerfile run `collectstatic`.
- **`.env.example`:** add it, listing every variable `base.py` and `dev.py` read, with dummy values. `README.md` §1.1 points at it.
- **Design references in code:** remove the 76 backlog and buglog ID mentions from code, templates, migrations and config. Rewrite each comment so it says what the code does without the ID. Clean up the four config comments too. `cloudbuild.yaml` is deleted (§8).

### 7. Docstrings

- Turn every existing docstring into a Google-style one-line summary, with Args and Returns only where they aren't obvious, as `AGENTS.md` asks.
- Enable ruff's `D` rules with `[tool.ruff.lint.pydocstyle] convention = "google"`, ignoring D100–D107 (missing docstrings), so CI enforces the style from then on.
- This is its own stage and its own PR.

### 8. Branch and GCP cleanup

- **Stale branch:** delete `origin/stage`.
- **Old stack:**
  - Delete `cloudbuild.yaml`. Its header says it only deploys to the old hl-main-dev stack, which is gone.
  - Inventory anything left of that stack in GCP (the hl-main-dev stack: Cloud Run services, Artifact Registry images, Cloud SQL, secrets, service accounts, buckets, Cloud Build triggers) and list it in this doc.
  - Jeff confirms the list, and then it's deleted.
  - Nothing in `infra/terraform` refers to it, so no Terraform changes.
- **Branch protection (confirmed 2026-12-11):** hl_main's rulesets were imported from hl_vae's export, so the two match. `checks` (the `CI / checks` job) is a required status check on `develop`, `main` and `staging`, and `develop` and `main` also require a PR. The new `Lint` step is part of that job, so the required check doesn't change.

## Alternatives Considered

| Option | Pros | Cons | Why not |
|---|---|---|---|
| Keep hl_main's IDEA-/folder scheme | No renames, no broken links | Two systems across projects | Jeff: conform to hl_vae |
| Narrow the lint rule set | Green CI sooner | Hides real issues (F821) | Jeff: fix all 393 |
| Ignore DJ001 | No migrations | Keeps two "empty" values per field | No compelling reason to keep `NULL` |
| ruff in `requirements.txt` | Simplest | 24 MB in every prod image | Jeff chose a dev-only file |
| Google-style docstrings for new code only | Small diff | Mixed styles stay forever | Jeff: update all, in its own PR |
| Require a docstring everywhere (D100–D107) | Complete | ~2,700 new docstrings, most of them noise | `AGENTS.md` asks for style, not coverage |

## Implementation Plan

Each stage gets its own branch from `develop` and its own PR. Branches after C1 use `DES-014`.

- [x] **C1 Docs system** (`docs/DES-014-docs-system`): §1 (`AGENTS.md`, with the pre-push line once C4 lands), §2 (renames, IDs, templates, indexes, bug docs, status markers, drift). Docs only.
- [x] **C2 Hygiene** (`chore/DES-014-repo-hygiene`): §6 ignored files, `.env.example`, `main_static/`, design references; delete `cloudbuild.yaml`. Check that the image builds and serves static files.
- [x] **C3 Settings and tests** (`chore/DES-014-settings-and-tests`): §5 and §6 tests. Deploy to stage and smoke-test before prod.
- [x] **C4 Lint** (`chore/DES-014-lint`): §3 (including test output) and §4, including the DJ001 migrations. Deploy to stage, check the migrations on a copy of prod data, and update open branches from `develop` after it merges.
- [x] **C5 Docstrings** (`chore/DES-014-docstrings`): §7. After C4, so the two big cleanups don't conflict.
- [x] **C6 Cleanup:**
  - Delete `origin/stage`.
  - Make the GCP inventory, and delete the old stack's resources once Jeff confirms the list.

C1 and C2 are independent. C3 goes before C4 because C4 touches the most files.

## Testing / Verification

- `ruff format --check .` and `ruff check .` pass, including `D` after C5, and CI runs both.
- `manage.py test` passes, and the test count goes up by the resume model tests.
- After C4, a passing `manage.py test` run shows no tracebacks, log lines or warnings, only dots and the summary.
- `grep -rnE "os\.environ|os\.getenv" --include=*.py .` (excluding `venv`) finds only the §1 exceptions.
- `grep -rnE "(IDEA|DES|BUG)-[0-9]{3}|docs/|TARGET_DESIGN"` over code, templates and config finds nothing.
- `git ls-files | grep -E '^\.env|sqlite3|staticfiles/|main_static/'` lists only `.env.example`.
- The DJ001 migrations run on a copy of prod data, leave no `NULL`s, and the people table, intake and rates pages behave as before.
- Stage smoke test after C3 and again after C4:
  - the site loads and login works;
  - Cloud Run hosts resolve;
  - an agent on `/agents/` gets its provider key;
  - rates pages work.
- `docs/`: every doc sits in its phase folder with an `<ID>-<slug>.md` name and a header Status line. Every index row links to an existing file, and no link points to an old path (`grep -rn "designs/\|bug-log\|bug-fixes" docs`).

## Open Questions

None.

## Changelog

- 2026-12-10 — Created (draft 1).
- 2026-12-10 — Draft 2, with Jeff's answers:
  - Conform the docs to hl_vae.
  - Fix all 393 lint errors.
  - List the env exceptions under Project.
  - Install ruff from a dev-only requirements file.
  - Update all docstrings in their own PR.
  - Delete `origin/stage`, `cloudbuild.yaml` and what's left of the old stack.
  - Migrate the DJ001 fields.
  - Backfill approval from commits or as of this update.
- 2026-12-11 — Jeff confirmed branch protection matches hl_vae (rulesets imported from hl_vae's export); checked `checks` is required on `develop`, `main` and `staging`.
- 2026-12-11 — Jeff agreed the doc in chat (draft 2 as it stood). C1 moved it to `active/` as DES-014 (In Progress).
- 2026-12-11 — C1 built on `docs/DES-014-docs-system`:
  - hotfix-01 became BUG-051, because BUG-050 was already taken.
  - The three done designs with no ID got DES-015 (signup and login), DES-016 (Cold Apply staff redesign) and DES-017 (HL Agents).
  - DES-012 (boot camp automation) was In Progress but still marked draft 2. Jeff agreed it on 2026-12-11.
  - Bug docs keep the old entry's text under Symptoms (Problem), Root Cause (Where), Fix and Verification. Each one's original status line is quoted in its Changelog.
  - `AGENTS.md`'s pre-push line leaves out the ruff commands until C4 puts ruff in the dev image.
- 2026-12-11 — C2 built on `chore/DES-014-repo-hygiene` (PR #77):
  - Untracking `main_static/` showed that tests need the static files manifest, because they run with DEBUG off. CI now runs `collectstatic` before the tests, and the pre-push line in `AGENTS.md` and README does too.
  - Three ID mentions stay in migration data (an `Activity` note and two Nurture descriptions in `pipeline/0002`), because they're stored in prod rows. The C2 verification grep finds only these.
- 2026-12-11 — At Jeff's request, C4 also cleans up test output: tests capture expected error logs with `assertLogs`, the keyword analyzer's `print` becomes a log call, and `JobFactory.posted_at` gets a timezone. The grpcio upgrade that `google-auth` warns about is its own item, DES-018.
- 2026-12-11 — C3 built on `chore/DES-014-settings-and-tests` (PR #79, merged as a255694). Jeff deployed it to stage, and the smoke test passed:
  - `dev.py` reads its settings through `env`. `stage.py` sets `SITE_ID = 2` itself. `deterministic_host` takes the service name. hlagents provider keys come from a new `HLAGENTS_PROVIDER_KEYS` setting, which `cloud.py` rebuilds after loading the secret.
  - The resume model tests had never run (wrong file name, no `__init__.py`), and 13 of 20 failed against today's models. None was a real bug. They were rewritten as 7 `__str__` tests.
  - New tests load the cloud and stage settings with Secret Manager mocked. The suite went from 875 to 886 tests.
  - Branch rules reject a push to `staging` while the commit's `checks` run is still going. Wait for develop's CI to finish after a merge.
- 2026-12-11 — C4 built on `chore/DES-014-lint` (PR #82, merged as 33fd543). Jeff deployed it to stage, and it passed:
  - ruff targets Python 3.10, because the Docker image runs 3.10. A 3.11-only autofix (`datetime.UTC`) was reverted.
  - Each app's DJ001 change is two migrations, a data migration and then the `AlterField`, because Postgres refuses to alter a table with pending trigger events in the same transaction. `pipeline_step.applies_to` also keeps a database default of `''`, because older migrations insert steps without that column.
  - Dead code went: `cold_apply/static/scripts/resume_writer/file_writer.py` (unused, needs the uninstalled `fpdf`) and the django-q leftover `q_get_jobs_for_participant`. The `va_api_test` command crashed on start; it's fixed and has a test.
  - The 0025 migration test was removed, since it sets a field to `NULL` the schema no longer allows. A commitment-form test that compared timestamped tokens was flaky; it now reads the token from the email link. The suite stays at 886 tests.
  - Test output is dots and the summary, except google-auth's grpcio warning (DES-018).
- 2026-12-11 — C5 built on `chore/DES-014-docstrings` (PR #84, merged as 3259675):
  - 446 docstrings in 137 files became Google-style one-line summaries, with Args, Returns, Raises or Example only where needed. Module docstrings keep a short second paragraph where it explains how the module works.
  - ruff's `D` rules run with the Google convention. D100–D107 are ignored, so docstrings stay optional, and so is D417, because Args lists only the arguments that need explaining.
  - Two docstrings' references to a signup design step were removed.
- 2026-12-11 — C6 done:
  - `origin/stage` had already been deleted on GitHub; only stale local refs were left. All its commits were in `develop`, `staging` or `main`.
  - GCP inventory: nothing left. The `hl-main-dev` project isn't listed (not even pending deletion), its buckets (`hl-main-dev-media`, `hl-main-dev-fallback-20261013`) don't exist, and hiredlabs.org no longer points at the old load balancer (34.95.124.115). So there was nothing to delete.
- 2026-12-11 — Done. Moved to `archive/`. The release is set when `develop` next ships to prod.
