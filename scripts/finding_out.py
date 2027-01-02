"""What Tiago finds out about the kitchen while it works, and what follows from it.

A plan rests on facts that may be wrong or unknown. When Tiago looks at a thing, or cannot
reach one, the result is kept here as PDDL facts. If it contradicts the plan, it is a
surprise, and Tiago plans again with the corrected facts. The same happens if it has to give
an object up. No ROS and no Kautham needed.
"""

from pathlib import Path
import xml.etree.ElementTree as ET

import tamp_config
from plan_tasks import impossible_goals
from validate_pddl_plan import goals_of, with_new_state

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
        self.given_up = set()  # objects that it could not pick up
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

    def place(self, place, dirty, tools, expected=None):
        """A dirty place is a surprise, if there is a tool to clean it. `tools`: {tool: where it belongs}.

        `expected`: whether the facts say that it is dirty, or None if they say nothing.
        """
        if dirty == expected:
            return
        state = ("clean", place), ("dirty", place)
        self.true.add(state[dirty])
        if expected is not None:
            self.false.add(state[expected])
        if dirty and tools:
            self.goals |= {("clean", place), *(("tool_at", tool, home) for tool, home in tools.items())}
            self.surprise = True
        elif expected:
            self.surprise = True  # there is nothing to clean

    def give_up(self, obj):
        self.given_up.add(obj)
        self.surprise = True

    def corrected(self, facts):
        if not self.false <= facts:
            raise ValueError(f"this was already known: {sorted(self.false - facts)}")
        # No new plan may use an object that was given up. Where the facts say what can be
        # reached, it no longer can. In the simple kitchen it is enough to drop its goal.
        # A tool is as good as gone: then the planner finds that nothing can be cleaned. An
        # appliance stays as it is, because Tiago cannot get hold of its handle.
        useless = {fact for fact in facts
                   if fact[0] in ("reachable", "tool_at", "handle_at") and fact[1] in self.given_up}
        return facts - self.false - useless | self.true

    def write_problem(self, problem, facts, path):
        """Write the task from now on to `path`. Return the goals that are out of reach.

        `facts`: what the old plan says about the present moment.
        """
        facts = self.corrected(facts)
        path.write_text(with_new_state(problem, facts, self.goals))
        if not self.given_up:
            return set()
        # Without one object others may be out of reach too. The planner knows which.
        lost = impossible_goals(path) | {goal for goal in goals_of(path) if goal[1] in self.given_up}
        path.write_text(with_new_state(path, facts, dropped=lost))
        return lost


def read_slips(text, names):
    """{object: how many grasps miss} from a text such as "glass=1,can=3".

    Kautham has no friction, so this stands in for a hand that does not get hold of a thing.
    `names`: {word that stands for an object: its name}
    """
    slips = {}
    for part in filter(None, text.replace(" ", "").split(",")):
        name, _, number = part.partition("=")
        if name not in names or not number.isdigit():
            raise ValueError(f"cannot read the slip {part!r}: write, for example, glass=1,can=3; "
                             f"objects: {', '.join(sorted(names))}")
        slips[names[name]] = int(number)
    return slips
