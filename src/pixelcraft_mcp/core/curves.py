"""Quadratic and cubic Bezier rasterization."""

from __future__ import annotations

import math
from typing import List, Optional, Tuple


def bezier_points(
    p0: Tuple[int, int],
    c1: Tuple[int, int],
    p1: Tuple[int, int],
    c2: Optional[Tuple[int, int]] = None,
    steps: Optional[int] = None,
) -> List[Tuple[int, int]]:
    """Sample a quadratic (c2=None) or cubic Bezier into integer pixel points.

    Step count defaults to the control-polygon length so long curves stay
    smooth and short ones stay cheap. Consecutive duplicates are dropped;
    callers should connect the returned points with straight segments so the
    stroke has no gaps.
    """
    pts_in = [p0, c1] + ([c2] if c2 else []) + [p1]
    if steps is None:
        length = sum(
            math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts_in, pts_in[1:])
        )
        steps = max(8, min(512, int(length * 1.5)))

    out: List[Tuple[int, int]] = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        if c2 is None:
            x = u * u * p0[0] + 2 * u * t * c1[0] + t * t * p1[0]
            y = u * u * p0[1] + 2 * u * t * c1[1] + t * t * p1[1]
        else:
            x = (u ** 3 * p0[0] + 3 * u * u * t * c1[0]
                 + 3 * u * t * t * c2[0] + t ** 3 * p1[0])
            y = (u ** 3 * p0[1] + 3 * u * u * t * c1[1]
                 + 3 * u * t * t * c2[1] + t ** 3 * p1[1])
        pt = (round(x), round(y))
        if not out or pt != out[-1]:
            out.append(pt)
    return out
