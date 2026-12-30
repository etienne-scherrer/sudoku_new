import base64
import os
from fastapi import FastAPI, File, UploadFile
from pydantic import BaseModel, Field
from typing import Annotated, Literal
from .reporting import start_reporting
from .sudoku.board import Board
from .sudoku.solver import Solver
from .sudoku.generator import Generator
from .sudoku.hints import find_hint
from .sudoku.importer import Importer, SudokuImportError

# Before the app: the SDK only sees routes that are created after it started.
start_reporting(dsn=os.environ.get("SENTRY_DSN"), release=os.environ.get("SENTRY_RELEASE"))

app = FastAPI()


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/puzzle")
def get_puzzle():
    board = Generator().generate()
    return board.to_array()


class Cell(BaseModel):
    value: Annotated[int, Field(ge=0, le=9)] | Literal[""] | None = 0
    readOnly: bool = False


Row = Annotated[list[Cell], Field(min_length=9, max_length=9)]


class GridRequest(BaseModel):
    grid: Annotated[list[Row], Field(min_length=9, max_length=9)]

    def board(self) -> Board:
        return Board.from_array(self.model_dump()["grid"])


@app.post("/api/puzzle/hint")
def get_hint(body: GridRequest):
    return find_hint(body.board())


@app.post("/api/puzzle/solve")
def solve_puzzle(body: GridRequest):
    board = body.board()
    solver = Solver()
    if not solver.solve(board):
        return {"error": "This puzzle cannot be solved."}
    return {"result": board.to_array()}


# Not async: reading a photo takes about a second, which would hold up every other request.
@app.post("/api/puzzle/import")
def import_puzzle(image: UploadFile = File(...)):
    data = image.file.read()
    try:
        scan = Importer().import_image(data)
    except SudokuImportError as e:
        return {"error": str(e)}
    photo = base64.b64encode(scan.photo).decode()
    return {"grid": scan.grid, "photo": f"data:image/jpeg;base64,{photo}"}
