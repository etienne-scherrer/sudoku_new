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
make test-api   # Python, inside the backend image
```

## Architecture

nginx proxies `/api/*` → FastAPI backend on `:8000`; all other paths → React SPA.

```
src/              React app (Vite)
api/
├── main.py       FastAPI routes (/api/health, /api/puzzle, /api/puzzle/solve, /api/puzzle/hint, /api/puzzle/import)
└── sudoku/       Board, Solver, Generator, Importer, hints, levels
.docker/
├── nginx/        multi-stage build (node → nginx) + proxy config
└── python/       python:3.12-slim
training/         trains api/sudoku/digits.onnx, never runs in production
compose.yml
compose.override.yml   gitignored — required locally to expose port 8080
```

## Design tokens

Chosen by Etienne on 2026-12-31. Use only these values, through the names in `src/main.css`. Printed digits are set in Archivo and handwritten ones in Kalam, so that a player sees which is which.

```json
{
  "colors": {
    "paper": "#f3f5f4", "sheet": "#ffffff", "ink": "#20242a", "ink-soft": "#5d656e", "line": "#aab0b6",
    "pen": "#243b8f", "pen-dark": "#1a2c6e", "pen-tint": "#dfe4ea", "pen-faint": "#edf0f4",
    "marker": "#ffec80", "marker-light": "#fff7c9", "red-pen": "#c4281c", "red-tint": "#fbe3e0"
  },
  "fonts": ["Archivo Variable", "Kalam"]
}
```

## Gotchas

- **Photo import**: `grid.py` finds the grid, `reader.py` reads the cells with `digits.onnx`, `importer.py` picks the best grid and rotation. `printed.py` corrects printed digits that the model took for handwriting, and `doubts.py` picks the cells that the review highlights. With `corners` in the request, the grid is read from there instead of searched for. A change to `cut_cells` or `standardize` in `reader.py` needs a new training run, because the model was trained on their output.
- **`readOnly` in a scanned grid** means the digit is printed. After the review the frontend locks those cells. `hints.py` solves the puzzle from the `readOnly` digits alone and checks all others against that solution.
- **Every hint has a reason.** Where singles, locked candidates and pairs run out, `hints.py` assumes a wrong digit and follows it to a contradiction. `assumed` and `clash` in the answer are what the board shows in red, and never become part of the grid. Only the hardest puzzles need nested assumptions, and their hint says that the proof is too long to show.
- **The level of a puzzle** is what its hints need (`levels.py`): singles are easy, eliminations medium, an assumption hard. A new hint technique therefore shifts the levels, and with them the time it takes to find a medium or hard puzzle.
- **The API is public**, without a login. nginx limits the requests per visitor (`.docker/nginx/default.conf`), and `compose.yml` caps what the backend can take from the shared server.
- **Error reports** go to one GlitchTip project, tagged `web` (`src/reporting.js`) or `api` (`api/reporting.py`), and carry nothing about the visitor. Only the deploy workflow passes the DSN, so a manual `docker compose up` on the server turns reporting off until the next deploy.
- **`compose.override.yml`** is gitignored and required locally. See README for template.
- **Vite dev server** proxies `/api` to `localhost:8080` (Docker nginx), not directly to the Python process.
