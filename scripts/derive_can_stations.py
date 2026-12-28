#!/usr/bin/env python3
"""Recompute the task stations from copied university scene data and console calibration."""
from pathlib import Path
import math
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / 'scenarios/kitchen_sorting'


def can_xyz(path: Path, name: str):
    tree = ET.parse(path)
    obs = next(o for o in tree.findall('Obstacle') if o.find('KauthamName').get('name') == name)
    return tuple(float(obs.find('Home').get(axis)) for axis in ('X', 'Y', 'Z'))


reference = can_xyz(ROOT / 'reference/tiago_kitchen_scenario.xml', 'cokecan_2')
pickup_can = can_xyz(ROOT / 'kitchen_sorting_kautham_problem.xml', 'cokecan_1')
control = ET.parse(ROOT / 'reference/controls/tiago_torso_arm.cntr')
values = {d.get('name'): float(d.get('value')) for d in control.findall('./Offset/DOF')}
scene = ET.parse(ROOT / 'reference/tiago_kitchen_scenario.xml')
limits = {d.get('name'): (float(d.get('min')), float(d.get('max')))
          for d in scene.find('Robot').findall('Limits')}
source_x = limits['X'][0] + values['X'] * (limits['X'][1] - limits['X'][0])
source_y = limits['Y'][0] + values['Y'] * (limits['Y'][1] - limits['Y'][0])
# Kautham console verifies X3=0.25 maps to +90 degrees at this source station.
relative_x, relative_y = source_x - reference[0], source_y - reference[1]
pickup_x = pickup_can[0] + relative_y
pickup_y = pickup_can[1] - relative_x
pickup_nx = (pickup_x - limits['X'][0]) / (limits['X'][1] - limits['X'][0])
pickup_ny = (pickup_y - limits['Y'][0]) / (limits['Y'][1] - limits['Y'][0])
# Kautham console resolves source torso controls 0.2->0.07m and 0.9->0.315m.
torso_slope = (0.315 - 0.070) / (0.900 - 0.200)
torso_goal = 0.900 + (pickup_can[2] - reference[2]) / torso_slope
assert math.isclose(pickup_x, .3, abs_tol=1e-9)
assert math.isclose(pickup_y, -.03, abs_tol=1e-9)
assert math.isclose(torso_goal, .885714285714, abs_tol=1e-9)
print(f'pickup base world=({pickup_x:.6f},{pickup_y:.6f},0.005500), yaw=0 deg')
print(f'pickup base controls=({pickup_nx:.9f},{pickup_ny:.9f},0.000000000)')
print(f'recycling base world=({source_x:.6f},{source_y:.6f},0.005500), yaw=90 deg')
print(f'torso grasp goal={torso_goal:.9f}; station distance={math.hypot(pickup_x-source_x,pickup_y-source_y):.3f} m')
