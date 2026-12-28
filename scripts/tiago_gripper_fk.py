#!/usr/bin/env python3
"""Compute gripper_link pose from the copied Tiago URDF and ROS robot state."""

from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models/robots/robot_instances/tiago_robot/tiago.urdf.xacro"


def values(element, name, default):
    return [float(x) for x in element.get(name, default).split()]


def pose_matrix(pose):
    result = np.eye(4)
    result[:3, :3] = Rotation.from_quat([pose.orientation.x, pose.orientation.y,
                                         pose.orientation.z, pose.orientation.w]).as_matrix()
    result[:3, 3] = [pose.position.x, pose.position.y, pose.position.z]
    return result


def relative_error(reference, observed):
    translation = float(np.linalg.norm(reference[:3, 3] - observed[:3, 3]))
    rotation = float(Rotation.from_matrix(reference[:3, :3].T @ observed[:3, :3]).magnitude())
    return translation, rotation


class TiagoGripperFK:
    def __init__(self):
        expanded = subprocess.run(["xacro", str(MODEL)], cwd=MODEL.parent,
                                  text=True, capture_output=True, check=True).stdout
        robot = ET.fromstring(expanded)
        self.limits = {}
        for joint in robot.findall("joint"):
            limit = joint.find("limit")
            if limit is not None and "lower" in limit.attrib and "upper" in limit.attrib:
                self.limits[joint.get("name")] = (float(limit.get("lower")), float(limit.get("upper")))
        by_child = {joint.find("child").get("link"): joint for joint in robot.findall("joint")}
        roots = {link.get("name") for link in robot.findall("link")} - set(by_child)
        if len(roots) != 1:
            raise ValueError(f"expected one Tiago URDF root, found {sorted(roots)}")
        self.root_link = roots.pop()
        chain = []
        link = "gripper_link"
        while link != self.root_link:
            joint = by_child[link]
            chain.append(joint)
            link = joint.find("parent").get("link")
        self.chain = list(reversed(chain))

    def gripper_matrix(self, base_pose, joints):
        transform = pose_matrix(base_pose)
        for joint in self.chain:
            origin = joint.find("origin")
            local = np.eye(4)
            if origin is not None:
                local[:3, :3] = Rotation.from_euler("xyz", values(origin, "rpy", "0 0 0")).as_matrix()
                local[:3, 3] = values(origin, "xyz", "0 0 0")
            transform = transform @ local
            kind = joint.get("type")
            if kind in ("revolute", "continuous", "prismatic"):
                name = joint.get("name")
                if name not in joints:
                    raise KeyError(f"missing robot joint {name} in ROS state")
                axis = np.array(values(joint.find("axis"), "xyz", "1 0 0"))
                motion = np.eye(4)
                if kind == "prismatic":
                    motion[:3, 3] = joints[name] * axis
                else:
                    motion[:3, :3] = Rotation.from_rotvec(joints[name] * axis).as_matrix()
                transform = transform @ motion
        return transform

    def can_in_gripper(self, robot_config, joint_names, can_pose):
        joints = dict(zip(joint_names, robot_config.joints))
        gripper = self.gripper_matrix(robot_config.base, joints)
        return np.linalg.inv(gripper) @ pose_matrix(can_pose)
