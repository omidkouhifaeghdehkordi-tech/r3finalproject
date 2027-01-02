#!/usr/bin/env python3
"""Make our copy of the course kitchen without the front of the dishwasher and without the fridge.

In the course file the whole kitchen is one mesh, so nothing in it can move. This script leaves
out the triangles that lie completely inside the two boxes below, and changes nothing else. The
parts come back as models of their own: dishwasher_drawer, fridge and fridge_door.
"""

from pathlib import Path
import re

import numpy as np

MODELS = Path(__file__).resolve().parents[1] / "models/obstacles/3D-environments"
COURSE = MODELS / "kitchen/kitchen_simple.dae"
OURS = MODELS / "kitchen_without_doors/kitchen_without_doors.dae"
SCALE = .0254  # the mesh is in inches
# lowest and highest corner in metres
LEFT_OUT = {"front of the dishwasher": ((.520, .900, .095), (.966, .9690, .865)),
            "fridge": ((-1.320, -1.560, -.010), (-.670, -.9195, 1.970))}


def split(text):
    """(text without the triangles in the boxes, {name: how many were left out})"""
    numbers = re.search(r'-mesh-positions-array" count="\d+">([^<]+)<', text)[1]
    points = np.array(numbers.split(), float).reshape(-1, 3) * SCALE
    found = re.search(r'<triangles count="(\d+)">(.*?)<p>([^<]+)</p>', text, re.S)
    indices = np.array(found[3].split(), int).reshape(int(found[1]), 3, -1)
    corners = points[indices[:, :, 0]]
    keep, counts = np.ones(len(corners), bool), {}
    for name, (low, high) in LEFT_OUT.items():
        inside = ((corners >= low) & (corners <= high)).all((1, 2))
        # The side of the counter lies in the same plane as the side of the fridge.
        if name == "fridge":
            inside &= ~((corners[:, :, 1] > -.9205).all(1) & (corners[:, :, 2] > .87).all(1)
                        & (corners[:, :, 2] < .98).all(1))
        keep &= ~inside
        counts[name] = int(inside.sum())
    triangles = f'<triangles count="{keep.sum()}">{found[2]}<p>{" ".join(map(str, indices[keep].ravel()))}</p>'
    return text[:found.start()] + triangles + text[found.end():], counts


if __name__ == "__main__":
    changed, counts = split(COURSE.read_text())
    OURS.write_text(changed)
    print(f"{OURS.name}: left out " + ", ".join(f"{number} triangles of the {name}" for name, number in counts.items()))
