from pathlib import Path

import pytest

from api.sudoku.importer import Importer, SudokuImportError

FIXTURES = Path(__file__).parent / "fixtures"

# Transcribed by eye from the photos (0 = empty).
PHOTOS = {
    "newspaper-tilted.png": [
        "400038009",
        "001000000",
        "000070030",
        "300207000",
        "602080905",
        "000501007",
        "050010000",
        "000000700",
        "100420006",
    ],
    "newspaper-framed.png": [
        "039100000",
        "408060002",
        "200580700",
        "800000000",
        "020009000",
        "306000049",
        "000010030",
        "040300008",
        "700000400",
    ],
}


@pytest.mark.parametrize("photo", PHOTOS)
def test_reads_every_digit_from_a_newspaper_photo(photo):
    board = Importer().import_image((FIXTURES / photo).read_bytes())

    rows = ["".join(str(board.get_value(r, c)) for c in range(9)) for r in range(9)]
    assert rows == PHOTOS[photo]


@pytest.mark.parametrize("data", [b"", b"not an image"])
def test_rejects_data_that_is_not_an_image(data):
    with pytest.raises(SudokuImportError):
        Importer().import_image(data)
