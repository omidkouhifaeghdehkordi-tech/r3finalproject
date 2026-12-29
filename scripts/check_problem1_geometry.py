#!/usr/bin/env python3
"""Check experiment wiring and benchmark fairness, not collision or reachability."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / 'scenarios/kitchen_sorting'
ARM = SCENE / 'problem_01_reference_arm_approach.xml'
RRT = SCENE / 'problem_01_reference_arm_approach_rrt.xml'
BASE = SCENE / 'problem_01_reference_base_route.xml'
BENCHES = [SCENE / 'kitchen_sorting_reference_arm_benchmarking_smoke.xml',
           SCENE / 'kitchen_sorting_reference_arm_benchmarking.xml']


def verify() -> list[str]:
    errors = []
    controls = {}
    for filename in ('tiago_torso_arm.cntr', 'tiago_only_mobile.cntr'):
        path = SCENE / 'controls' / filename
        controls[filename] = {x.get('name') for x in ET.parse(path).findall('./Control')}
    scenes = {}
    for path in (ARM, RRT, BASE):
        tree = ET.parse(path)
        scenes[path.name] = tree
        control_name = Path(tree.find('Controls').get('robot')).name
        active = controls.get(control_name, set())
        query = tree.find('Planner/Queries/Query')
        names = [x.get('name') for x in query.findall('RobotControl')]
        if not names or len(names) != len(set(names)) or set(names) != active:
            errors.append(f'{path.name}: query dimensions differ from active controls')
        for x in query.findall('RobotControl'):
            for attr in ('init', 'goal'):
                try:
                    value = float(x.get(attr))
                    if not 0 <= value <= 1:
                        errors.append(f'{path.name}: {x.get("name")} {attr} outside [0,1]')
                except (TypeError, ValueError):
                    errors.append(f'{path.name}: invalid {attr}')
        if tree.findtext('Planner/Parameters/Name') not in {'omplRRT', 'omplRRTConnect'}:
            errors.append(f'{path.name}: unsupported experiment planner')
        refs = [(x.get('name'), x.get('init'), x.get('goal')) for x in query.findall('RobotControl')]
        scenes[path.name] = (tree, refs)
    arm_tree, arm_query = scenes[ARM.name]
    rrt_tree, rrt_query = scenes[RRT.name]
    if arm_query != rrt_query:
        errors.append('benchmark start/goal differ')
    def planner_params(tree):
        return [(x.get('name'), x.text) for x in tree.findall('Planner/Parameters/Parameter')]
    if planner_params(arm_tree) != planner_params(rrt_tree):
        errors.append('benchmark planner parameters differ beyond planner name')
    def geometry(tree):
        return [(x.tag, x.attrib, ET.tostring(x, encoding='unicode'))
                for x in tree.getroot() if x.tag in {'Robot', 'Obstacle', 'Controls'}]
    if geometry(arm_tree) != geometry(rrt_tree):
        errors.append('benchmark geometry or control differs')
    for bench in BENCHES:
        root = ET.parse(bench).getroot()
        files = {x.get('File') for x in root.findall('Problem')}
        if files != {ARM.name, RRT.name}:
            errors.append(f'{bench.name}: problem set differs')
        if not all((bench.parent / name).is_file() for name in files):
            errors.append(f'{bench.name}: referenced problem missing')
        settings = {x.get('Name'): x.get('Value') for x in root.findall('Parameter')}
        if settings.get('maxTime') != '15.0' or int(settings.get('runCount', 0)) not in (1, 10):
            errors.append(f'{bench.name}: unexpected budget or run count')
    return errors


if __name__ == '__main__':
    issues = verify()
    for issue in issues:
        print('FAIL', issue)
    print(f'Geometry experiment wiring: {"PASS" if not issues else "FAIL"} ({len(issues)} issues)')
    sys.exit(bool(issues))
