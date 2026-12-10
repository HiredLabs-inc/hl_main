# Bring hl_main into line with AGENTS.md (IDEA-014)

Branch `design/IDEA-014-agents-compliance` (from `develop`). Implementation not started.

> **Status:** draft 1, 2026-12-10. Nothing here is agreed. §5 has the proposals that need Jeff's agreement, and §7 has the open items.

## 1. Context
`AGENTS.md` (PR #72) was written from hl_vae's agent directives. Several of its rules describe how hl_vae already works, and hl_main doesn't follow them yet. Some of the file is still a template: the Project section, the path table and Commands are empty, and the settings rule names `{PROJECT}/settings/base.py`.

This doc lists each gap found in an audit of `develop` at 6c81c86 (2026-12-10) and proposes how to close it. It doesn't change `AGENTS.md`'s rules, except where §5 proposes a project-specific exception, which `AGENTS.md` allows under Project.

**Already compliant:**
- **Formatting:** `ruff format --check .` passes (327 files), and CI runs it. The ruff config in `pyproject.toml` has line length 88.
- **Identity:** `gh auth status` and `git config` both show `janton42-claude`.
- **Branches and deploys:** `develop`, `staging` and `main` exist. Terraform deploys stage on pushes to `staging` and prod on pushes to `main` (`infra/terraform/envs/*/main.tf`, `deploy_branch`).
- **Migrations:** CI runs `makemigrations --check --dry-run`.
- **No doc paths in Python, HTML or JS:** `chore/strip-doc-refs-from-code` removed them.
- **Commit and release recorded on done items:** the backlog already does this.
- **Tests in `tests/` packages:** true for every app except `rates` (§3.4).

## 2. Goals
- Every MUST in `AGENTS.md` holds on `develop`, and CI checks the ones a tool can check (format, lint, migrations, tests).
- `AGENTS.md` describes hl_main, not a template: what the project is, where things live, and the commands to run.
- The docs system follows `AGENTS.md`: `docs/backlog.md` and `docs/buglog.md`, status folders, and an `agreed <date>` marker on approved docs.

**Not goals:**
- Moving to `uv` or `pytest`. hl_vae uses both, but `AGENTS.md` doesn't require either. hl_main keeps `requirements.txt`, Docker Compose and `manage.py test`.
- Renumbering backlog or buglog items to hl_vae's `DES-` IDs (§5.2, P1).
- Rewriting every existing docstring to Google style (§5.2, P5).

## 3. Gaps and fixes

### 3.1 `AGENTS.md` placeholders
| Gap | Fix |
|---|---|
| Project says "Short project description", and the path table is empty | Describe hl_main (Hired Labs site and staff tools; Django on Cloud Run with Postgres; Docker Compose locally) and list `hl_main/`, `hl_main/settings/`, each app (`userprofile`, `cold_apply`, `pipeline`, `bootcamp`, `hlagents`, `background_tasks`, `resume`, `rates`, `releases`), `templates/`, `static/`, `frontend/`, `infra/`, `docs/` |
| Commands is empty | Add the Docker Compose commands from `README.md` (build, up, migrate, `loaddata dev_seed`), the pre-push check line CI runs (§3.6), and `docker compose down` for teardown |
| The env rule names `{PROJECT}/settings/base.py` | Replace with `hl_main/settings/base.py`, and list the exceptions §3.3 keeps |

### 3.2 Lint: `ruff check` fails
`AGENTS.md` says code MUST pass `ruff check`. On `develop` it reports **393 errors** (116 fixable with `--fix`). CI doesn't run it, and `pyproject.toml` and `.github/workflows/ci.yml` both say it's "not yet enforced".

Largest groups: E501 line too long (165), F401 unused import (53), I001 unsorted imports (46), W291 trailing whitespace (27), DJ012 model member order (17), DJ001 nullable string field (15), UP006 (13). Smaller groups include **F821 undefined name (2)** and **F811 redefined (2)**, which may be real bugs and are checked one by one.

Fix:
1. Run `ruff check --fix` (safe fixes only), one commit, no hand edits.
2. Fix the rest by hand, one commit per rule group so review stays readable. DJ001 (`null=True` on a string field) changes models and needs migrations, so it goes in its own commit with its migrations, or gets a per-file ignore if changing the column isn't worth it (§7).
3. Add a `Lint` step (`ruff check .`) to CI next to `Format`, and remove the "not yet enforced" comments.

### 3.3 Configuration read outside `env`
App code MUST read `django.conf.settings`, and settings modules read the environment only through `env`.

| Where | What it does | Fix |
|---|---|---|
| `hl_main/settings/dev.py:4,5,25` | `os.environ.get` for `GCP_PROJECT_ID`, `VA_API_KEY`, `POSTGRES_HOST` | Use `env(...)` with the same defaults |
| `hl_main/settings/stage.py:5` | `os.environ.setdefault("SITE_ID", "2")` before importing `cloud` | Set `SITE_ID = 2` after `from .cloud import *`. Check that nothing in `cloud.py` uses `SITE_ID` first |
| `hl_main/cloudrun.py:35` | `deterministic_host` reads `K_SERVICE` itself | Take the service name as an argument; `cloud.py` passes `env("K_SERVICE", default=None)`. Update `hl_main/tests/test_cloudrun.py` |
| `hlagents/models.py:58` | `Provider.api_key` reads `os.environ[self.secret_env]` | Settings build `HLAGENTS_PROVIDER_KEYS = {name: env(name, default="") for name in HLAGENTS_PROVIDER_SECRETS}`, and `api_key` reads that dict. It has to be built in `cloud.py` too, after the Secret Manager blob is loaded |
| `hl_main/settings/base.py:18-26` | Commented-out `os.environ` and secret loader lines | Delete |

**Kept as exceptions**, listed under Project in `AGENTS.md` (§5.2, P3):
- `manage.py`, `hl_main/wsgi.py`, `hl_main/asgi.py`: `os.environ.setdefault("DJANGO_SETTINGS_MODULE", ...)`, which runs before settings exist.
- Tests that patch `os.environ` or set `DJANGO_ALLOW_ASYNC_UNSAFE` for Playwright. That's test setup, not configuration.

### 3.4 Test layout
| Gap | Fix |
|---|---|
| `rates/tests.py` is a module, not a `tests/` package | `git mv` it to `rates/tests/test_rates.py` and add `__init__.py` |
| `resume/tests/resume_models_test.py` has 26 tests, but `manage.py test` only finds `test*.py`, so they never run | Rename to `test_models.py` and run it. If tests fail, fix them or delete stale ones in the same commit, and log any real bug in the buglog |

`cold_apply/tests/factories.py`, `userprofile/tests/factories.py`, `hlagents/tests/fakes.py` and `pipeline/tests/old_pipeline.py` are test helpers, which the rule allows.

### 3.5 Files that MUST NOT be committed
| Gap | Fix |
|---|---|
| `.gitignore` lists `.env`, `.env.dev` and `.env.local`, not `.env.*` | Use `.env` and `.env.*`, plus `!.env.example` |
| No `.env.example`. `README.md` §1.1 has the variables inline | Add `.env.example` with every variable `dev.py` and `base.py` read, using dummy values, and point the README at it |
| `.gitignore` has `db.sqlite3`, not `*.sqlite3` | Use `*.sqlite3` and `*.sqlite3-journal` |
| `staticfiles/` isn't ignored, and 5 files under `main_static/` (collectstatic output) are tracked though `main_static/` is ignored | Add `staticfiles/`. `git rm --cached` the `main_static/` files once a build shows nothing reads them from the repo (CI and the Dockerfile run `collectstatic`) |
| GCP credentials | Already ignored (`creds/`, `gcloud`, `*-credentials.json`, `application_default_credentials.json`). No change |

### 3.6 CI and the pre-push check
`AGENTS.md`'s Commands should give one line that runs what CI runs. With §3.2 done:

```bash
docker compose run --rm django sh -c "ruff format . && ruff check --fix . && python manage.py check --fail-level WARNING && python manage.py makemigrations --check --dry-run && python manage.py test --noinput"
```

`ruff` isn't in `requirements.txt`. CI installs `ruff==0.17.4` separately. Add it to the dev image, pinned to the same version, so this line works in the container. Keep it out of the prod image (§5.2, P4).

### 3.7 Comments that reference design docs
`AGENTS.md` forbids comments that reference designs or design documents. The code is clean, but four config files aren't:
- `pyproject.toml:21` and `.github/workflows/ci.yml:5`: "the lint cleanup work effort". Removed by §3.2.
- `cloudbuild.yaml:3`: "infra/TARGET_DESIGN.md step 7". Reword to say what to do ("delete after the old hl-main-dev stack is decommissioned"), or delete the file if the old stack is gone (§7).
- `infra/terraform/envs/prod/main.tf:56`: "(docs/runbook)". Drop the reference.

### 3.8 Docs system
`AGENTS.md` names `docs/backlog.md` and `docs/buglog.md`, status folders that match each item's status, and approval by an `agreed <date>` marker in the doc and in its entry.

| Gap | Fix |
|---|---|
| The buglog is `docs/bug-log.md` | `git mv` it to `docs/buglog.md` and update links (`docs/backlog.md`, any design doc) |
| Approval isn't recorded consistently. Each doc writes its own status line ("design agreed with Jeff on 2026-10-19", "drafted 2026-10-29, not agreed") | Every design and bugfix doc gets one status line in a fixed form: `> **Status:** draft <n>, <date>`, or `> **Status:** agreed <date>`, followed by progress. The backlog or buglog entry repeats `agreed <date>`. Backfill the existing docs from their history (§7) |
| No templates | Add `docs/templates/design-template.md` and `bugfix-template.md`, based on hl_vae's but with hl_main's sections (Context, Goals, Design, Stages, Decisions, Verification, Open items) and the status line above |
| The "How to use it" text in both logs doesn't describe the approval rules or branch names | Reword it to match `AGENTS.md`: drafts can be merged without approval, approval is `agreed <date>`, and branches are `<type>/<ID>-<slug>` |
| Status drift: `bootcamp-automation.md` is in `designs/in-progress/` but IDEA-012 says Planned. IDEA-008 still says "Tavily removal pending merge" | Fix both entries. `git mv` docs whose folder doesn't match their status |

### 3.9 Branch names and repo settings
- **Branch names.** Existing branches use lowercase IDs and `docs/` for design work (`docs/idea-013-modular-architecture-design`). New branches follow `AGENTS.md`: `design/IDEA-014-...`, `feature/IDEA-012-...`, `bugfix/BUG-049-...`. Existing branches keep their names.
- **Stale `origin/stage` branch.** Last commit 2026-12-08, "enabled triggers in stage". Terraform deploys from `staging`, so `stage` looks unused. Jeff deletes it if so (§7).
- **Branch protection.** The agent account gets 404 on `branches/{develop,main}/protection`, so this audit couldn't confirm that `CI / checks` is required on `develop`, `staging` and `main`, as `ci.yml`'s header says. Jeff checks, and adds the new `Lint` step to the required check if it becomes a separate job.

## 4. Stages (one branch per stage, from `develop`)
| Stage | Branch | Contents | Risk |
|---|---|---|---|
| C1 | `docs/IDEA-014-docs-system` | §3.1 (`AGENTS.md` fill-in, without the Lint command until C4), §3.8 (rename, templates, status lines, drift) | Docs only |
| C2 | `chore/IDEA-014-repo-hygiene` | §3.5 (`.gitignore`, `.env.example`, untrack `main_static/`), §3.7 (config comments) | Low. Check the image still builds and serves static files |
| C3 | `chore/IDEA-014-settings-and-tests` | §3.3 (env reads), §3.4 (test layout) | Medium: settings load on every environment, and 26 tests run for the first time. Deploy to stage and smoke-test before prod |
| C4 | `chore/IDEA-014-lint` | §3.2 (lint fixes, CI step), §3.6 (ruff in the dev image, pre-push line in `AGENTS.md`) | Medium: many small edits across apps. Rebase other open branches after it merges |
| C5 | none (Jeff) | §3.9: delete `stage`, confirm branch protection | None |

C1 and C2 are independent. C4 goes last because it touches the most files and would conflict with the others. Any open feature branch rebases onto `develop` after C4.

## 5. Decisions

### 5.1 Decided by Jeff
None yet.

### 5.2 Proposed (need agreement)
- **P1. Keep hl_main's IDs and folder names.** Keep `IDEA-`/`BUG-` IDs and `planned/`, `in-progress/`, `completed/` folders rather than switching to hl_vae's `DES-` IDs and `designed/`, `active/`, `archive/`. `AGENTS.md` only asks for status folders and the ID in branch names. Renumbering would break the IDs in 48 bug entries, 13 backlog items and their commit history. The `DES-012` examples in `AGENTS.md` stay as they are, since they're examples.
- **P2. Fix lint fully rather than narrowing the rule set.** Keep the current `select` list and fix the 393 errors, rather than dropping rules like `E501` or `DJ` to get to green.
- **P3. Exceptions to the env rule:** `DJANGO_SETTINGS_MODULE` defaults in entry points, and environment patching in tests (§3.3). Everything else moves to `env`.
- **P4. ruff in the dev image only**, pinned to CI's version, through a dev requirements file or a `django` build stage, not in `requirements.txt`.
- **P5. Google-style docstrings for new and changed code only.** Reviews enforce it. Existing docstrings change when their code changes. ruff's `D` rules with `convention = "google"` would flag hundreds of existing functions, so enable them later, if at all (§7).

## 6. Verification
- `ruff format --check .` and `ruff check .` pass, and CI runs both.
- `python manage.py test` runs `rates` and `resume` model tests (the test count goes up by at least 26), and passes.
- `grep -rnE "os\.environ|os\.getenv" --include=*.py .` (ignoring `venv`) shows only the P3 exceptions.
- `git ls-files | grep -E '^\.env|sqlite3|staticfiles/|main_static/'` shows only `.env.example`.
- `grep -rnE "docs/|TARGET_DESIGN|work effort" --include=*.{yml,yaml,toml,tf} .` finds nothing in comments.
- Stage deploy after C3: the site loads, login works, Cloud Run hosts resolve (`deterministic_host`), and an agent run on `/agents/` gets its provider key.
- Every design and bugfix doc has a status line in the §3.8 form, and its folder matches its backlog or buglog status.

## 7. Open items
1. DJ001 (15 nullable string fields): change the columns (data migration from `NULL` to `""`), or ignore DJ001 for the affected models?
2. `cloudbuild.yaml`: is the old hl-main-dev stack decommissioned? If so, delete the file rather than rewording its comment.
3. Is `origin/stage` unused, so it can be deleted?
4. Backfilling `agreed <date>`: for completed docs whose agreement only shows in chat or commit messages, use the date in the backlog entry, or mark them "agreed before IDEA-014 (date not recorded)"?
5. Ruff `D` rules (P5): enable them for new files only (per-file ignores for existing ones), or not at all?
