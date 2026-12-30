#!/usr/bin/env python3
"""Static source-geometry checks for the trays and for the bottle of the messy kitchen.

This proves model/scene consistency and bounding-box clearance at the recorded
targets. It does not replace Kautham's swept-path collision checks.
"""

import ast
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

from ontology_contract import LOCATIONS
from validate_pddl_plan import read_expr, sections, typed

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "scenarios/kitchen_sorting"
MODEL_DIR = ROOT / "models/obstacles/kitchen_stuff/sorting_containers"
SITES = {"recycling_tray": (1.47, -.58, .9038),
         "glass_storage_tray": (.75, 1.2, .9038)}
LONG_TRAY = "recycling_tray_long"  # stands for recycling_tray in the messy kitchen
LONG_TRAY_SITE = (1.535, -.58, .9038)
BOTTLE = "models/obstacles/kitchen_stuff/bottle/bottle.urdf"
SPONGE = ("models/obstacles/kitchen_stuff/sponge/sponge.urdf", (1.1, -.35, .905))
BOTTLE_START, BOTTLE_TARGET = (1.1, .4, .905), (1.6, -.58, .91)
SIZES = {"recycling_tray": (.18, .18), LONG_TRAY: (.31, .18),
         "glass_storage_tray": (.20, .16)}
COLORS = {"recycling_tray": "0.95 0.30 0.03 1", LONG_TRAY: "0.95 0.30 0.03 1",
          "glass_storage_tray": "0.05 0.35 0.90 1"}
RIM_HEIGHTS = {"recycling_tray": .020, LONG_TRAY: .020, "glass_storage_tray": .012}
GLASS_TARGET = (.75, 1.2, .904)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def vector(text):
    return tuple(float(x) for x in text.split())


def runtime_target():
    source = ast.parse((ROOT / "scripts/can_transfer_runtime.py").read_text())
    for node in source.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TARGET" for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise ValueError("runtime can TARGET not found")


def scene_obstacles(path):
    tree = ET.parse(path)
    result = {}
    for node in tree.findall("./Obstacle"):
        name = node.find("KauthamName").attrib["name"]
        home = node.find("Home")
        pose = (float(home.attrib["X"]), float(home.attrib["Y"]), float(home.attrib["Z"]))
        ref = "models" + node.attrib["obstacle"]
        require((ROOT / ref).is_file(), f"missing model {ref}")
        require(name not in result, f"duplicate obstacle ID {name}")
        result[name] = (ref, pose)
    return result


def box_bounds(center, size):
    return tuple((center[i] - size[i]/2, center[i] + size[i]/2) for i in range(3))


def overlap(a, b):
    return all(a[i][0] < b[i][1] - 1e-6 and b[i][0] < a[i][1] - 1e-6 for i in range(3))


def tray_boxes(name, pose):
    path = MODEL_DIR / (name + ".urdf")
    root = ET.parse(path).getroot()
    require(root.attrib["name"] == name, f"{name} URDF name mismatch")
    require(root.find("./material/color").attrib["rgba"] == COLORS[name],
            f"{name} color differs from reviewed sorting layout")
    links = {e.attrib["name"]: e for e in root.findall("link")}
    require(set(links) == {"base", "rim_west", "rim_east", "rim_south", "rim_north"},
            f"{name} needs bottom and four fixed rim links")
    offsets = {"base": (0., 0., 0.)}
    for joint in root.findall("joint"):
        require(joint.attrib["type"] == "fixed" and joint.find("parent").attrib["link"] == "base",
                f"{name} has nonfixed or nonbase rim")
        child = joint.find("child").attrib["link"]
        offsets[child] = vector(joint.find("origin").attrib["xyz"])
    require(set(offsets) == set(links), f"{name} missing fixed joints")
    boxes = {}
    for link_name, link in links.items():
        visual = link.find("visual")
        collision = link.find("collision")
        require(visual is not None and collision is not None, f"{name}/{link_name} lacks visual/collision")
        visual_size = vector(visual.find("geometry/box").attrib["size"])
        collision_size = vector(collision.find("geometry/box").attrib["size"])
        require(visual_size == collision_size and all(v > 0 for v in collision_size),
                f"{name}/{link_name} visual/collision geometry differs")
        if link_name != "base":
            require(abs(collision_size[2] - RIM_HEIGHTS[name]) < 1e-8,
                    f"{name}/{link_name} rim height changed")
        require(visual.find("material") is not None, f"{name}/{link_name} has no color")
        center = tuple(pose[i] + offsets[link_name][i] for i in range(3))
        boxes[link_name] = box_bounds(center, collision_size)
    require(abs(boxes["base"][0][1] - boxes["base"][0][0] - SIZES[name][0]) < 1e-8,
            f"{name} width differs")
    require(abs(boxes["base"][1][1] - boxes["base"][1][0] - SIZES[name][1]) < 1e-8,
            f"{name} depth differs")
    return boxes


def mesh_bounds(model, home, yaw_quarter_turn=False):
    root = ET.parse(ROOT / model).getroot()
    collision = root.find("./link/collision")
    mesh = collision.find("geometry/mesh")
    scale = vector(mesh.attrib["scale"])
    offset = vector(collision.find("origin").attrib["xyz"])
    path = ROOT / model
    stl = path.parent / mesh.attrib["filename"]
    data = stl.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    require(len(data) == 84 + n*50, f"{stl} is not expected binary STL")
    bounds = [[float("inf"), -float("inf")] for _ in range(3)]
    for triangle in range(n):
        for vertex in range(3):
            xyz = struct.unpack_from("<3f", data, 84 + triangle*50 + 12 + vertex*12)
            local = [xyz[i]*scale[i] + offset[i] for i in range(3)]
            if yaw_quarter_turn:
                local[0], local[1] = -local[1], local[0]
            for axis in range(3):
                value = local[axis] + home[axis]
                bounds[axis][0] = min(bounds[axis][0], value)
                bounds[axis][1] = max(bounds[axis][1], value)
    return tuple(tuple(b) for b in bounds)


def bottle_bounds(home):
    """Bounds of the two upright cylinders, which are the visual and the collision shape."""
    boxes = {}
    for tag in ("visual", "collision"):
        boxes[tag] = []
        for shape in ET.parse(ROOT / BOTTLE).getroot().iter(tag):
            cylinder = shape.find("geometry/cylinder").attrib
            offset = vector(shape.find("origin").attrib["xyz"])
            width, height = 2*float(cylinder["radius"]), float(cylinder["length"])
            boxes[tag].append(box_bounds([home[i] + offset[i] for i in range(3)], (width, width, height)))
    require(boxes["visual"] == boxes["collision"], "bottle visual/collision geometry differs")
    return tuple((min(b[i][0] for b in boxes["visual"]), max(b[i][1] for b in boxes["visual"]))
                 for i in range(3))


def check_messy_kitchen(main_scene, can_final):
    messy = scene_obstacles(SCENE / "kitchen_sorting_messy_kautham_problem.xml")
    require(messy.pop("bottle_1", None) == (BOTTLE, BOTTLE_START), "bottle model/pose changed")
    require(messy.pop("sponge_1", None) == SPONGE, "sponge model/pose changed")
    require(messy.pop("recycling_tray", None) ==
            (f"models/obstacles/kitchen_stuff/sorting_containers/{LONG_TRAY}.urdf", LONG_TRAY_SITE),
            "long tray model/pose changed")
    require(messy == {name: value for name, value in main_scene.items() if name != "recycling_tray"},
            "the other obstacles differ between the two kitchens")
    tray, start, final = tray_boxes(LONG_TRAY, LONG_TRAY_SITE), bottle_bounds(BOTTLE_START), bottle_bounds(BOTTLE_TARGET)
    glass = mesh_bounds(main_scene["glass_1"][0], main_scene["glass_1"][1])
    require(start[0][1] < glass[0][0] and start[1][0] < glass[1][1] and glass[1][0] < start[1][1],
            "the bottle does not stand between the robot and the glass")
    require(not overlap(can_final, final), "can and bottle overlap in the tray")
    for name, box in tray.items():
        require(not overlap(can_final, box) and not overlap(final, box), f"an object cuts the long tray at {name}")
    for obj, bounds in (("can", can_final), ("bottle", final)):
        require(all(tray["base"][i][0] < bounds[i][0] and bounds[i][1] < tray["base"][i][1] for i in (0, 1)),
                f"the {obj} is not completely over the long tray")
    objects = typed(sections(read_expr(SCENE / "pddl/problem_04_messy_kitchen.pddl"))[":objects"])
    require({x for x, t in objects.items() if t == "location"} == LOCATIONS | {"bottle_pickup_area"},
            "problem_04_messy_kitchen.pddl locations changed")
    gap = final[0][0] - can_final[0][1]
    print(f"messy kitchen: bottle {100*(glass[0][0] - start[0][1]):.0f} cm in front of the glass; "
          f"can and bottle {100*gap:.0f} cm apart in the long tray")


def counter_height(x, y):
    kitchen = ET.parse(ROOT / "models/obstacles/3D-environments/kitchen/kitchen.urdf")
    mesh = kitchen.find(".//collision/geometry/mesh")
    scale = vector(mesh.attrib["scale"])
    dae = ET.parse(ROOT / "models/obstacles/3D-environments/kitchen" / mesh.attrib["filename"])
    positions = next(e for e in dae.iter() if e.tag.endswith("float_array") and "positions-array" in e.attrib.get("id", ""))
    values = [float(v) for v in positions.text.split()]
    points = list(zip((v*scale[0] for v in values[0::3]),
                      (v*scale[1] for v in values[1::3]),
                      (v*scale[2] for v in values[2::3])))
    triangles = next(e for e in dae.iter() if e.tag.endswith("triangles"))
    inputs = [e for e in triangles if e.tag.endswith("input")]
    stride = max(int(e.attrib["offset"]) for e in inputs) + 1
    vertex_offset = int(next(e.attrib["offset"] for e in inputs if e.attrib["semantic"] == "VERTEX"))
    indices = [int(v) for v in next(e for e in triangles if e.tag.endswith("}p")).text.split()]
    candidates = []
    for first in range(0, len(indices), 3*stride):
        a, b, c = (points[indices[first + k*stride + vertex_offset]] for k in range(3))
        den = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
        if abs(den) < 1e-12 or den < 0:
            continue
        u = ((b[1]-c[1])*(x-c[0]) + (c[0]-b[0])*(y-c[1]))/den
        v = ((c[1]-a[1])*(x-c[0]) + (a[0]-c[0])*(y-c[1]))/den
        w = 1-u-v
        if min(u, v, w) >= -1e-8:
            z = u*a[2] + v*b[2] + w*c[2]
            if z < 1.0:
                candidates.append(z)
    require(candidates, f"no upward kitchen surface under {(x,y)}")
    return max(candidates)


def main():
    target = runtime_target()
    require(target == (1.47, -.58, .91), "can target differs from tested corner destination")
    gui = scene_obstacles(SCENE / "kitchen_sorting_kautham_problem.xml")
    runtime = scene_obstacles(SCENE / "problem_01_can1_west_gripper_partial_close.xml")
    require(set(gui) == set(runtime) == {"kitchen", "glass_1", "cokecan_1", *SITES},
            "main scene and gripper test scene obstacle IDs differ")
    require(gui == runtime, "main scene and gripper test scene obstacle models/poses differ")
    require(gui["cokecan_1"][1] == (1.1, 0., .905) and
            gui["glass_1"][1] == (1.3, .4, .9), "original object starts changed")
    all_boxes = {}
    for name, expected in SITES.items():
        model, pose = gui[name]
        require(model == f"models/obstacles/kitchen_stuff/sorting_containers/{name}.urdf" and
                pose == expected, f"{name} model/pose differs from reviewed design")
        boxes = tray_boxes(name, pose)
        support = counter_height(pose[0], pose[1])
        gap = boxes["base"][2][0] - support
        require(.0005 < gap < .005, f"{name} bottom intersects/floats far above counter: {gap}")
        print(f"{name}: {SIZES[name]} m bottom, counter={support:.6f} m, underside gap={gap:.6f} m")
        all_boxes[name] = boxes
    can_final = mesh_bounds(gui["cokecan_1"][0], target, yaw_quarter_turn=True)
    can_start = mesh_bounds(gui["cokecan_1"][0], gui["cokecan_1"][1])
    glass_start = mesh_bounds(gui["glass_1"][0], gui["glass_1"][1])
    glass_candidate = mesh_bounds(gui["glass_1"][0], GLASS_TARGET)
    for name, boxes in all_boxes.items():
        for link_name, box in boxes.items():
            require(not overlap(can_final, box), f"final can intersects {name}/{link_name}")
            require(not overlap(can_start, box), f"initial can intersects {name}/{link_name}")
            require(not overlap(glass_start, box), f"initial glass intersects {name}/{link_name}")
            require(not overlap(glass_candidate, box),
                    f"candidate stored glass intersects {name}/{link_name}")
    for a in all_boxes["recycling_tray"].values():
        for b in all_boxes["glass_storage_tray"].values():
            require(not overlap(a, b), "tray collision boxes overlap")
    pddl = SCENE / "pddl"
    for name in ("problem_01_single_can.pddl", "problem_02_mixed_sorting.pddl",
                 "problem_03_alternative_start.pddl"):
        objects = typed(sections(read_expr(pddl / name))[":objects"])
        require({x for x, t in objects.items() if t == "location"} == LOCATIONS,
                f"{name} locations changed")
    print(f"can target: {target}; collision-mesh bottom={can_final[2][0]:.6f} m; "
          f"tray floor top={all_boxes['recycling_tray']['base'][2][1]:.6f} m")
    print(f"glass candidate: {GLASS_TARGET}; collision-mesh bottom={glass_candidate[2][0]:.6f} m; "
          f"tray floor top={all_boxes['glass_storage_tray']['base'][2][1]:.6f} m")
    check_messy_kitchen(gui, can_final)
    print("STATIC PASS: collision trays, messy kitchen, original objects, exact PDDL locations and target AABB clearance")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, ET.ParseError) as error:
        raise SystemExit(f"STATIC FAIL: {error}")
