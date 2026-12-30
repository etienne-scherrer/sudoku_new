import cv2
import numpy as np
import pytest

from api.sudoku.grid import straighten


def lined_paper(paper, ink):
    image = np.full((600, 600), paper, np.uint8)
    for position in np.linspace(20, 580, 10).astype(int):
        cv2.line(image, (20, position), (580, position), ink, 3)
        cv2.line(image, (position, 20), (position, 580), ink, 3)
    return image


@pytest.mark.parametrize(
    ("paper", "ink"), [(250, 40), (20, 200), (60, 15)], ids=["paper", "dark mode", "dim photo"],
)
def test_straightens_to_dark_lines_on_a_light_ground(paper, ink):
    corners = np.array([[20, 20], [580, 20], [580, 580], [20, 580]], np.float32)

    square = straighten(lined_paper(paper, ink), corners)

    assert square[32, 32] > square[0, 32]
