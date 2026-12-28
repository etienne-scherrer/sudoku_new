# Sudoku

React 19 + Vite frontend, FastAPI (Python 3.12) backend, nginx reverse proxy.

## Commands

```bash
# Docker
make build        # build and start — http://localhost:8080
make start        # start without rebuilding
make stop         # stop
make rebuild      # rebuild images from scratch (--no-cache)
make logs         # tail container logs
make bash         # shell into backend container
make health       # curl /api/health

# Tests
make test       # both suites
make test-js    # JS (vitest)
make test-api   # Python, inside the backend image (needs its Tesseract)
```

## Architecture

nginx proxies `/api/*` → FastAPI backend on `:8000`; all other paths → React SPA.

```
src/              React app (Vite)
api/
├── main.py       FastAPI routes (/api/health, /api/puzzle, /api/puzzle/solve, /api/puzzle/import)
└── sudoku/       Board, Solver, Generator, Importer
.docker/
├── nginx/        multi-stage build (node → nginx) + proxy config
└── python/       python:3.12-slim + tesseract-ocr
compose.yml
compose.override.yml   gitignored — required locally to expose port 8080
```

## Gotchas

- **`API_KEY` env var**: set in `compose.override.yml`; if empty, auth is disabled (fine for local dev).
- **`compose.override.yml`** is gitignored and required locally. See README for template.
- **Vite dev server** proxies `/api` to `localhost:8080` (Docker nginx), not directly to the Python process.
