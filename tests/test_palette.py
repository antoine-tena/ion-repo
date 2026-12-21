"""The logo's colours in what ion-repo prints: titles and choices, never a warning."""

from pathlib import Path

import pytest
from ion_score import ui

from ion_repo import banner, palette, questions


def test_the_colours_are_pixels_of_the_logo() -> None:
    pixels = {pixel for row in banner.LOGO for pixel in row if pixel is not None}

    for color in (palette.CYAN, palette.VIOLET):
        assert tuple(map(int, color.true_color.split(";"))) in pixels
        assert color.palette == banner._ansi256(
            next(p for p in pixels if ";".join(map(str, p)) == color.true_color)
        )


def test_a_title_never_looks_like_a_warning() -> None:
    signs = {ui.FIRE, ui.EMBER, ui.GLOW, ui.MOSS}

    assert not signs & {palette.TITLE, palette.CHOICE, palette.ACCENT}


@pytest.mark.parametrize("module", ["doctor", "fleet", "release", "banner"])
def test_no_section_title_is_left_in_orange(module: str) -> None:
    source = (Path(questions.__file__).parent / f"{module}.py").read_text(encoding="utf-8")

    assert "ui.FIRE, bold=True" not in source.replace('ui.paint("!", ui.FIRE, bold=True)', "")
