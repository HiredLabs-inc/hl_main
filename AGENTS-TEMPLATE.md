# AGENTS

Directives for coding agents working on this project. MUST, MUST NOT, SHOULD
and SHOULD NOT are used in the RFC 2119 sense.

## Project

Short project description

| Path | What's there |
|---|---|

## Commands

Project-specific commands for containers, environments, testing, etc.


## Code Style

- Code MUST pass `ruff format` and `ruff check` with the config in
  `pyproject.toml` (line length 88).
- App code MUST read configuration from `django.conf.settings`, never from the
  environment. Settings modules read the environment only through the `env`
  object in `{PROJECT}/settings/base.py`.
- Model changes MUST be committed together with their migrations.
- New behaviour SHOULD come with tests, in the app's `tests.py` or a
  `test_*.py` file.

### Docstrings and Comments

- Docstrings MUST be Google-style.
- Docstrings SHOULD be limited to a one-line summary, plus Args/Returns only
  when they aren't obvious.
- Docstrings and comments MUST NOT reference designs or design documents.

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
  Pushing to `staging` deploys to stage.
- Agents MUST NOT merge any PR.
- Branch names SHOULD be `<type>/<ID>-<slug>`, where type is `design`,
  `feature`, `bugfix`, `docs` or `chore`, and the ID is the backlog or buglog
  ID when there is one (e.g. `feature/DES-012-signup-login`).
- Commit subjects SHOULD start with the item's ID when there is one
  (e.g. `DES-012: move to active (In Progress)`).
- Agents MUST NOT commit secrets or local files: `.env` (any `.env.*` except
  `.env.example`), `*.sqlite3`, `staticfiles/`, `uploads/`.

### Designs and Bugfixes

- Agents MUST create and maintain design documents as `docs/backlog.md`
  describes for new features, and bugfix documents as `docs/buglog.md`
  describes for bug fixes.
- Agents MUST wait for human approval of a design or bugfix doc before
  implementing it. Humans review, edit and approve it through its PR; merging
  that PR is the approval.