# Build the frontend
FROM node AS frontend_builder

WORKDIR /app/frontend

COPY ./frontend/package.json ./package.json

RUN npm install

COPY . /app

RUN npm run build

# Install the Python dependencies into /opt/venv
FROM python:3.11-slim-trixie AS python_builder

COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /bin/uv

# The venv lives outside /app, which docker compose mounts over.
# Hash-based .pyc files keep this layer identical between builds.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYC_INVALIDATION_MODE=UNCHECKED_HASH

ARG DJANGO_SETTINGS_MODULE=hl_main.settings.cloud

WORKDIR /app
COPY pyproject.toml uv.lock ./
# Dev images also get the dev tools; stage and prod images don't.
RUN if [ "$DJANGO_SETTINGS_MODULE" = "hl_main.settings.dev" ]; then \
        uv sync --locked --no-cache; \
    else \
        uv sync --locked --no-cache --no-default-groups --group browser; \
    fi

FROM python:3.11-slim-trixie

# Runtime settings module; can be passed as a build-arg (docker build --build-arg).
# No credentials are baked into the image: on Cloud Run, google.auth.default()
# uses the service's runtime service account via the metadata server.
ARG DJANGO_SETTINGS_MODULE=hl_main.settings.cloud

ENV APP_HOME=/app \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    NLTK_DATA=/usr/local/nltk_data
WORKDIR $APP_HOME

COPY --from=python_builder /opt/venv /opt/venv

# Headless Chromium and its system libraries, for resume PDFs and job search.
# Playwright's own Node needs libatomic1, which slim images leave out.
# DejaVu is the fallback font in resumes; without it they wrap differently.
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core libatomic1 && \
    playwright install --with-deps --only-shell chromium && \
    rm -rf /var/lib/apt/lists/*

RUN python -m nltk.downloader stopwords -d $NLTK_DATA

# Copy local code to the container image.
COPY . .
COPY --from=frontend_builder /app/frontend/build ./frontend/build

ENV DJANGO_SETTINGS_MODULE=$DJANGO_SETTINGS_MODULE

# collectstatic needs no secrets or database, so use the build-only settings.
RUN DJANGO_SETTINGS_MODULE=hl_main.settings.build python manage.py collectstatic --no-input

# Run the web service on container startup. Here we use the gunicorn
# webserver, with one worker process and 8 threads.
# For environments with multiple CPU cores, increase the number of workers
# to be equal to the cores available.
# Timeout is set to 0 to disable the timeouts of the workers to allow Cloud Run to handle instance scaling.
CMD exec gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 0 hl_main.wsgi:application
