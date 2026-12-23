# DES-013: Modular Architecture and Reusable Packages

- **Status:** Designed · draft 1, 2026-12-04
- **Area:** whole_site
- **Created:** 2026-12-04
- **Updated:** 2026-12-04
- **Related:** formerly IDEA-013

Branch `docs/idea-013-modular-architecture-design` (from `develop`). Implementation not started.

> **Status:** draft 1, 2026-12-04. Nothing here is agreed. §5 has the proposals that need Jeff's agreement, and §7 has the open items.

## 1. Context
DES-013: hl_main is "too monolithic." Jeff wants to explore a more modular, microservice architecture. The main goals are smaller images (faster builds, less memory), easier maintenance and easier extension. A secondary goal is to turn parts of the site, such as the login flow, into templates other projects can reuse.

**What's there today:**
- **One image for everything.** `Dockerfile` builds a single image that runs the web service (`hl-<env>-web`), the worker (`hl-<env>-worker`, `DJANGO_ROLE=worker`) and every Cloud Run job (`hl-<env>-migrate`, `-manage`, `-signup-reminders`). See `infra/TARGET_DESIGN.md` §4 and `infra/cloudbuild/deploy.yaml`.
- **The image is 4.77 GB** (local `hl_main-jeff-django:latest`, 2026-12-04). Its largest layers, from `docker history`:

  | Layer | Size | What it is |
  |---|---|---|
  | `npm i playwright` + `playwright-core install --with-deps` | 1.81 GB | Every browser (Chromium, Firefox, WebKit) plus their system libraries, installed through Node |
  | `playwright install` | 955 MB | The same browsers again, this time through the Python package |
  | apt + deadsnakes | 574 MB | Ubuntu upgrade and Python 3.8. The image never uses 3.8: `python` links to `python3`, which is 3.10 on jammy (see dba115c) |
  | `pip install -r requirements.txt` | 564 MB | Includes numpy, scipy, scikit-learn, pandas, nltk, grpc, and test tools (pytest, factory-boy, requests_mock) |
  | `COPY . .` | 267 MB | The build context. `.dockerignore` doesn't exclude `.git` (152 MB), `venv`, `media` or `docs` |
  | `collectstatic` | 251 MB | Copied static files |
  | Node 18 + yarn | 181 MB | Node in the runtime image. The frontend is already built in its own stage |

  About 2.8 GB (58%) is browsers. Only Chromium is used, and only from two places.
- **Who needs the heavy dependencies:**

  | Dependency | Used by | Runs on |
  |---|---|---|
  | Playwright (Chromium) | `resume/pdf.py` `write_html_to_pdf`, called synchronously from `cold_apply/views.py:724` | web |
  | Playwright (Chromium) | `cold_apply/jobs.py` `get_jobs_for_participant`, queued through Cloud Tasks (`cold_apply/views.py:1134`) | worker |
  | Playwright (tests) | `pipeline/tests/test_browser.py`, `cold_apply/tests/test_views.py` | CI and dev only |
  | scikit-learn, nltk, pandas | `cold_apply/static/scripts/keyword_analyzer/` (keywords, now only the fallback when the LLM fails, `cold_apply/keywords.py`) | web and worker |
  | nltk, pandas | `cold_apply/static/scripts/resume_writer/bullet_weighter.py` (`cold_apply/views.py:587`) | web |
  | pandas | `rates/static/scripts/rate_core/main.py` (`rates/views.py`) | web |
  | ollama | `hlagents/providers/ollama.py` | dev only, since DES-008 |
- **Python code lives under `static/`.** The analyzer, weighter and rate code sit in `*/static/scripts/`, so `collectstatic` copies them into the public static tree.
- **Apps import each other in cycles.** Imports between first-party apps (not counting migrations):

  | App | Lines | Imports from |
  |---|---|---|
  | userprofile | 5,005 | bootcamp, cold_apply, pipeline, releases, resume |
  | cold_apply | 5,701 | background_tasks, bootcamp, hlagents, pipeline, rates, resume, userprofile |
  | pipeline | 5,003 | bootcamp, hlagents, userprofile |
  | hlagents | 7,393 | background_tasks, pipeline, userprofile |
  | bootcamp | 1,896 | hlagents, pipeline |
  | rates | 2,261 | cold_apply, userprofile |
  | releases | 462 | cold_apply, userprofile |
  | resume | 565 | none |
  | background_tasks | 281 | none |

  `userprofile` ↔ `cold_apply`, `userprofile` ↔ `pipeline` and `pipeline` ↔ `hlagents` are two-way. No app can be removed, tested or deployed without the rest.
- **Login and signup** are spread across `userprofile/signup.py`, `turnstile.py`, `guards.py`, `purge.py`, `reminders.py`, `stuck_signups.py`, `volunteers.py`, `hl_main/adapter.py`, the allauth settings in `hl_main/settings/base.py` and `templates/account/`. Some of it is generic (verify email before setting a password, Turnstile and honeypot, resend and change email, purging stuck signups, invites). Some is specific to HiredLabs (service checkboxes, veteran and formerly incarcerated status, DD214 upload). See `docs/archive/DES-015-signup-login-redesign.md` and `signup-services-and-status.md`.
- **Traffic and budget.** About 15k prod requests a month. Web memory p99 is 9% of 4 GiB, and prod web keeps min 1 instance "because the Playwright image cold-starts slowly" (`infra/TARGET_DESIGN.md` §1 and §3). Budget comes first: Cloud SQL is the largest cost, and no change may raise the bill without a decision.

## 2. Goals
1. **Smaller images.** The web image has no browsers, no scientific Python and no Node. Target: under 400 MB for web and worker, compared with 4.77 GB now.
2. **Less memory and faster cold starts,** so prod web can run on 512 MiB and later, possibly, at min 0.
3. **Clear boundaries between apps.** No import cycles, and CI enforces the layering.
4. **Heavy or risky work in small, separate services** with a narrow HTTP contract, deployed and scaled on their own.
5. **Reusable packages** for parts other projects need: the login and signup flow first, then background tasks, the LLM provider layer, and the Cloud Run deployment setup.
6. **No new monthly cost** without a decision, and no change to what users see.

**Not goals:** splitting the database, rewriting in another framework, or splitting the Django site into many small services (see §3.8).

## 3. Design

### 3.1 Shape: a modular monolith with a few satellite services
The target is one Django codebase with enforced internal layers (the *modular monolith*), plus small single-purpose services for work that needs heavy dependencies. Concretely:

| Service | Image | What it does | Database |
|---|---|---|---|
| `hl-<env>-web` | `hl-web` (slim) | All pages, admin, signup and login | Cloud SQL |
| `hl-<env>-worker` | `hl-web` (same image, `DJANGO_ROLE=worker`) | Cloud Tasks handlers, agent runs | Cloud SQL |
| Cloud Run jobs | `hl-web` | migrate, manage, reminders | Cloud SQL |
| `hl-<env>-browser` (new) | `hl-browser` | Renders HTML to PDF, and fetches job listings with Chromium | **None** |

The browser service is the only new one. It has no Django, no database and no secrets beyond what a scrape needs. It holds the 1+ GB of browser so that nothing else does.

### 3.2 Slim the build first (no architecture change)
Most of the size goes before any service split. In the existing `Dockerfile`:
- **Base image:** `python:3.11-slim` (Debian) in place of Ubuntu plus deadsnakes. The Python 3.8 install goes, and Python matches `pyproject.toml`'s `target-version = "py311"`. The dev image moves to 3.11 too, so the 3.10 pin in dba115c can be revisited.
- **Multi-stage:** a builder stage installs wheels, and the runtime stage copies only the virtualenv. No compilers, apt caches or Node at runtime. The existing `frontend_builder` stage stays.
- **Playwright once, Chromium only:** while the browser is still in the main image (until §3.3 lands), install it with `playwright install --with-deps chromium` and drop the Node `npm i playwright` block. That alone saves about 2 GB.
- **Split requirements:** `requirements/base.txt` (runtime), `requirements/dev.txt` (pytest, factory-boy, requests_mock, debug toolbar, django-extensions, Werkzeug, ollama) and `requirements/browser.txt`. Later, move to `pyproject.toml` dependency groups with a lock file (`uv`), which pins the transitive versions that `requirements.txt` lists by hand today.
- **`.dockerignore`:** add `.git`, `venv`, `media`, `docs`, `**/__pycache__`, `**/tests` (for the runtime image) and `frontend/build` from the host.
- **Move Python out of `static/`:** `cold_apply/static/scripts/*` and `rates/static/scripts/*` become ordinary modules (`cold_apply/analysis/`, `rates/rate_core/`). They stop being served as static files, and `collectstatic` gets smaller.

Expected result with Chromium still inside: about 1.3 GB. Without it (after §3.3): about 300–400 MB, or less if §3.4 removes the scientific stack.

### 3.3 The browser service (`hl-browser`)
A small Python service (Starlette or plain `aiohttp`, no Django) on the official Playwright Python base image, with only Chromium.

**Endpoints (internal ingress, OIDC-authenticated like the worker):**
- `POST /pdf`: body `{html, base_url, options}` → `application/pdf`. Replaces `resume/pdf.py` `write_html_to_pdf`. The resume templates use static CSS, so the call either sends inlined CSS or a `base_url` the service can reach (the public static URL or CDN).
- `POST /jobs/search`: body `{query, location, cookies?, limit}` → JSON list of listings. The scraping steps in `cold_apply/jobs.py` move here. The Django side keeps the database writes (`Job`, `JobSearch`) and stays on the worker.

**On the Django side:** a thin client, `hl_main/browser.py`, posts to `settings.BROWSER_URL` with an ID token for the service account, as `background_tasks/queue.py` does for Cloud Tasks. In dev, docker-compose runs a `browser` service. Tests mock the client, and the browser tests (`pipeline/tests/test_browser.py`) run in a CI image that keeps Playwright.

**Cost:** min 0, scale to zero, so it costs nothing when idle. A resume PDF waits for a cold start the first time (a few seconds). That's acceptable at today's traffic. If it's not, set min 1 only on prod, at a cost (§5 P3).

### 3.4 The scientific stack (sklearn, scipy, nltk, pandas)
Three callers use it (§1), all on web, and none at a scale that needs numpy:
- **Keyword analyzer:** since DES-007 effort K it's only the fallback when the LLM fails. Proposed: remove it and let the fallback be "no keywords, try again", or keep a pure-Python n-gram counter (no sklearn). Removing it drops scikit-learn, scipy and joblib.
- **Bullet weighter:** uses nltk stopwords and pandas. Proposed: a fixed stopword list in the module and plain Python. Drops nltk and the image's `nltk_data`.
- **Rate core:** uses pandas. Proposed: rewrite in plain Python with the same tests, or keep pandas (about 60 MB with numpy) if the rewrite is risky. §7 Q2.

If any of these must keep heavy libraries, it moves to the worker behind a task, not to a new service.

### 3.5 App boundaries inside the monolith
Layers, lowest first. An app may import only from its own layer or below:

| Layer | Apps | Notes |
|---|---|---|
| 0. Platform | `hl_main` (settings, `gcs`, `cloudrun`), `background_tasks`, `hl_browser` client, `frontend` | No domain imports |
| 1. Identity | `accounts` (generic login and signup, §3.6), `userprofile` models | Who someone is |
| 2. Core workflow | `pipeline`, `hlagents` | Flows, steps, enrollments, agent runs |
| 3. Domain | `bootcamp`, `cold_apply`, `resume`, `rates`, `releases` | Services for one program |
| 4. Site | `hl_main/urls.py`, the people and staff pages (`userprofile/people.py`, `stuck_signups.py`), home and public pages | Composes the rest |

How the cycles break:
- **Upward calls become signals or registries.** For example, `userprofile` shouldn't import `cold_apply` to build the person page. The person page moves to layer 4, or each domain app registers a panel through a small registry (`pipeline.registry.person_panels`).
- **Each app exposes `services.py` as its public API.** Other apps import services, not views or another app's forms.
- **`hlagents` → `pipeline`:** the agent tools that touch enrollments register themselves from `pipeline`, so `hlagents` stays a generic agent layer (which also makes it reusable, §3.6).
- **Enforcement:** add `import-linter` with a `layers` contract to the CI checks (`feature/ci-checks`). Start it in report-only mode, list the known breaks, and turn it on once they're fixed.

### 3.6 Reusable packages (secondary goal)
Extract in this order, by value and by how cleanly each one can be separated:

| Package | From | Generic parts | Extension points for project-specific parts |
|---|---|---|---|
| `hl-accounts` (login and signup) | `userprofile/signup.py`, `turnstile.py`, `guards.py`, `purge.py`, `reminders.py`, `stuck_signups.py`, `volunteers.py` (invites), `hl_main/adapter.py`, `templates/account/` | Verify email before setting a password, Turnstile and honeypot, resend and change email, stuck-signup purge and reminders, role invites, allauth settings, overridable templates | `ACCOUNTS_SIGNUP_FORM` (extra fields: services, status), a `signup_completed` signal (HiredLabs hooks DD214 review and enrollment here), `ACCOUNTS_INVITE_ROLES` |
| `hl-tasks` | `background_tasks` | `Task` model, `queue_task`, OIDC checks, the local `send_task_request` command | Worker URL and service account from settings |
| `hl-agents` | `hlagents` providers and tools | Provider layer (Gemini, Ollama), tool calls, task settings | Tools registered by the host project (§3.5) |
| `hl-comms` | The send-and-record helper planned in DES-012 and DES-006 | Editable email copy in admin, send and record, ICS invites | Message keys registered per app |
| Project template | `hl_main/settings/cloud.py`, `cloudrun.py`, `gcs.py`, `Dockerfile`, `infra/terraform/modules/hl-env`, `infra/cloudbuild/deploy.yaml`, the Tailwind base templates | A new Django project on Cloud Run with the same layout, keyless auth and deploy pipeline | Answers to the template's questions (project ID, region, service names) |

**Where they live:** first as a `packages/` folder in this repo (a `uv` workspace), each with its own `pyproject.toml`, tests and `apps.py`. hl_main installs them in editable mode, so nothing changes for deploys. Once a second project uses one, move it to its own repo and publish it to an Artifact Registry Python repository (§5 P5). The project template uses `copier`, so projects made from it can pull later template updates.

**Migrations:** the extracted apps keep their `app_label`s (`background_tasks`, and `userprofile` for models that stay), so no tables are renamed. A new `accounts` app gets only new models (for example invites moved with `SeparateDatabaseAndState`, the same way DES-012 moves the session models).

### 3.7 Infra and deploy
- **Terraform** (`infra/terraform/modules/hl-env`): add a `browser` Cloud Run service (internal ingress, min 0, 1 GiB, 1 CPU, its own service account with no Cloud SQL or secret access), and an invoker binding for `hl-<env>-app`. Add `BROWSER_URL` to the app secret or as an env var.
- **Cloud Build** (`infra/cloudbuild/deploy.yaml`): build `hl-web` and `hl-browser` in parallel, each with its own cache tag. Optional later: skip `hl-browser` when `browser/` didn't change.
- **Artifact Registry:** two image names in `hl-images`. The cleanup policy already keeps the last 10 per image.
- **Right-size** after the split: web 512 MiB, and try min 0 on prod once cold starts are measured (§6).

### 3.8 Alternatives considered
- **Many Django services, one per app, each with its own database.** Rejected. The apps share `User`, `Enrollment` and `Activity` through foreign keys, and the cycles in §1 mean every split would need cross-service calls for simple pages. Separate databases would at least double the largest cost (Cloud SQL). Traffic is about 15k requests a month, so independent scaling buys nothing. This can be revisited if one app's load or team grows apart from the rest.
- **One image, split only by build target** (web without browser, worker with it). Simpler: no new service. But the web service still needs Chromium for resume PDFs, unless PDFs move behind a task, which makes downloads asynchronous for staff. It also keeps the browser in a Django image. A fallback if §5 P2 isn't agreed.
- **A hosted PDF API** (Gotenberg, a paid service). Gotenberg is a reasonable off-the-shelf option for `/pdf`, but job scraping still needs a browser of our own, so one service for both is simpler.
- **WeasyPrint for PDFs.** No browser, but it renders CSS differently from Chromium, so all resume templates would need checking. Can be revisited for `/pdf` only.

## 4. Stages (one branch per stage, from `develop`)
| Stage | Branch | What | Done when |
|---|---|---|---|
| **M0** Baseline | `feature/idea-013-m0-baseline` | Record image size, build time, cold start and memory for web and worker on stage. Add a CI step that prints the image size | Numbers recorded in §8 of this doc |
| **M1** Slim image | `feature/idea-013-m1-slim-image` | §3.2: slim base, multi-stage, Chromium once, split requirements, `.dockerignore`, Python out of `static/` | Image about 1.3 GB, all tests pass, stage deploy works |
| **M2** Scientific stack | `feature/idea-013-m2-sci-stack` | §3.4, per Jeff's answers to §7 Q1–Q2 | sklearn, scipy, nltk (and pandas if agreed) gone from `base.txt` |
| **M3** Browser service | `feature/idea-013-m3-browser` | §3.3 and §3.7: `browser/` service, Django client, compose service, Terraform, Cloud Build | Web image under 400 MB, PDFs and job search work on stage |
| **M4** Boundaries | `feature/idea-013-m4-boundaries` | §3.5: layers, registries, `services.py` APIs, `import-linter` in CI | No cycles, contract enforced in CI |
| **M5** `hl-accounts` and `hl-tasks` | `feature/idea-013-m5-packages` | §3.6, first two packages in `packages/` | hl_main runs on the packages, with no change in behaviour |
| **M6** Project template | `feature/idea-013-m6-template` | §3.6 copier template, plus `hl-agents` and `hl-comms` if wanted | A new sample project builds and deploys to a scratch project |

M1 and M2 are useful even if nothing else is agreed. M4 can run in parallel with M3. M5 depends on M4, because `accounts` can't be extracted while `userprofile` imports `cold_apply`. DES-012 adds code in the meantime, so M4 should follow its BA stages, or at least BA1 to BA3.

## 5. Decisions

### 5.1 Decided by Jeff
None yet.

### 5.2 Proposed (need agreement)
- **P1.** Modular monolith plus satellite services (§3.1), not one service per app (§3.8). - Approved
- **P2.** A new `hl-browser` service for PDFs and job search (§3.3), rather than build targets only. - Approved
- **P3.** The browser service runs at min 0 everywhere, including prod. - Approved
- **P4.** Move to `python:3.11-slim` and `uv` with a lock file (§3.2). - Approved
- **P5.** Reusable packages live in `packages/` in this repo first, and move out only when a second project uses them (§3.6). - Approved
- **P6.** `import-linter` joins the CI checks, report-only at first (§3.5). - Approved

## 6. Verification
- **Size:** `docker images` and `docker history` before and after each of M1–M3. Record in §8.
- **Behaviour:** the full test suite after each stage. For M3, compare a resume PDF from the old and new path page by page (same templates, same data), and run a job search on stage.
- **Memory and cold start:** Cloud Run metrics on stage (memory p99, startup latency) before and after, at the same min-instance settings.
- **Boundaries:** `lint-imports` passes in CI. `python -X importtime` on web startup shows no `playwright`, `sklearn` or `nltk`.
- **Packages:** each package's own tests pass on its own, and hl_main's signup and login tests pass unchanged.
- **Cost:** no new always-on instances. Check the Billing report a month after M3.
- **Docker hygiene:** all local test runs use one compose project and are torn down afterwards (`down --rmi local -v`).

## 7. Open items
1. **Keyword fallback:** remove the in-house analyzer, or keep a pure-Python one (§3.4)?
**Answer 1**
- Remove the analyzer. Do not write a replacement, as that is out-of-scope for this effort, set up a pure-Python placeholder script, so that it can be worked on separately. For this effort, simpley return "LLM error - no keywords found."
2. **Rates:** rewrite `rate_core` without pandas, or keep pandas for now?
**Answer 2**
- Rewrite without pandas
3. **Job scraping:** is `get_jobs_for_participant` still used and working? If it's dead, M3 only needs `/pdf`.
**Answer 3**
- I don't understand this question. The functionality of finding jobs for a participant is still needed, so nothing should be
considered "dead" in this process. If something is found to be non-functional, log a bug according to the project procedures.
4. **Reuse targets:** which other projects should the packages serve first? This decides whether `hl-agents`, `hl-comms` and the template are worth doing in M6, and whether the packages need to work without allauth.
**Answer 4**
- 
5. **Package licence:** hl_main is GPL-3.0. Should the extracted packages keep GPL, or use a permissive licence so other projects can use them freely?

## 8. Measurements
To be filled in by M0.

## Backlog entry

Moved here from `backlog.md` (DES-014), as it was:

- **Status:** Planned · **Area:** whole_site (infra, all apps) · **Source:** Jeff's request (2026-12-04)
- **Plan:** `docs/designed/DES-013-modular-architecture.md` (draft 1, 2026-12-04, not agreed): stages M0 (baseline), M1 (slim image), M2 (scientific stack), M3 (browser service), M4 (app boundaries), M5 (`hl-accounts` and `hl-tasks` packages), M6 (project template). Proposals in §5.2 and open items in §7.
- **What:** make hl_main more modular to cut image size and memory and to make it easier to maintain and extend. Turn sections other projects could use, such as the login flow, into reusable packages and a project template.
- **Notes:** the single image is 4.77 GB, and about 2.8 GB of it is Playwright browsers installed twice (Node and Python). Only Chromium is used, for resume PDFs and job scraping. The design keeps one Django codebase and one database (a modular monolith), and adds one new service, `hl-browser`, with no database. The apps import each other in cycles (`userprofile` ↔ `cold_apply`, `userprofile` ↔ `pipeline`, `pipeline` ↔ `hlagents`), and those have to break before the login flow can be extracted. M4 should follow DES-012's BA stages.
