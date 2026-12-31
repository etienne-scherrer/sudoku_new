import cv2
import numpy as np
import pytest

from api.sudoku.grid import align, find_grids, straighten


def lined_paper(paper, ink, lines=range(10)):
    image = np.full((600, 600), paper, np.uint8)
    for position in np.linspace(20, 580, 10).astype(int)[list(lines)]:
        cv2.line(image, (20, position), (580, position), ink, 3)
        cv2.line(image, (position, 20), (position, 580), ink, 3)
    return image


def test_finds_a_grid_that_only_shows_the_lines_between_its_boxes():
    corners = find_grids(lined_paper(250, 40, lines=(3, 6)))[0]

    np.testing.assert_allclose(corners, [[20, 20], [580, 20], [580, 580], [20, 580]], atol=6)


@pytest.mark.parametrize("rough", [
    [[20, 20], [580, 20], [580, 640], [20, 640]],
    [[50, 45], [560, 40], [560, 570], [45, 575]],
], ids=["too tall", "too small"])
def test_aligns_rough_corners_with_the_lines(rough):
    page = cv2.copyMakeBorder(lined_paper(250, 40), 0, 100, 0, 100, cv2.BORDER_CONSTANT, value=250)

    corners = align(page, np.array(rough, np.float32))

    np.testing.assert_allclose(corners, [[20, 20], [580, 20], [580, 580], [20, 580]], atol=6)


def test_aligns_with_a_grid_seen_at_an_angle():
    straight = np.array([[20, 20], [580, 20], [580, 580], [20, 580]], np.float32)
    slanted = np.array([[60, 40], [560, 70], [590, 590], [30, 560]], np.float32)
    photo = cv2.warpPerspective(
        lined_paper(250, 40), cv2.getPerspectiveTransform(straight, slanted), (640, 640), borderValue=250,
    )

    corners = align(photo, slanted + np.array([[-15, 10], [15, 10], [10, -10], [-10, 15]], np.float32))

    np.testing.assert_allclose(corners, slanted, atol=8)


@pytest.mark.parametrize(
    ("paper", "ink"), [(250, 40), (20, 200), (60, 15)], ids=["paper", "dark mode", "dim photo"],
)
def test_straightens_to_dark_lines_on_a_light_ground(paper, ink):
    corners = np.array([[20, 20], [580, 20], [580, 580], [20, 580]], np.float32)

    square = straighten(lined_paper(paper, ink), corners)

    assert square[32, 32] > square[0, 32]
