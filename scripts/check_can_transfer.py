#!/usr/bin/env python3
"""Check the source-derived Tiago transfer probes; no geometric success claim."""
from pathlib import Path
import math
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / 'scenarios/kitchen_sorting'
FILES = {
    'pickup-arm': 'problem_01_can1_west_arm_approach.xml',
    'pickup-retreat-unattached': 'problem_01_can1_west_arm_retreat_unattached.xml',
    'base-empty': 'problem_01_pickup_west_to_recycling_base_empty.xml',
    'place-static': 'problem_01_recycling_static_can_arm_approach.xml',
    'place-retreat-static': 'problem_01_recycling_static_can_arm_retreat.xml',
    'gripper-partial': 'problem_01_can1_west_gripper_partial_close.xml',
    'gripper-full-collision': 'problem_01_can1_west_gripper_closure_probe.xml',
}


def query(tree):
    return {n.get('name'): (float(n.get('init')), float(n.get('goal')))
            for n in tree.findall('Planner/Queries/Query/RobotControl')}


def check():
    errors = []
    trees = {key: ET.parse(SCENE / name) for key, name in FILES.items()}
    for key, tree in trees.items():
        ref = tree.find('Controls').get('robot')
        controls = ET.parse(SCENE / ref.lstrip('/'))
        active = {n.get('name') for n in controls.findall('./Control')}
        q = query(tree)
        if set(q) != active or len(q) != len(tree.findall('Planner/Queries/Query/RobotControl')):
            errors.append(f'{key}: active controls/query mismatch')
        for name, pair in q.items():
            if any(not 0 <= value <= 1 for value in pair):
                errors.append(f'{key}: {name} outside normalized limits')
    pickup_control = ET.parse(SCENE / 'controls/tiago_torso_arm_can1_west.cntr')
    offsets = {x.get('name'): float(x.get('value')) for x in pickup_control.findall('./Offset/DOF')}
    for name, expected in {'X': .55, 'Y': .495, 'X3': 0}.items():
        if not math.isclose(offsets[name], expected, abs_tol=1e-9):
            errors.append(f'pickup base {name} changed')
    pickup = query(trees['pickup-arm'])
    retreat = query(trees['pickup-retreat-unattached'])
    if any((end, start) != retreat.get(name) for name, (start, end) in pickup.items()):
        errors.append('pickup retreat no longer reverses pickup approach')
    place = query(trees['place-static'])
    place_retreat = query(trees['place-retreat-static'])
    if any((end, start) != place_retreat.get(name) for name, (start, end) in place.items()):
        errors.append('place retreat no longer reverses place approach')
    base = query(trees['base-empty'])
    if base != {'tiago_x': (.55, .7), 'tiago_y': (.495, .3), 'tiago_rz': (0., .25)}:
        errors.append('task base route changed')
    for key, expected in [('pickup-arm', (1.1, 0., .905)), ('place-static', (1.17, -.4, .91))]:
        can = next(x for x in trees[key].findall('Obstacle') if x.find('KauthamName').get('name') == 'cokecan_1')
        pose = can.find('Home')
        if tuple(float(pose.get(n)) for n in ('X', 'Y', 'Z')) != expected:
            errors.append(f'{key}: can pose changed')
    if query(trees['gripper-partial'])['gripper_finger_joint'] != (1., .5):
        errors.append('partial-finger query changed')
    if query(trees['gripper-full-collision'])['gripper_finger_joint'] != (1., 0.):
        errors.append('full-finger collision probe changed')
    return errors


if __name__ == '__main__':
    errors = check()
    for error in errors:
        print('FAIL', error)
    print(f'Can transfer wiring: {"PASS" if not errors else "FAIL"} ({len(errors)} issues); no Kautham execution inferred')
    sys.exit(bool(errors))
