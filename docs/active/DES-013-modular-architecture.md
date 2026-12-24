# DES-013: Modular Architecture and Reusable Packages

- **Status:** In Progress · agreed 2026-12-24
- **Area:** whole_site
- **Created:** 2026-12-04
- **Updated:** 2026-12-24
- **Related:** formerly IDEA-013; DES-018 (grpcio), DES-019 (Python under `static/`); BUG-053, BUG-054 (job search)

Stages ML (7022467) and M0 (083d568) are done, both 2026-12-24. M1 is in review.

> **Status:** agreed 2026-12-24 by Jeff, in chat. P1–P10 and every question in §7 are settled (§5.1).

## 1. Context
DES-013: hl_main is "too monolithic." Jeff wants to explore a more modular, microservice architecture. The main goals are smaller images (faster builds, less memory), easier maintenance and easier extension. An equally important goal is a repeatable project template, with reusable parts such as the login flow, that anyone can start a new project from.

**What's there today:**
- **One image for everything.** `Dockerfile` builds a single image that runs the web service (`hl-<env>-web`), the worker (`hl-<env>-worker`, `DJANGO_ROLE=worker`) and every Cloud Run job (`hl-<env>-migrate`, `-manage`, `-signup-reminders`, `-bootcamp-messages`). See `infra/TARGET_DESIGN.md` §4 and `infra/cloudbuild/deploy.yaml`.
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
  | Playwright (Chromium) | `resume/pdf.py` `write_html_to_pdf`, called synchronously from `tailored_resume_view` in `cold_apply/views.py` | web |
  | Playwright (Chromium) | `cold_apply/jobs.py` `get_jobs_for_participant`, queued through Cloud Tasks by `find_new_jobs_view`. Probably not working today, see §7 Q3 | worker |
  | Playwright (tests) | `pipeline/tests/test_browser.py`, `cold_apply/tests/test_views.py` | CI and dev only |
  | scikit-learn, nltk, pandas | `cold_apply/static/scripts/keyword_analyzer/` (keywords, now only the fallback when the LLM fails, `cold_apply/keywords.py`) | web and worker |
  | nltk (Porter stemmer), pandas | `cold_apply/static/scripts/resume_writer/bullet_weighter.py` (`weigh_bullets` in `cold_apply/views.py`) | web |
  | pandas | `rates/static/scripts/rate_core/main.py` (`rates/views.py`) | web |
  | ollama | `hlagents/providers/ollama.py` | dev only, since DES-008 |
- **Python code lives under `static/`.** The analyzer, weighter and rate code sit in `*/static/scripts/`, so `collectstatic` copies them into the public static tree.
- **Apps import each other in cycles.** Imports between first-party apps, not counting migrations and tests (rechecked 2026-12-23, after DES-012):

  | App | Imports from |
  |---|---|
  | userprofile | bootcamp, cold_apply, pipeline, resume |
  | cold_apply | background_tasks, bootcamp, hlagents, pipeline, rates, resume, userprofile |
  | pipeline | bootcamp, userprofile |
  | hlagents | background_tasks, pipeline, userprofile |
  | bootcamp | hlagents, pipeline, userprofile |
  | rates | userprofile |
  | releases | userprofile |
  | resume | none |
  | background_tasks | none |

  The two-way pairs are `userprofile` ↔ `cold_apply`, `userprofile` ↔ `pipeline`, `userprofile` ↔ `bootcamp` and `pipeline` ↔ `bootcamp`. The last two are new or larger since DES-012. `hlagents` → `pipeline` is now one-way, but it still closes a longer cycle through `bootcamp`. Tests add more: several apps import `cold_apply.tests.factories`.
- **Login and signup** are spread across `userprofile/signup.py`, `turnstile.py`, `guards.py`, `purge.py`, `reminders.py`, `stuck_signups.py`, `volunteers.py`, `hl_main/adapter.py`, the allauth settings in `hl_main/settings/base.py` and `templates/account/`. Some of it is generic (verify email before setting a password, Turnstile and honeypot, resend and change email, purging stuck signups, invites). Some is specific to HiredLabs (service checkboxes, veteran and formerly incarcerated status, DD214 upload). See `docs/archive/DES-015-signup-login-redesign.md` and `DES-011-signup-services-and-status.md`.
- **Traffic and budget.** About 15k prod requests a month. Web memory p99 was 9% of 4 GiB, so prod web now has 1 GiB (the prod worker has 2 GiB). Prod web keeps min 1 instance "because the Playwright image cold-starts slowly" (`infra/TARGET_DESIGN.md` §1 and §3). Budget comes first: Cloud SQL is the largest cost, and no change may raise the bill without a decision.

## 2. Goals
1. **Smaller images.** The web image has no browsers, no scientific Python and no Node. Target: under 400 MB for web and worker, compared with 4.77 GB now.
2. **Less memory and faster cold starts,** so prod web can run on 512 MiB and later, possibly, at min 0.
3. **Clear boundaries between apps.** No import cycles, and CI enforces the layering.
4. **Heavy or risky work in small, separate services** with a narrow HTTP contract, deployed and scaled on their own.
5. **A project template anyone can use,** built on reusable packages: the login and signup flow first, then background tasks, the LLM provider layer, email, and the Cloud Run deployment setup. It's opinionated, with defaults such as Django and allauth, and doesn't wait for a particular project to need it.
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
| `hl-<env>-browser` (new) | `hl-browser` | Renders HTML to PDF with Chromium, and fetches job listings if that code still works (§3.3) | **None** |

The browser service is the only new one. It has no Django, no database and no secrets beyond what a scrape needs. It holds the 1+ GB of browser so that nothing else does.

### 3.2 Slim the build first (no architecture change)
Most of the size goes before any service split. In the existing `Dockerfile`:
- **Base image:** `python:3.11-slim` (Debian) in place of Ubuntu plus deadsnakes. The Python 3.8 install goes, and the image matches CI, which already runs 3.11. The dev image moves too, and `target-version` in `pyproject.toml` goes from `py310` to `py311` with it. Pin the Debian release in the tag, because `python:3.11-slim` moves between releases (it's Debian 13 today).
- **Upgrade Playwright with the base image:** the pinned 1.35.0 only knows Debian 11's system packages, so its `--with-deps` install won't work on current Debian (P10).
- **Multi-stage:** a builder stage installs wheels, and the runtime stage copies only the virtualenv. No compilers, apt caches or Node at runtime. The existing `frontend_builder` stage stays.
- **Playwright once, Chromium only:** while the browser is still in the main image (until §3.3 lands), install it with `playwright install --with-deps chromium` and drop the Node `npm i playwright` block. That alone saves about 2 GB.
- **Dependency groups with a lock file (`uv`, P4):** runtime dependencies in `pyproject.toml`, and groups for `dev` (pytest, factory-boy, requests_mock, debug toolbar, django-extensions, Werkzeug, ollama, ruff) and `browser` (Playwright). `uv.lock` pins the transitive versions that `requirements.txt` lists by hand today. CI and the `Dockerfile` switch to `uv sync` in the same stage (P9). Runtime versions stay as they are, so the grpcio upgrade remains DES-018.
- **`.dockerignore`:** add `.git`, `venv`, `media`, `docs`, `**/__pycache__`, `**/tests` (for the runtime image) and `frontend/build` from the host.
- **Move Python out of `static/`:** `cold_apply/static/scripts/*` and `rates/static/scripts/*` become ordinary modules (`cold_apply/analysis/`, `rates/rate_core/`). They stop being served as static files, and `collectstatic` gets smaller. This is DES-019, so M1 closes it.

Expected result with Chromium still inside: about 1.3 GB. Without it (after §3.3): about 300–400 MB, or less if §3.4 removes the scientific stack.

### 3.3 The browser service (`hl-browser`)
A small Python service (Starlette or plain `aiohttp`, no Django) on the official Playwright Python base image, with only Chromium.

**Endpoints (internal ingress, OIDC-authenticated like the worker):**
- `POST /pdf`: body `{html, base_url, options}` → `application/pdf`. Replaces `resume/pdf.py` `write_html_to_pdf`. The resume templates use static CSS, so the call either sends inlined CSS or a `base_url` the service can reach (the public static URL or CDN).
- `POST /jobs/search`: body `{query, location, cookies?, limit}` → JSON list of listings. The scraping steps in `cold_apply/jobs.py` move here. The Django side keeps the database writes (`Job`, `JobSearch`) and stays on the worker. The code moves as it is: fixing or replacing the job search is out of scope (§7 Q3).

**If job search doesn't work:** M3 starts by running a job search on stage with today's code. If it returns jobs, the code moves as above. If it fails, as it did from a dev machine (BUG-053), and it's the last thing keeping Playwright in the web image, the scraping code is removed instead of moved. A placeholder keeps the "Find new jobs" entry point, says that finding jobs isn't available right now, and saves nothing. `hl-browser` then has only `/pdf`. BUG-053 and BUG-054 stay in the buglog either way.

**On the Django side:** a thin client, `hl_main/browser.py`, posts to `settings.BROWSER_URL` with an ID token for the service account, as `background_tasks/queue.py` does for Cloud Tasks. In dev, docker-compose runs a `browser` service. Tests mock the client, and the browser tests (`pipeline/tests/test_browser.py`) run in a CI image that keeps Playwright.

**Cost:** min 0, scale to zero, so it costs nothing when idle. A resume PDF waits for a cold start the first time (a few seconds). That's acceptable at today's traffic. If it's not, set min 1 only on prod, at a cost (§5 P3).

### 3.4 The scientific stack (sklearn, scipy, nltk, pandas)
Three callers use it (§1), all on web, and none at a scale that needs numpy:
- **Keyword analyzer** (decided, §7 Q1): remove it. A small pure-Python placeholder takes its place in `cold_apply/analysis/`, takes the job description and returns no keywords, so a real fallback can be written there later. The user sees "LLM error - no keywords found." Drops scikit-learn, scipy and joblib. What follows from that:
  - **The message is shown, not saved (P7).** `KeywordAnalysis` rows feed bullet weighting and the resume prompts, so a saved message would be treated as keywords.
  - **The page must not retry by itself (P7).** `partials/job_keywords.html` asks for keywords on load whenever there are none, and the reply is the same partial. With an empty fallback it would call the LLM over and over, each call counting toward the daily cost cap. The failed state needs its own markup with a "Try again" button.
  - **Resumes still work without keywords,** but every bullet weighs 0, so bullets are no longer ordered by how well they match the job.
  - `manage.py keywords_compare` compares the analyzer with the LLM, so it's removed too.
- **Bullet weighter:** uses NLTK's Porter stemmer (not its stopwords, as draft 1 said) and pandas. Proposed: plain Python in place of pandas, and a copy of NLTK's stemmer in the module, so weights don't change (P8). Drops nltk and the image's `nltk_data`.
- **Rate core** (decided, §7 Q2): rewrite without pandas, which it only uses to build a small JSON object. No test that runs covers the calculation: `test_zones.py` is written for pytest, and CI uses Django's test runner. So first add tests that record today's results, then rewrite.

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
- **`pipeline` → `bootcamp`** (new with DES-012: the dashboard and step actions import boot camp code): `bootcamp` registers its dashboard panel and actions with `pipeline` instead.
- **`hlagents` → `pipeline`:** the agent tools that touch enrollments register themselves from `pipeline`, so `hlagents` stays a generic agent layer (which also makes it reusable, §3.6).
- **Enforcement:** add `import-linter` with a `layers` contract to the CI checks (`feature/ci-checks`). Start it in report-only mode, list the known breaks, and turn it on once they're fixed.

### 3.6 Reusable packages and project template
The packages and the template are deliverables in their own right. hl_main is their first user, and the sample project in M6 shows they work outside it. They require Django and allauth. Anything specific to HiredLabs (services, veteran and formerly incarcerated status, DD214, branding) stays in hl_main and plugs in through the extension points below.

Extract in this order, by value and by how cleanly each one can be separated:

| Package | From | Generic parts | Extension points for project-specific parts |
|---|---|---|---|
| `hl-accounts` (login and signup) | `userprofile/signup.py`, `turnstile.py`, `guards.py`, `purge.py`, `reminders.py`, `stuck_signups.py`, `volunteers.py` (invites), `hl_main/adapter.py`, `templates/account/` | Verify email before setting a password, Turnstile and honeypot, resend and change email, stuck-signup purge and reminders, role invites, allauth settings, overridable templates | `ACCOUNTS_SIGNUP_FORM` (extra fields: services, status), a `signup_completed` signal (HiredLabs hooks DD214 review and enrollment here), `ACCOUNTS_INVITE_ROLES` |
| `hl-tasks` | `background_tasks` | `Task` model, `queue_task`, OIDC checks, the local `send_task_request` command | Worker URL and service account from settings |
| `hl-agents` | `hlagents` providers and tools | Provider layer (Gemini, Ollama), tool calls, task settings | Tools registered by the host project (§3.5) |
| `hl-comms` | `pipeline/mail.py` (send and record) and the email copy, messages and invites in `bootcamp`, all built in DES-012 | Editable email copy in admin, send and record, ICS invites | Message keys registered per app |
| Project template | `hl_main/settings/cloud.py`, `cloudrun.py`, `gcs.py`, `Dockerfile`, `infra/terraform/modules/hl-env`, `infra/cloudbuild/deploy.yaml`, the Tailwind base templates | A new Django project on Cloud Run with the same layout, keyless auth and deploy pipeline | Answers to the template's questions (project ID, region, service names) |

**Where they live:** in a `packages/` folder in this repo (a `uv` workspace), each with its own `pyproject.toml`, tests and `apps.py`. hl_main installs them in editable mode, so nothing changes for deploys. Other projects, including those made from the template, install tagged versions straight from this public repo (a Git URL with `#subdirectory=packages/<name>`), so no package registry is needed. The project template uses `copier`, so projects made from it can pull later template updates.

**Licence:** MIT, for the whole repo including the packages (§7 Q5).

**Migrations:** the extracted apps keep their `app_label`s (`background_tasks`, and `userprofile` for models that stay), so no tables are renamed. A new `accounts` app gets only new models (for example invites moved with `SeparateDatabaseAndState`, the same way DES-012 moves the session models).

### 3.7 Infra and deploy
- **Terraform** (`infra/terraform/modules/hl-env`): add a `browser` Cloud Run service (internal ingress, min 0, 1 GiB, 1 CPU, its own service account with no Cloud SQL or secret access), and an invoker binding for `hl-<env>-app`. Add `BROWSER_URL` to the app secret or as an env var.
- **Cloud Build** (`infra/cloudbuild/deploy.yaml`): build `hl-web` and `hl-browser` in parallel, each with its own cache tag. Optional later: skip `hl-browser` when `browser/` didn't change.
- **Artifact Registry:** two image names in `hl-images`. The cleanup policy already keeps the last 10 per image.
- **Right-size** after the split: web 512 MiB, and try min 0 on prod once cold starts are measured (§6).

### 3.8 Alternatives considered
- **Many Django services, one per app, each with its own database.** Rejected. The apps share `User`, `Enrollment` and `Activity` through foreign keys, and the cycles in §1 mean every split would need cross-service calls for simple pages. Separate databases would at least double the largest cost (Cloud SQL). Traffic is about 15k requests a month, so independent scaling buys nothing. This can be revisited if one app's load or team grows apart from the rest.
- **One image, split only by build target** (web without browser, worker with it). Simpler: no new service. But the web service still needs Chromium for resume PDFs, unless PDFs move behind a task, which makes downloads asynchronous for staff. It also keeps the browser in a Django image. Not needed now that P2 is approved (§5.1).
- **A hosted PDF API** (Gotenberg, a paid service). Gotenberg is a reasonable off-the-shelf option for `/pdf`, but job scraping still needs a browser of our own, so one service for both is simpler.
- **WeasyPrint for PDFs.** No browser, but it renders CSS differently from Chromium, so all resume templates would need checking. Can be revisited for `/pdf` only.

## 4. Stages (one branch per stage, from `develop`)
| Stage | Branch | What | Done when |
|---|---|---|---|
| **ML** Licence | `chore/DES-013-mit-licence` | Change GPL-3.0 to MIT in `LICENSE`, `README.md`, `pyproject.toml` and `frontend/package.json` | Merged. Doesn't depend on any other stage, and lands before M5 |
| **M0** Baseline | `feature/DES-013-m0-baseline` | Record image size, build time, cold start and memory for web and worker on stage. Add a CI step that prints the image size | Numbers recorded in §8 of this doc |
| **M1** Slim image | `feature/DES-013-m1-slim-image` | §3.2: slim base, multi-stage, Chromium once, Playwright upgrade, `uv` and lock file, `.dockerignore`, Python out of `static/` | Image about 1.3 GB, all tests pass, stage deploy works |
| **M2** Scientific stack | `feature/DES-013-m2-sci-stack` | §3.4: placeholder for the keyword analyzer, bullet weighter and rate core in plain Python | sklearn, scipy, nltk, pandas and numpy gone from the runtime dependencies. Rates and bullet weights match today's |
| **M3** Browser service | `feature/DES-013-m3-browser` | §3.3 and §3.7: check job search on stage, then `browser/` service, Django client, compose service, Terraform, Cloud Build | Web image under 400 MB, PDFs work on stage, and job search is either moved and working or replaced by the placeholder (§3.3) |
| **M4** Boundaries | `feature/DES-013-m4-boundaries` | §3.5: layers, registries, `services.py` APIs, `import-linter` in CI | No cycles, contract enforced in CI |
| **M5** `hl-accounts` and `hl-tasks` | `feature/DES-013-m5-packages` | §3.6, first two packages in `packages/` | hl_main runs on the packages, with no change in behaviour |
| **M6** Project template | `feature/DES-013-m6-template` | §3.6: `hl-agents` and `hl-comms` packages, and the copier template | A new sample project, with no HiredLabs code, installs the packages from Git tags, then builds and deploys to a scratch project |

M4 can run in parallel with M3. M5 depends on M4, because `accounts` can't be extracted while `userprofile` imports `cold_apply`. DES-012 is done, so M4 no longer has to wait for it.

## 5. Decisions

### 5.1 Decided by Jeff
Approved 2026-12-22:
- **P1.** Modular monolith plus satellite services (§3.1), not one service per app (§3.8).
- **P2.** A new `hl-browser` service for PDFs and job search (§3.3), rather than build targets only.
- **P3.** The browser service runs at min 0 everywhere, including prod.
- **P4.** Move to `python:3.11-slim` and `uv` with a lock file (§3.2).
- **P5.** Reusable packages live in `packages/` in this repo (§3.6). Changed 2026-12-24: they stay there, rather than moving out when a second project uses them.
- **P6.** `import-linter` joins the CI checks, report-only at first (§3.5).
- **Q1.** Remove the keyword analyzer and leave a placeholder (§3.4).
- **Q2.** Rewrite `rate_core` without pandas (§3.4).

Approved 2026-12-24:
- **P7.** When keywords fail, show "LLM error - no keywords found." with a "Try again" button. Save nothing and don't retry automatically (§3.4). A job with no description never reaches the LLM, so it says "This job has no description, so there are no keywords." instead.
- **P8.** Copy NLTK's Porter stemmer (one file, Apache 2.0) into the bullet weighter, so bullets keep the same weights (§3.4). The file keeps its Apache 2.0 notice, which an MIT repo can include.
- **P9.** Go straight to `uv` in M1, and skip draft 1's interim `requirements/*.txt` split (§3.2).
- **P10.** Upgrade Playwright in M1, together with the base image, and compare resume PDFs before and after, since Chromium changes too (§3.2).
- **Q3.** Improving job search is out of scope. Move the code as it is, or replace it with a placeholder if it's failing and is all that keeps Playwright in the web image (§3.3).
- **Q4.** Build the packages and the template for anyone to use, with Django and allauth as defaults, regardless of other projects (§3.6).
- **Q5.** MIT licence.

### 5.2 Proposed (need agreement)
None.

## 6. Verification
- **Size:** `docker images` and `docker history` before and after each of M1–M3. Record in §8.
- **Behaviour:** the full test suite after each stage. For M1 (new Chromium) and M3 (new path), compare resume PDFs before and after page by page (same templates, same data). For M3, also run a job search on stage, before and after if it's moved.
- **Memory and cold start:** Cloud Run metrics on stage (memory p99, startup latency) before and after, at the same min-instance settings.
- **Boundaries:** `lint-imports` passes in CI. `python -X importtime` on web startup shows no `playwright`, `sklearn` or `nltk`.
- **Packages:** each package's own tests pass on its own, and hl_main's signup and login tests pass unchanged.
- **Cost:** no new always-on instances. Check the Billing report a month after M3.
- **Docker hygiene:** all local test runs use one compose project and are torn down afterwards (`down --rmi local -v`).

## 7. Questions and answers
All answered. The decisions are in §5.1.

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

   **Follow-up (2026-12-23).** Understood: the feature stays. The question was whether it works, because `hl-browser` would take over its code. It's what runs when someone submits "Find new jobs", and it reads Google's job results page with a hidden browser. Two bugs are logged:
   - **BUG-053:** a test search from a dev machine got Google's "unusual traffic" check instead of jobs. Google also redirected to a newer results page than the code was written for. Prod hasn't been checked.
   - **BUG-054:** from reading the code, jobs that are found are saved without their company name.

   **Answer (2026-12-24, in chat).** "Out of scope. Move it as is. If the job finding is failing, and it's the only thing holding up removal of Playwright, then remove the job finding function and put in a placeholder."
4. **Reuse targets:** which other projects should the packages serve first?
**Answer 4**
- A major goal of this effort is to make an easily-repeatable project template. Making the template with defaults (e.g. Django with allauth) is exactly what we should be doing with this effort, regardless of other projects. The idea is to make a template ANYONE can use, but it will be opinionated to a certain degree and use some default settings.
- **Where packages live (2026-12-24, in chat):** keep them in `packages/`.
5. **Package licence:** hl_main was GPL-3.0 when this was asked. Should the extracted packages keep GPL, or use a permissive licence so other projects can use them freely?
**Answer 5**
- Use a permissive license now. The change is agreed. It was intended to be permissive in the first place, and was set to GPL-3.0 out of lack of understanding. Anyone who worked on the project knows it was intended to be fully open and accessible.
- **Which one (2026-12-24, in chat):** MIT.

## 8. Measurements

### M0 baseline (2026-12-24, develop at b46d5c5)

Web and worker run the same image, so image and local figures cover both.

| Measure | Value | How |
|---|---|---|
| Image size | 4.63 GB | `docker image inspect`, runtime build from a clean checkout |
| Image size in CI | 4.96 GB (2.1 GB compressed) | Sum of layers in the `image-size` job. Higher than local because the checkout includes `.git` and Docker there counts disk blocks. Compare CI with CI |
| Build time, no cache | 5 min 51 s | Local, `docker build --no-cache` |
| Build step on stage | 75–83 s cached, 361–449 s when layers rebuild | Last 8 Cloud Build runs |
| Pull cache + push on stage | 102–326 s per deploy | Same runs |
| Start to first page, local | 2.16–2.39 s | 5 runs, 1 CPU and 1 GiB, `/tos/`, image already on disk |
| Memory after first page, local | 174 MiB | Same runs, `docker stats` |
| Container startup on stage, web | p50 0.83 s, p99 4.3 s | Cloud Run `startup_latencies`, 30 days |
| Container startup on stage, worker | p50 0.80 s, p99 4.9 s | Same, only 8 starts |
| Memory on stage, web | p50 27%, p99 32% of 1 GiB | Cloud Run `memory/utilizations`, 30 days |
| Memory on stage, worker | p50 11%, p99 30% of 1 GiB | Same |

Cloud Run's startup figure ends when gunicorn opens its port, which is before Django loads. The local start to first page includes that load, so use it to compare stages. Stage request latency isn't usable: its database is usually stopped, so requests wait for the connection to time out.

Largest layers: Node Playwright browsers 1.81 GB, Python Playwright browsers 955 MB, apt and Python 3.8 585 MB, pip packages 561 MB, `collectstatic` 250 MB, Node 181 MB, `COPY . .` 126 MB (a clean checkout, so without `.git`).

### M1 slim image (2026-12-24)

Measured the same way as M0, locally.

| Measure | M0 | M1 |
|---|---|---|
| Image size | 4.63 GB | 1.82 GB |
| Build time, no cache | 5 min 51 s | 1 min 27 s |
| Start to first page | 2.16–2.39 s | 2.31–2.39 s |
| Memory after first page | 174 MiB | 195 MiB |

- **Larger than the 1.3 GB estimate,** which left out the site's own static files. They take 377 MB: 125 MB in `COPY . .` and 252 MB from `collectstatic`, which stores each file twice (plain and hashed names). The home page videos are most of it. The rest is Chromium with its libraries and fonts (659 MB) and the Python packages (652 MB).
- **This affects M3's target.** Without the browser and the scientific stack the image would still be about 650 MB, so under 400 MB also needs the videos moved out of the image or made smaller.
- **Resume PDFs:** one seeded resume in all 6 templates and both layouts, old image against new. Same page counts, and the same text in 11 of 12. The other breaks one line a few characters earlier. This needs `fonts-dejavu-core`, the old image's fallback font.
- **Pinned:** `setuptools<81`, because gunicorn 20.1 imports `pkg_resources`. PyJWT and oauthlib move to current versions, since the old ones came from Ubuntu's packages.
- **Ollama** is only in dev images now, so its adapter loads when it's used. Elsewhere, choosing it gives an error message.
- **Rate tests:** `test_zones.py` never ran under `static/`. The 84 zone and level cases pass and now run as `rates/tests/test_rate_core.py`. The 165 combined cases were out of date since 344d04d (2023-04-08) and are dropped. M2 records today's combined results before the rewrite.
- **Not checked yet:** a stage deploy, which needs `develop` promoted to `staging`.

## Backlog entry

Moved here from `backlog.md` (DES-014), as it was:

- **Status:** Planned · **Area:** whole_site (infra, all apps) · **Source:** Jeff's request (2026-12-04)
- **Plan:** `docs/active/DES-013-modular-architecture.md` (draft 1, 2026-12-04, not agreed): stages M0 (baseline), M1 (slim image), M2 (scientific stack), M3 (browser service), M4 (app boundaries), M5 (`hl-accounts` and `hl-tasks` packages), M6 (project template). Proposals in §5.2 and open items in §7.
- **What:** make hl_main more modular to cut image size and memory and to make it easier to maintain and extend. Turn sections other projects could use, such as the login flow, into reusable packages and a project template.
- **Notes:** the single image is 4.77 GB, and about 2.8 GB of it is Playwright browsers installed twice (Node and Python). Only Chromium is used, for resume PDFs and job scraping. The design keeps one Django codebase and one database (a modular monolith), and adds one new service, `hl-browser`, with no database. The apps import each other in cycles (`userprofile` ↔ `cold_apply`, `userprofile` ↔ `pipeline`, `pipeline` ↔ `hlagents`), and those have to break before the login flow can be extracted. M4 should follow DES-012's BA stages.
