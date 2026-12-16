"""ion-render's port of PyYAML against PyYAML, on random values: `yaml.dump` (the answers file is
written with `to_nice_yaml`) and `yaml.safe_load` (`copier.yml`, answers files).

ion-render (antoine-tena/ion-render) is the template engine meant to replace Copier in ion-repo.
The test runs when ION_RENDER_PROBE names its probe, built by
`cargo build --release --example probe` in ion-render:
`ION_RENDER_PROBE=~/code/Ion/render/ion-render/target/release/examples/probe uv run pytest
tests/test_render_yaml.py`.
"""

import os
import random
import re
from collections.abc import Callable

import pytest
import yaml

pytestmark = pytest.mark.skipif(
    not os.environ.get("ION_RENDER_PROBE"), reason="ION_RENDER_PROBE names no ion-render probe"
)

VALUES = 3000
# `yaml.dump`'s indent and default_flow_style, as `to_nice_yaml` and `to_yaml` call it.
DUMP_OPTIONS = ((4, False), (2, False), (4, None), (2, None))
# Gaps of ion-render's loader, both saphyr-parser's: NEL, LS and PS are no line breaks there (YAML
# 1.2), and it refuses a plain scalar's " -" before a flow indicator.
KNOWN_LOAD_GAPS = re.compile(r"[\x85\u2028\u2029]|\s-[,\]}]")
# Words YAML 1.1 reads as something other than text, and characters it escapes or quotes.
WORDS = (
    "yes", "No", "on", "OFF", "null", "~", "true", "0755", "0x1F", "1_000", "1:30", "1e3",
    "1.5", ".inf", "-.nan", "2026-10-26", "2026-1-2 3:04:05", "<<", "=", "!", "&a", "*b", "-",
    "- x", "?", ": x", "a: b", "a #c", "#c", "x,y", "[a]", "{a}", "'q'", '"q"', "%", "@", "`",
    "|", ">", "---", "...", "é", "日本", "😀", "\u2028", "\x85", "\ufeff", "\x00", "\x07", "\t",
    "\r", "\xa0", "", " ", "  ", "\n", "ion-repo's", "a\\b", "Projet de démonstration.",
    "v0.4.9-197-g546ecbe",
)  # fmt: skip
LETTERS = "abcdefghijklmnop qrstuvwxyz-_.:#'\"\n"
FLOATS = (0.5, 1e16, 1e-5, -2.0, 3.14159, 1e300)
SHOWN = 5


def random_text(rng: random.Random) -> str:
    """Words YAML reads as something other than text, among random letters."""
    pieces = []
    for _ in range(rng.choice((0, 1, 1, 2, 3, 8, 20))):
        if rng.random() < 0.6:
            pieces.append(rng.choice(WORDS))
        else:
            pieces.append("".join(rng.choice(LETTERS) for _ in range(rng.randint(1, 12))))
    return rng.choice((" ", "", "  ", "\n")).join(pieces)


def random_value(rng: random.Random, depth: int = 0) -> object:
    """A value JSON can carry: scalars, then lists and mappings nested four levels at most."""
    draw = rng.random()
    if depth > 3 or draw < 0.5:
        scalars = (None, True, False, rng.randint(-(10**6), 10**6), rng.choice(FLOATS))
        return rng.choice((*scalars, random_text(rng), random_text(rng), random_text(rng)))
    if draw < 0.75:
        return [random_value(rng, depth + 1) for _ in range(rng.randint(0, 4))]
    return {random_text(rng) or "k": random_value(rng, depth + 1) for _ in range(rng.randint(0, 4))}


def mismatches(
    ask: Callable[..., dict[str, str]], value: object, indent: int, default_flow_style: bool | None
) -> list[str]:
    """What ion-render dumps or loads otherwise than PyYAML, for one value."""
    written = yaml.dump(
        value, indent=indent, allow_unicode=True, default_flow_style=default_flow_style
    )
    found = []
    dumped = ask(op="dump", value=value, indent=indent, flow=default_flow_style)
    if dumped.get("ok") != written:
        found.append(f"dump of {value!r} (indent {indent}, {default_flow_style}): {dumped}")
    if not KNOWN_LOAD_GAPS.search(written):
        loaded = ask(op="load", text=written)
        if loaded.get("ok") != repr(yaml.safe_load(written)):
            found.append(f"load of {written!r}: {loaded}")
    return found


def test_ion_render_dumps_and_loads_like_pyyaml(
    ion_render_probe: Callable[..., dict[str, str]],
) -> None:
    rng = random.Random(0)
    found: list[str] = []
    for _ in range(VALUES):
        value = random_value(rng)
        found += mismatches(ion_render_probe, value, *rng.choice(DUMP_OPTIONS))

    assert not found, "\n".join(found[:SHOWN])
