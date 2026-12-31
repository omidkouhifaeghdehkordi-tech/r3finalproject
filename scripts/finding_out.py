"""What Tiago finds out about the kitchen while it works, and what follows from it.

A plan rests on facts that may be wrong or unknown. When Tiago looks at a thing, or cannot
reach one, the result is kept here as PDDL facts. If it contradicts the plan, it is a
surprise, and Tiago plans again with the corrected facts. No ROS and no Kautham needed.
"""

from pathlib import Path
import xml.etree.ElementTree as ET

import tamp_config

KITCHENS = tamp_config.CONFIG / "kitchens"
SEEN = {"Glass": ("contents", {"liquid": True, "nothing": False}),
        "Place": ("surface", {"dirty": True, "clean": False})}


class Kitchen:
    """What is really there. It stands in for a camera: ask only when Tiago looks."""

    def __init__(self, which):
        """The name of a file in config/kitchens/, or the path of another one."""
        path = Path(which)
        if not path.suffix:
            path = KITCHENS / f"{which}.xml"
        if not path.is_file():
            raise ValueError(f"no kitchen {which}; available: "
                             f"{', '.join(sorted(file.stem for file in KITCHENS.glob('*.xml')))}")
        self.things = {}
        for node in ET.parse(path).getroot():
            attribute, values = SEEN.get(node.tag, (None, {}))
            if node.get(attribute or "") not in values or not node.get("name"):
                raise ValueError(f"{path.name}: {node.tag} needs a name and one of "
                                 f"{', '.join(f'{attribute}={value}' for value in values) or 'Glass, Place'}")
            self.things[node.tag, node.get("name")] = values[node.get(attribute)]

    def _look(self, kind, name):
        if (kind, name) not in self.things:
            raise ValueError(f"the kitchen file says nothing about {name}")
        return self.things[kind, name]

    def is_full(self, glass):
        return self._look("Glass", glass)

    def is_dirty(self, place):
        return self._look("Place", place)

    def names(self, kind, value=True):
        return {name for (tag, name), found in self.things.items() if tag == kind and found == value}


class Findings:
    """What Tiago found since its last plan."""

    def __init__(self):
        self.true, self.false = set(), set()
        self.goals = set()  # goals that Tiago sets itself
        self.surprise = False

    def blocked(self, front, behind):
        self.true.add(("blocks", front, behind))
        self.false.add(("reachable", behind))
        self.surprise = True

    def glass(self, obj, full, expected_full):
        if full != expected_full:
            state = ("is_empty", obj), ("contains_liquid", obj)
            self.false.add(state[expected_full])
            self.true.add(state[full])
            self.surprise = True

    def place(self, place, dirty, tools):
        """A dirty place is always a surprise. `tools`: {tool: where it belongs}."""
        self.true.add(("dirty" if dirty else "clean", place))
        if dirty:
            self.goals |= {("clean", place), *(("tool_at", tool, home) for tool, home in tools.items())}
            self.surprise = True

    def corrected(self, facts):
        if not self.false <= facts:
            raise ValueError(f"this was already known: {sorted(self.false - facts)}")
        return facts - self.false | self.true
