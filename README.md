# Sudoku

A browser-based Sudoku app. Generate easy, medium or hard puzzles, solve them, or scan one from a photo, including digits you already wrote in. When you are stuck, a hint shows where to look, then why, and the digit only if you ask for it.

Live at **[sudoku.etienne-scherrer.ch](https://sudoku.etienne-scherrer.ch)**

## Stack

- **Frontend:** React 19 + Vite, served by nginx
- **Backend:** FastAPI (Python 3.12) + uvicorn, MRV backtracking solver
- **Photo import:** OpenCV and a small digit model, see [training](training/README.md)
- **Infrastructure:** Docker Compose + Traefik (Let's Encrypt TLS)
- **CI/CD:** GitHub Actions — tests on push, SSH deploy on pass

## Project structure

```
api/
├── main.py                   ← FastAPI app + routes
├── reporting.py              ← error reports to GlitchTip
├── requirements.txt
├── sudoku/                   ← Board, Solver, Generator, Importer, hints, levels
└── tests/
src/                          ← React app
.docker/
├── nginx/                    ← multi-stage Dockerfile + nginx config
└── python/                   ← python:3.12-slim
training/                     ← trains the digit model
compose.yml
.github/workflows/
├── tests.yml                 ← JS + Python tests
└── deploy.yml                ← SSH deploy to VPS
```

## Run locally

Requires `compose.override.yml` — see below:

```bash
make build   # http://localhost:8080
```

### compose.override.yml

Create this file locally (it's gitignored, never deployed):

```yaml
services:
  frontend:
    ports:
      - "127.0.0.1:8080:80"

networks:
  traefik:
    external: false
    name: sudoku-traefik-local
```

## Tests

```bash
make test       # both suites
make test-js    # JS only
make test-api   # Python only, inside the backend image
```

## Deploy

Push to `main`. GitHub Actions runs tests then deploys via SSH.

The server needs a checkout of this repository, and GitHub these values:

| Name | Kind | Value |
|---|---|---|
| `SSH_PRIVATE_KEY` | secret | key that may log in to the server |
| `SERVER_HOST` | secret | address of the server |
| `DEPLOY_PATH` | secret | path of the checkout on the server |
| `SERVER_USER` | variable | login on the server |
| `SENTRY_DSN` | variable | GlitchTip project that receives error reports, public by design. Without it nothing is reported |

The workflow connects only to a server with the host key written in `deploy.yml`.
