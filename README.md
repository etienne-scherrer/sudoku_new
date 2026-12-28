# Sudoku

A browser-based Sudoku app. Generate puzzles, solve them, or import a photo via OCR.

Live at **[sudoku.etienne-scherrer.ch](https://sudoku.etienne-scherrer.ch)**

## Stack

- **Frontend:** React 19 + Vite, served by nginx
- **Backend:** FastAPI (Python 3.12) + uvicorn, MRV backtracking solver
- **OCR:** tesseract-ocr + pytesseract + opencv for image-to-grid import
- **Infrastructure:** Docker Compose + Traefik (Let's Encrypt TLS)
- **CI/CD:** GitHub Actions — tests on push, SSH deploy on pass

## Project structure

```
api/
├── main.py                   ← FastAPI app + routes
├── requirements.txt
├── sudoku/                   ← Board, Solver, Generator, Importer
└── tests/
src/                          ← React app
.docker/
├── nginx/                    ← multi-stage Dockerfile + nginx config
└── python/                   ← python:3.12-slim + tesseract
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
