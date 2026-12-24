# Hired Labs, Inc. 
## Main Website and Tools

This is the main website for Hired Labs, Inc. It serves as a platform for web applications and tools to help accomplish
our mission of ending veteran underemployment.

## 1. Installation

#### 1.1. Preliminary Setup
Copy `.env.example` to `.env.local` in the repo root. It's gitignored, and docker compose loads it into the django
containers. Every value is optional; fill in the ones you need, such as `OLLAMA_API_KEY` for the AI agents at /agents/.
```bash
cp .env.example .env.local
```

Create /hl_main/creds subdirectory
Create SSH key for local environment

#### 1.2. Install docker, python, gitbash
https://docs.docker.com/
https://www.python.org/downloads/
https://git-scm.com/downloads

#### 1.3. Setup gcloud
Create login for gcloud environment with IAM server credentials + billing account

```bash
docker compose build
docker compose run --rm gcloud bash
```
You should now be in the gcloud container
```bash

gcloud init
```
Follow the prompts to log in and set your default project region to us-west1-a

```bash
gcloud auth application-default login
```

#### 1.4. Run migrations
```bash
docker compose run --rm django python manage.py migrate
```

#### 1.5. Create a superuser
```bash
docker compose run --rm django python manage.py createsuperuser
```

#### 1.6. Load development seed data
```bash
docker compose run --rm django python manage.py loaddata dev_seed
```

## 2. Usage


#### 2.1. Start the development server
```bash
docker compose up
```
With the development server running, you'll be able to access the web apps by logging in with these credentials:

        email: admin@admin.com
        password: admin

Your browser may warn you that this password is not secure. You can create another superuser with a more secure password,
if you wish. Simply run the command below and follow the prompts:

```bash
docker compose run --rm django python manage.py createsuperuser 
```

## Contributing
Pull requests are welcome. For major changes, please open an issue first to discuss the change. Please see
CODE_OF_CONDUCT.md for details on our code of conduct.

#### Checks before pushing
CI (`CI / checks`) is required on `develop`, `staging` and `main`. Run the same checks locally first, against a
Postgres database (the dev settings read its host from `POSTGRES_HOST`, default `db`):
```bash
docker compose run --rm django ruff format .
docker compose run --rm django ruff check .
docker compose run --rm django python manage.py check --fail-level WARNING
docker compose run --rm django python manage.py collectstatic --no-input
docker compose run --rm django python manage.py makemigrations --check --dry-run
docker compose run --rm django python manage.py test --noinput
```
`ruff format .` (not `--check`) fixes formatting; commit the result. `ruff check --fix .` fixes what lint can fix
safely. ruff is installed in the dev image only.

#### Python dependencies
Dependencies are listed in `pyproject.toml` and locked in `uv.lock`. Runtime packages go in `dependencies`, and the
`dev` and `browser` groups hold dev tools and Playwright. To change one, install
[uv](https://docs.astral.sh/uv/), run one of these, commit both files, and rebuild the images:
```bash
uv add <package>==<version>
uv add --group dev <package>==<version>
uv lock --upgrade-package <package>    # a dependency of a dependency
```

[![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](code_of_conduct.md)
## License
[MIT License](LICENSE)
