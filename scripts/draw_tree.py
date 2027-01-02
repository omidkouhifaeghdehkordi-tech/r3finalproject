#!/usr/bin/env python3
"""Draw a Behavior Tree as a picture, for the report.

  draw_tree.py                       the pictures of docs/REPORT.md
  draw_tree.py BTs_FILE TREE_ID OUT.png [--expand SUBTREE ...] [--down]

A picture is read from left to right, and children from top to bottom. With --down it is
read from top to bottom, and children from left to right. → is a Sequence and ? a Fallback. A SubTree stays one box. --expand opens it, but only the first time it
appears. Ports that only hand on a variable of the same name are left out. Needs Graphviz (sudo apt install graphviz).
"""

import argparse
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TREES = ROOT / "scenarios/kitchen_sorting/BTs"
PICTURES = ROOT / "docs/evidence/behavior_trees/trees"
REPORT = [  # file, tree, opened SubTrees, down
    ("problem_02_multi_object_sorting.xml", "KitchenSortingProblem2", [], False),
    ("sorting_subtrees.xml", "PickForSortingTask", [], False),
    ("sorting_subtrees.xml", "GraspWithRetries", [], False),
    ("sorting_subtrees.xml", "TransportObjectTask", [], True),
    ("sorting_subtrees.xml", "OpenApplianceTask", ["MoveWithHandle"], False),
    ("sorting_subtrees.xml", "TakeHandle", [], False),
]
CONTROL = {"Sequence": "→", "Fallback": "?", "IfThenElse": "if, then, else",
           "RetryUntilSuccessful": "Retry", "ForceFailure": "Force failure"}
LOOK = {  # fill colour, border colour, shape
    "control": ("#eceff3", "#5b6470", "box"),
    "condition": ("#fff3d6", "#a66f00", "ellipse"),
    "action": ("#dcebfb", "#1f5fa8", "box"),
    "subtree": ("#e3f4e6", "#2e7d3b", "box"),
}


def condition_names():
    """The conditions, from the program that registers them."""
    text = (ROOT / "scripts/bt_runtime/main.cpp").read_text()
    lists = re.findall(r"for \(const std::string id : \{(.*?)\}\)\s*factory\.registerNodeType<(\w+)>", text, re.S)
    return {name for names, kind in lists if kind == "StageCondition" for name in re.findall(r'"(\w+)"', names)}


def load(path):
    """{tree id: element} of a file and of the files that it includes."""
    root, trees = ET.parse(path).getroot(), {}
    for include in root.iter("include"):
        trees.update(load(path.parent / include.get("path")))
    trees.update({tree.get("ID"): tree for tree in root.iter("BehaviorTree")})
    return trees


def ports(node):
    """The ports that say something about this node, as short lines."""
    shown = {key: value for key, value in node.attrib.items()
             if key not in ("ID", "name", "robot") and value and value != f"{{{key}}}"}
    route = [shown.pop(key, None) for key in ("source", "destination")]
    lines = []
    if {"planner", "range", "max_time"} <= shown.keys():
        lines.append(f'{shown.pop("planner").removeprefix("ompl")}, Range {shown.pop("range")}, {shown.pop("max_time")} s')
    if "num_attempts" in shown:
        lines.append(f'up to {shown.pop("num_attempts")} times')
    lines += [value.strip("{}") for value in shown.values()]
    if any(route):
        lines.append(" → ".join(filter(None, route)) if all(route) else ("from " if route[0] else "to ") + (route[0] or route[1]))
    return lines


def dot(trees, tree_id, expand, down):
    conditions, closed, out = condition_names(), set(expand), []

    def box(kind, title, lines=(), extra=""):
        fill, edge, shape = LOOK[kind]
        text = f'<br/><font point-size="9">{", ".join(lines)}</font>' if lines else ""
        style = "filled,rounded" if shape == "box" else "filled"
        out.append(f'n{len(out)} [label=<<b>{title}</b>{text}>, shape={shape}, style="{style}", '
                   f'fillcolor="{fill}", color="{edge}"{extra}{", margin=0.02" if shape == "ellipse" else ""}];')
        return f"n{len(out) - 1}"

    def draw(node):
        name = node.get("ID") if node.tag == "SubTree" else node.tag
        if node.tag == "SubTree":
            me = box("subtree", name, ports(node), ", penwidth=2")
            children = [trees[name][0]] if name in closed else []
            closed.discard(name)
        else:
            kind = "control" if node.tag in CONTROL else "condition" if name in conditions else "action"
            title = CONTROL.get(name, name)
            if kind == "action" and node.get("name"):
                title += f' "{node.get("name").replace("_", " ")}"'
            me, children = box(kind, title, ports(node)), list(node)
        for child in children:
            edge = f"{me} -> {draw(child)};"
            out.append(edge)
        return me

    top = box("subtree", tree_id, (), ", penwidth=2")
    first = draw(trees[tree_id][0])
    start, end = "sn" if down else "ew"
    return "\n".join(["digraph {", f'rankdir={"TB" if down else "LR"};', 'ordering=out; nodesep=.09; ranksep=.28; bgcolor=white;',
                      'node [fontname="DejaVu Sans", fontsize=11, margin="0.10,0.045", height=.1, width=.1];',
                      f'edge [color="#5b6470", arrowsize=.6, tailport={start}, headport={end}];',
                      *out, f"{top} -> {first};", "}"])


def picture(path, tree_id, expand, down, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["dot", "-Tpng", "-Gdpi=150", "-o", output], input=dot(load(path), tree_id, expand, down),
                   text=True, check=True)
    print(f"{tree_id}: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("tree", nargs="?")
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--expand", nargs="*", default=[], metavar="SUBTREE")
    parser.add_argument("--down", action="store_true")
    args = parser.parse_args()
    if args.output:
        picture(args.file, args.tree, args.expand, args.down, args.output)
    elif args.file:
        parser.error("give the file, the tree and the name of the picture, or nothing")
    else:
        for file, tree, opened, down in REPORT:
            picture(TREES / file, tree, opened, down, PICTURES / f"{tree}.png")
