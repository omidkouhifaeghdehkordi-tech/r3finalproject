#!/usr/bin/env python3
"""Optional URDF FK check for the measured upstream can-2 gripper pose.

Requires the existing ROS xacro, NumPy, and SciPy tools. The joint values below
are the Kautham-resolved goal state in the Milestone 5A reference arm console log.
"""
from pathlib import Path
import math
import subprocess
import xml.etree.ElementTree as ET

try:
    import numpy as np
    from scipy.spatial.transform import Rotation
except ImportError as exc:
    raise SystemExit('NumPy/SciPy unavailable; install only when this optional FK check is needed') from exc

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'models/robots/robot_instances/tiago_robot/tiago.urdf.xacro'
try:
    completed = subprocess.run(['xacro', str(MODEL)], cwd=MODEL.parent,
                               check=True, capture_output=True, text=True)
except (FileNotFoundError, subprocess.CalledProcessError) as exc:
    raise SystemExit('xacro failed; source ROS 2 Jazzy and check the copied model') from exc
robot = ET.fromstring(completed.stdout)
by_child = {joint.find('child').get('link'): joint for joint in robot.findall('joint')}
chain = []
link = 'gripper_link'
while link != 'base_link':
    joint = by_child[link]
    chain.append(joint)
    link = joint.find('parent').get('link')
chain.reverse()
resolved = {
    'torso_lift_joint': .315,
    'arm_1_joint': 1.3744467859455345,
    'arm_2_joint': .9045168848460614,
    'arm_3_joint': -.3691371367968004,
    'arm_4_joint': 1.174170254279185,
    'arm_5_joint': 1.3613568165555767,
    'arm_6_joint': -1.1026990214100174,
    'arm_7_joint': .20943951023931953,
}
T = np.eye(4)
T[:3, :3] = Rotation.from_euler('z', math.pi / 2).as_matrix()
T[:3, 3] = [1.2, -1.2, .0055]
for joint in chain:
    origin = joint.find('origin')
    A = np.eye(4)
    if origin is not None:
        A[:3, :3] = Rotation.from_euler('xyz', [float(v) for v in origin.get('rpy', '0 0 0').split()]).as_matrix()
        A[:3, 3] = [float(v) for v in origin.get('xyz', '0 0 0').split()]
    T = T @ A
    kind = joint.get('type')
    if kind in ('revolute', 'continuous', 'prismatic'):
        value = resolved[joint.get('name')]
        axis = np.array([float(v) for v in joint.find('axis').get('xyz').split()])
        M = np.eye(4)
        if kind == 'prismatic':
            M[:3, 3] = value * axis
        else:
            M[:3, :3] = Rotation.from_rotvec(value * axis).as_matrix()
        T = T @ M
source = T[:3, 3]
relative = source - np.array([1.17, -.4, .91])
rotated = np.array([relative[1], -relative[0], relative[2]])
target = np.array([1.1, 0, .905]) + rotated
print('source gripper_link world XYZ:', np.round(source, 6))
print('source relative to can-2 XYZ:', np.round(relative, 6))
print('west target relative to can-1 XYZ:', np.round(rotated, 6))
print('west target gripper_link world XYZ:', np.round(target, 6))
