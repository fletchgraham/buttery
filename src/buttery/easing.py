"""Easing curves. Each maps progress p in [0, 1] to eased progress."""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Annotated, Callable, Literal, Union, get_args

from pydantic import AfterValidator

Ease = Literal[
    "linear",
    "in_quad", "out_quad", "in_out_quad",
    "in_cubic", "out_cubic", "in_out_cubic",
    "in_quint", "out_quint", "in_out_quint",
    "in_expo", "out_expo", "in_out_expo",
    "in_out_sine", "out_back", "spring",
]  # fmt: skip
EASE_NAMES: tuple[str, ...] = get_args(Ease)


def _check_bezier(v: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    if not (0.0 <= v[0] <= 1.0 and 0.0 <= v[2] <= 1.0):
        raise ValueError("cubic bezier ease [x1, y1, x2, y2]: x1 and x2 must be between 0 and 1")
    return v


Bezier = Annotated[tuple[float, float, float, float], AfterValidator(_check_bezier)]
EaseSpec = Union[Ease, Bezier]
"""A named ease, or the control points [x1, y1, x2, y2] of a CSS-style cubic bezier."""


def linear(p: float) -> float:
    return p


def in_quad(p: float) -> float:
    return p * p


def out_quad(p: float) -> float:
    return 1.0 - (1.0 - p) ** 2


def in_out_quad(p: float) -> float:
    return 2.0 * p * p if p < 0.5 else 1.0 - (-2.0 * p + 2.0) ** 2 / 2.0


def in_cubic(p: float) -> float:
    return p**3


def out_cubic(p: float) -> float:
    return 1.0 - (1.0 - p) ** 3


def in_out_cubic(p: float) -> float:
    return 4.0 * p**3 if p < 0.5 else 1.0 - (-2.0 * p + 2.0) ** 3 / 2.0


def in_quint(p: float) -> float:
    return p**5


def out_quint(p: float) -> float:
    return 1.0 - (1.0 - p) ** 5


def in_out_quint(p: float) -> float:
    return 16.0 * p**5 if p < 0.5 else 1.0 - (-2.0 * p + 2.0) ** 5 / 2.0


def in_expo(p: float) -> float:
    return 0.0 if p <= 0.0 else 2.0 ** (10.0 * p - 10.0)


def out_expo(p: float) -> float:
    return 1.0 if p >= 1.0 else 1.0 - 2.0 ** (-10.0 * p)


def in_out_expo(p: float) -> float:
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    return 2.0 ** (20.0 * p - 10.0) / 2.0 if p < 0.5 else (2.0 - 2.0 ** (-20.0 * p + 10.0)) / 2.0


def in_out_sine(p: float) -> float:
    return (1.0 - math.cos(math.pi * p)) / 2.0


_BACK = 1.70158  # overshoots by about 10%


def out_back(p: float) -> float:
    """Arrives fast, overshoots about 10%, settles back. One swing, where `spring` rings."""
    q = p - 1.0
    return 1.0 + (_BACK + 1.0) * q**3 + _BACK * q**2


_SPRING_OMEGA = 12.0
_SPRING_ZETA = 0.55
_SPRING_OMEGA_D = _SPRING_OMEGA * math.sqrt(1.0 - _SPRING_ZETA**2)


def spring(p: float) -> float:
    """Underdamped spring settling on 1. Overshoots ~10% then settles."""
    if p >= 1.0:
        return 1.0
    if p <= 0.0:
        return 0.0
    decay = math.exp(-_SPRING_ZETA * _SPRING_OMEGA * p)
    wd = _SPRING_OMEGA_D * p
    return 1.0 - decay * (math.cos(wd) + (_SPRING_ZETA * _SPRING_OMEGA / _SPRING_OMEGA_D) * math.sin(wd))


EASINGS: dict[str, Callable[[float], float]] = {
    "linear": linear,
    "in_quad": in_quad,
    "out_quad": out_quad,
    "in_out_quad": in_out_quad,
    "in_cubic": in_cubic,
    "out_cubic": out_cubic,
    "in_out_cubic": in_out_cubic,
    "in_quint": in_quint,
    "out_quint": out_quint,
    "in_out_quint": in_out_quint,
    "in_expo": in_expo,
    "out_expo": out_expo,
    "in_out_expo": in_out_expo,
    "in_out_sine": in_out_sine,
    "out_back": out_back,
    "spring": spring,
}


def cubic_bezier(x1: float, y1: float, x2: float, y2: float) -> Callable[[float], float]:
    """The CSS `cubic-bezier(x1, y1, x2, y2)` timing function: a curve from (0, 0) to (1, 1)."""
    cx, cy = 3.0 * x1, 3.0 * y1
    bx, by = 3.0 * (x2 - x1) - cx, 3.0 * (y2 - y1) - cy
    ax, ay = 1.0 - cx - bx, 1.0 - cy - by

    def ease(p: float) -> float:
        if p <= 0.0:
            return 0.0
        if p >= 1.0:
            return 1.0
        lo, hi, u = 0.0, 1.0, p
        for _ in range(24):  # x(u) is monotonic for x1, x2 in 0..1: Newton, kept inside a shrinking bracket
            x = ((ax * u + bx) * u + cx) * u - p
            if abs(x) < 1e-9:
                break
            lo, hi = (u, hi) if x < 0.0 else (lo, u)
            slope = (3.0 * ax * u + 2.0 * bx) * u + cx
            u = u - x / slope if slope > 1e-9 else (lo + hi) / 2.0
            if not lo < u < hi:
                u = (lo + hi) / 2.0
        return ((ay * u + by) * u + cy) * u

    return ease


@lru_cache(maxsize=None)
def _bezier(points: tuple[float, float, float, float]) -> Callable[[float], float]:
    return cubic_bezier(*points)


def ease_fn(ease: "str | tuple[float, ...] | list[float]") -> Callable[[float], float]:
    """The curve for an ease name or for bezier control points."""
    if isinstance(ease, str):
        return EASINGS[ease]
    return _bezier(tuple(float(v) for v in ease))  # type: ignore[arg-type]
