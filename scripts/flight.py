"""The Ion logo's flight, for README's animated image (drawn by `scripts/screenshots.py`).

A small particle simulation, not a filter: the ion comes in from the left and brakes to its place,
a flash flows back along its trail, its head sheds particles that cool from white to violet, then
the image melts, pixel for pixel, into the still logo. Played once, in 2.4 seconds; the draw is
seeded, so the frames are the same at each run.
"""

import itertools
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

type Rgb = tuple[int, int, int]
type Light = tuple[float, float, float]
type Pixels = Sequence[Sequence[Rgb | None]]
type Gradient = Sequence[tuple[float, Light]]

FPS = 20
STEP = 1 / FPS
ARRIVAL, SETTLE, MELT = 1.0, 1.9, 0.45  # seconds: the head in place, the melt starts, it lasts
FRAMES = round((SETTLE + MELT) * FPS)
SEED = 11
START_X, HEAD_X, HEAD_Y, RADIUS = -8.0, 25.5, 5.25, 3.9
DARKEST = 26  # below it a pixel stays empty: the page shows through
GRAIN = 0.75  # width of a particle, in pixels
BLACK: Light = (0.0, 0.0, 0.0)

# Colour of a particle by its age (0 at birth, 1 at its end), of a spark, of the head from its
# centre to its edge.
COOLING: Gradient = (
    (0.0, (200, 245, 255)),
    (0.08, (100, 200, 255)),
    (0.3, (84, 140, 252)),
    (0.55, (115, 72, 238)),
    (0.8, (70, 38, 150)),
    (1.0, (28, 14, 60)),
)
SPARK: Gradient = ((0.0, (255, 255, 255)), (0.5, (140, 230, 255)), (1.0, (110, 80, 240)))
HEAD: Gradient = (
    (0.0, (250, 254, 255)),
    (0.18, (205, 246, 255)),
    (0.5, (118, 222, 255)),
    (0.8, (88, 172, 255)),
    (1.0, (62, 124, 225)),
)
HALO: Light = (60, 120, 255)
FLASH: Light = (150, 225, 255)


def mixed(one: Light, other: Light, share: float) -> Light:
    red, green, blue = (a + (b - a) * share for a, b in zip(one, other, strict=True))
    return red, green, blue


def added(one: Light, other: Light, share: float = 1.0) -> Light:
    red, green, blue = (a + b * share for a, b in zip(one, other, strict=True))
    return red, green, blue


def gradient(stops: Gradient, at: float) -> Light:
    for (start, one), (end, other) in itertools.pairwise(stops):
        if at <= end:
            return mixed(one, other, (at - start) / (end - start))
    return stops[-1][1]


def smooth(at: float) -> float:
    at = min(max(at, 0.0), 1.0)
    return at * at * (3 - 2 * at)


def grain(offset: float) -> float:
    return math.exp(-offset * offset / (2 * GRAIN * GRAIN)) / (GRAIN * math.sqrt(math.tau))


@dataclass
class Particle:
    x: float
    y: float
    speed_x: float
    speed_y: float
    life: float
    size: float
    is_spark: bool = False
    age: float = 0.0


class Flight:
    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self.draw = random.Random(SEED)
        self.particles: list[Particle] = []
        self.time = 0.0
        self.x, self.y = START_X, HEAD_Y
        self.speed = 0.0

    def step(self) -> None:
        self.time += STEP
        progress = min(self.time / ARRIVAL, 1.0)
        x = START_X + (HEAD_X - START_X) * (1 - (1 - progress) ** 3)
        y = HEAD_Y + 0.45 * math.sin(self.time * math.tau / 2.6)
        self.speed, climb = (x - self.x) / STEP, (y - self.y) / STEP
        self.x, self.y = x, y
        self._shed(climb)
        self._move()

    def _shed(self, climb: float) -> None:
        """The trail leaves the whole back of the head and narrows to its axis; a few sparks go
        faster and further."""
        draw = self.draw
        since = self.time - ARRIVAL
        burst = math.exp(-2.2 * since) if since >= 0 else 0.0
        rate = 520 * (1 + 0.8 * burst) * (1 + abs(self.speed) / 35)
        for _ in range(int(rate * STEP + draw.random())):
            angle = draw.uniform(-1.25, 1.25)
            spread = RADIUS * 0.82 * math.sin(angle)
            life = draw.uniform(1.05, 1.55)
            self.particles.append(
                Particle(
                    x=self.x - RADIUS * 0.2 * math.cos(angle) + draw.uniform(-0.4, 0.4),
                    y=self.y + spread,
                    speed_x=0.12 * self.speed - draw.uniform(15.5, 18.5),
                    speed_y=0.3 * climb - spread / life * 0.95,
                    life=life,
                    size=draw.uniform(0.8, 1.15),
                )
            )
        for _ in range(int((7 + 40 * burst) * STEP + draw.random())):
            self.particles.append(
                Particle(
                    x=self.x - RADIUS * 0.6,
                    y=self.y + RADIUS * 0.7 * math.sin(draw.uniform(-1.0, 1.0)),
                    speed_x=0.1 * self.speed - draw.uniform(22, 34),
                    speed_y=draw.uniform(-3.2, 3.2),
                    life=draw.uniform(0.35, 0.75),
                    size=1.0,
                    is_spark=True,
                )
            )

    def _move(self) -> None:
        for particle in self.particles:
            particle.age += STEP
            particle.x += particle.speed_x * STEP
            particle.y += particle.speed_y * STEP
        self.particles = [one for one in self.particles if one.age < one.life]

    def image(self) -> list[list[Rgb | None]]:
        trail, weight, sparks = self._deposit()
        return [
            [
                self._pixel(
                    column, row, trail[row][column], weight[row][column], sparks[row][column]
                )
                for column in range(self.width)
            ]
            for row in range(self.height)
        ]

    def _deposit(self) -> tuple[list[list[Light]], list[list[float]], list[list[Light]]]:
        """Each particle as a soft grain over nine pixels: a smooth wake, without lumps."""
        trail = [[BLACK] * self.width for _ in range(self.height)]
        sparks = [[BLACK] * self.width for _ in range(self.height)]
        weight = [[0.0] * self.width for _ in range(self.height)]
        for one in self.particles:
            age = one.age / one.life
            color = gradient(SPARK if one.is_spark else COOLING, age)
            strength = 0.9 * (1 - age) ** 1.5 if one.is_spark else one.size * (1 - age) ** 0.6
            layer = sparks if one.is_spark else trail
            left, top = math.floor(one.x) - 1, math.floor(one.y) - 1
            for column in range(max(left, 0), min(left + 3, self.width)):
                for row in range(max(top, 0), min(top + 3, self.height)):
                    share = grain(column + 0.5 - one.x) * grain(row + 0.5 - one.y) * strength
                    layer[row][column] = added(layer[row][column], color, share)
                    if not one.is_spark:
                        weight[row][column] += share
        return trail, weight, sparks

    def _pixel(
        self, column: int, row: int, trail: Light, weight: float, spark: Light
    ) -> Rgb | None:
        light = BLACK
        if weight > 0:
            coverage = 1 - math.exp(-weight * 0.32)
            light = added(BLACK, trail, (0.4 + 0.6 * coverage) / weight)
        head, cover = self._head(column, row)
        light = added(mixed(light, head, cover), spark)
        if weight > 0.05 and not cover:
            gap = math.hypot(column + 0.5 - self.x, row + 0.5 - self.y) - RADIUS
            light = added(light, HALO, 0.1 * math.exp(-(max(gap, 0.0) ** 2) / 3))
            light = added(light, FLASH, self._flash(column))
        red, green, blue = (round(min(channel, 255.0)) for channel in light)
        return (red, green, blue) if max(red, green, blue) >= DARKEST else None

    def _head(self, column: int, row: int) -> tuple[Light, float]:
        """The head in this pixel, sampled four by four: its light and the share it covers.
        In flight it stretches along its course."""
        stretch = min(abs(self.speed) / 90, 1) * 0.45
        across, down = RADIUS * (1 + stretch), RADIUS * (1 - stretch * 0.35)
        light, hits = BLACK, 0
        for sample_x, sample_y in itertools.product(range(4), repeat=2):
            distance = math.hypot(
                (column + (sample_x + 0.5) / 4 - self.x) / across,
                (row + (sample_y + 0.5) / 4 - self.y) / down,
            )
            if distance < 1:
                light, hits = added(light, gradient(HEAD, distance)), hits + 1
        if not hits:
            return BLACK, 0.0
        cover = hits / 16
        return added(BLACK, light, (0.6 + 0.4 * cover) / hits), cover

    def _flash(self, column: int) -> float:
        """At the stop the momentum flows back: a flash leaves the head and climbs the trail."""
        progress = (self.time - ARRIVAL) / 0.7
        if not 0 <= progress < 1:
            return 0.0
        front = self.x - RADIUS - 30 * (1 - (1 - progress) ** 2)
        fade = 0.75 * (1 - progress) ** 1.3
        return fade * math.exp(-(((column + 0.5 - front) / 2.4) ** 2))


def melted(live: Pixels, still: Pixels, share: float) -> list[list[Rgb | None]]:
    """The live image melted into the still logo; at 1, the still logo exactly."""
    if share >= 1:
        return [list(row) for row in still]
    melting: list[list[Rgb | None]] = []
    for live_row, still_row in zip(live, still, strict=True):
        line: list[Rgb | None] = []
        for one, other in zip(live_row, still_row, strict=True):
            red, green, blue = map(round, mixed(one or BLACK, other or BLACK, share))
            line.append((red, green, blue) if max(red, green, blue) >= DARKEST else None)
        melting.append(line)
    return melting


def frames(still: Pixels) -> list[list[list[Rgb | None]]]:
    """The flight's images in order; what follows the last one is the still logo."""
    flight = Flight(len(still[0]), len(still))
    images = []
    for _ in range(FRAMES):
        flight.step()
        share = smooth((flight.time - SETTLE) / MELT)
        images.append(melted(flight.image(), still, share))
    return images
