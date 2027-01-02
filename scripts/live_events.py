"""Write what happens during a run, one JSON object in each line, for scripts/live_view.py.

The recorder only watches: it asks Kautham for poses between the steps, and changes nothing. The
tree program writes the changes of its nodes to a second file, with the same clock.
"""

import json
import time

from can_transfer_runtime import yaw
from ontology_contract import KINDS, plain_words, spoken_name
from sorting_motions import STATIONS
from test_can1_attachment import Client
from validate_pddl_plan import goals_of, run_steps

POSES_PER_SECOND = 10


class WatchedClient(Client):
    """The usual client, which also tells where Tiago is after every motion."""
    moved = staticmethod(lambda state: None)

    def move(self, controls, label, quiet=False):
        state = super().move(controls, label, quiet)
        self.moved(state)
        return state


class Recorder:
    """Without a file name it writes nothing."""

    def __init__(self, path=None):
        self.out = open(path, "x") if path else None
        self.last_pose, self.last_time = None, 0.

    def write(self, kind, **data):
        if self.out:
            self.out.write(json.dumps({"t": round(time.time(), 3), "kind": kind, **data}) + "\n")
            self.out.flush()

    def start(self, session, trouble):
        """Names, what HermiT found, and what is special in this run."""
        names = {name for fact in session.permissions for name in fact[1:]}
        self.write("start", problem=session.config.problem.stem, trouble=trouble,
                   names={name: spoken_name(name) if kinds_of_things(name) else plain_words(name) for name in sorted(names)},
                   stations={name: STATIONS[name][:2] for name in sorted(names & STATIONS.keys())},
                   reasons={obj: reason for obj, reason in session.reasons.items() if obj in names})

    def plan(self, number, config, steps):
        """The plan, the facts on which it rests, and what every step changes in them."""
        if not self.out:
            return
        states = [run_steps(config.domain, config.problem, steps[:done])[2] for done in range(len(steps) + 1)]
        self.write("plan", number=number, steps=steps, goals=goals_of(config.problem), facts=sorted(states[0]),
                   changes=[[sorted(after - before), sorted(before - after)] for before, after in zip(states, states[1:])])

    def robot(self, client, state, doors):
        """Where the base and the hand are, seen from above."""
        now = time.time()
        if not self.out or not hasattr(client, "joint_names") or now - self.last_time < 1 / POSES_PER_SECOND:
            return
        base = state.config[0].base
        hand = client.fk.gripper_matrix(base, dict(zip(client.joint_names, state.config[0].joints)))[:3, 3]
        turn = base.orientation
        pose = [round(float(x), 3) for x in (base.position.x, base.position.y, yaw((turn.x, turn.y, turn.z, turn.w)), *hand)]
        held = client.object_id if client.attached else ""
        if (pose, held, doors) != self.last_pose:
            self.last_pose, self.last_time = (pose, held, dict(doors)), now
            self.write("pose", robot=pose[:3], hand=pose[3:], held=held, doors=dict(doors))


def kinds_of_things(name):
    """Is this an object that Tiago talks about, and not a place?"""
    return name in KINDS and not KINDS[name][0].endswith("Location")
