# AGENTS

Directives for coding agents working on this project. MUST, MUST NOT, SHOULD
and SHOULD NOT are used in the RFC 2119 sense.

## Project

Hired Labs' main site and staff tools: signup and onboarding, participant
pipelines, resume tools, boot camps and AI search agents. Django on Cloud Run,
Postgres in every environment, Docker Compose locally. `staging` deploys to
stage and `main` deploys to prod.

| Path | What's there |
|---|---|
| `hl_main/` | Project package: URLs, WSGI/ASGI, Cloud Run helpers |
| `hl_main/settings/` | `base`, `dev`, `cloud`, `stage`, `prod`, `build`; `env` lives in `base.py` |
| `userprofile/` | Accounts, signup, onboarding, profiles, staff People pages |
| `cold_apply/` | Participants, jobs, experience, resume generation |
| `pipeline/` | Flows, steps, enrollments, the staff board |
| `bootcamp/` | Boot camp sessions, forms and emails |
| `hlagents/` | AI search agents and their providers |
| `background_tasks/` | Background task queue |
| `resume/` | Resume models: organizations, positions, overviews |
| `rates/` | Rate requests by skill and country |
| `releases/` | Release notes and feedback |
| `templates/`, `static/`, `frontend/` | Site templates, static files, Vite/Tailwind build |
| `infra/` | Terraform and Cloud Build for stage and prod |
| `docs/` | Backlog, buglog, design and bugfix docs |

Exceptions to the env rule under Code Style:

- `manage.py`, `hl_main/wsgi.py` and `hl_main/asgi.py` call
  `os.environ.setdefault("DJANGO_SETTINGS_MODULE", ...)`, because it runs
  before settings exist.
- Tests MAY patch `os.environ`, and MAY set `DJANGO_ALLOW_ASYNC_UNSAFE` for
  Playwright.

## Commands

```bash
docker compose build                                    # build the images
docker compose up                                       # run the dev server
docker compose run --rm django python manage.py migrate
docker compose run --rm django python manage.py loaddata dev_seed
docker compose down                                     # tear down
```

Before pushing, run the checks CI runs:

```bash
docker compose run --rm django sh -c "ruff format . && ruff check . && python manage.py check --fail-level WARNING && python manage.py collectstatic --no-input && python manage.py makemigrations --check --dry-run && python manage.py test --noinput"
```


## Code Style

- Code MUST pass `ruff format` and `ruff check` with the config in
  `pyproject.toml` (line length 88).
- App code MUST read configuration from `django.conf.settings`, never from the
  environment. Settings modules read the environment only through the `env`
  object in `hl_main/settings/base.py`. Project-specific exceptions are
  listed under Project.
- Model changes MUST be committed together with their migrations.
- New behaviour SHOULD come with tests, in `test_*.py` files in the app's
  `tests/` package.

### Docstrings and Comments

- Docstrings MUST be Google-style.
- Docstrings SHOULD be limited to a one-line summary, plus Args/Returns only
  when they aren't obvious.
- Docstrings and comments MUST NOT reference designs or design documents.
- Comments SHOULD be short.

## Workflow

### Identity

- Agents MUST commit and open PRs from a dedicated agent account named
  `<human-handle>-<agent>` (e.g. `janton42-claude`), so agent work is
  reviewed separately from human work.
- Before committing or opening a PR, agents MUST check both:
  - `gh auth status`: the active account follows that pattern;
  - `git config user.name` and `git config user.email`: they belong to that
    same account.

  If either check fails, stop and ask the human to set up the account.

### Branches and PRs

- Agents MUST branch from `develop` and open PRs against `develop`.
- Agents MUST NOT commit, push, rebase or merge on `main` or `staging`.
  Pushing to `staging` deploys to stage, and pushing to `main` deploys to
  prod.
- Agents MUST NOT merge any PR.
- Branch names SHOULD be `<type>/<ID>-<slug>`, where type is `design`,
  `feature`, `bugfix`, `docs` or `chore`, and the ID is the backlog or buglog
  ID when there is one (e.g. `feature/DES-012-signup-login`).
- Commit subjects SHOULD start with the item's ID when there is one
  (e.g. `DES-012: move to active (In Progress)`).
- Commits and PRs MUST NOT carry co-author trailers. PR descriptions SHOULD
  end with the agent's attribution line.
- Agents MUST NOT commit secrets or local files: `.env` (any `.env.*` except
  `.env.example`), GCP credential files (ADC JSON, service account keys),
  `*.sqlite3`, `staticfiles/`, `uploads/`.

### Local Resources

- Agents MUST tear down the Docker containers, images, volumes and networks
  they create, and MUST NOT leave per-feature Compose projects (`-p`) behind.

### Designs and Bugfixes

- Agents MUST create and maintain design documents as `docs/backlog.md`
  describes for new features, and bugfix documents as `docs/buglog.md`
  describes for bug fixes.
- When an item's status changes, agents MUST `git mv` its doc to the matching
  status folder and update links to it. When the item is done, they record its
  commit and release.
- Merging a design or bugfix doc's PR does not approve it. Drafts MAY be merged
  so humans can keep reviewing and editing them.
- A doc is approved when it is marked `agreed <date>` in the doc and in its
  backlog or buglog entry.
- A human's explicit instruction to implement a doc also approves it. If the
  doc is still marked as a draft, the agent MUST first ask the human to confirm
  the approval in chat, then mark the doc agreed. That record MAY go in the
  implementation PR, not a separate one.
- Agents MUST NOT implement a design or bugfix doc without one of these
  approvals.
