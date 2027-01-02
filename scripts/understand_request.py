#!/usr/bin/env python3
"""Turn a request in words into goals for the planner, with the ontology.

  understand_request.py 9 "bring me something cold to drink"
  understand_request.py 6 "put away everything fragile and wipe the place of the can"
  understand_request.py 9 "put away everything except the glass" --plan

The number is the problem whose kitchen Tiago is in. The start scripts do the same and then run it:
  run_bt_problem9.sh --request "bring me something cold to drink"

There is no language model in it. A request has an action and a description of things. The words of
the description become a class of the ontology, for example MovableObject and FragileItem. HermiT
finds which objects belong to it, and where each of them belongs. These are the goals. What else has
to be done, and in which order, is left to the planner. For a word that is not in the tables below
Tiago says what it understands. Needs owlready2 and Java, which the course image has.
"""

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import re

import tamp_config
from build_tree import plan_and_build
from ontology_contract import KINDS, plain_words, sorting_reasons, sorting_routes, spoken_name
from validate_pddl_plan import goals_of, read_expr, run_steps, sections, with_new_state

FOLDER = Path(__file__).resolve().parents[1] / "build/request"
# Said for politeness, or for a whole sentence of other words.
POLITE = r"\b(please|tiago|hey|hello|(can|could|would|will) you|i (want|would like) you to|for me|now)\b"
SAME_AS = {
    "(tidy|clean)( up)?( the kitchen)?": "put away everything and wipe the counter",
    "do the dishes": "wash the dishes",
    "load the dishwasher": "wash the dishes",
    "i a?m thirsty": "bring me a drink",
}
SPLIT_ACTION = r"\b(put|throw|take|clear) (?!away\b)(.+?) away\b"  # "put the glass away"
# {words: (action, where the object has to belong: a class of places in the ontology)}
ACTIONS = {
    "put away": None, "tidy up": None, "tidy": None, "sort": None, "clear away": None,
    "take away": None,
    "recycle": "RecyclingLocation", "throw away": "RecyclingLocation",
    "wash": "DishwasherLocation",
    "bring me": "ServingLocation", "give me": "ServingLocation", "get me": "ServingLocation",
    "bring": "ServingLocation", "serve": "ServingLocation",
    "wipe": "WIPE", "clean": "WIPE",
}
FOR_THE_GUEST = "ServingLocation"  # these things are not put away
# {words: class expression, as in the DL Query tab of Protégé}. The longest words are tried first.
THINGS = {
    "everything": "", "all things": "", "all objects": "", "objects": "", "things": "",
    "something": "", "anything": "",
    "can": "Can", "cans": "Can", "bottle": "Bottle", "bottles": "Bottle", "drink": "Drink", "to drink": "Drink",
    "drinking glass": "DrinkingGlass", "glass": "DrinkingGlass", "glasses": "DrinkingGlass",
    "dishes": "ReusableItem",
    "fragile": "FragileItem", "light": "LiftableItem", "heavy": "TooHeavyItem", "blocked": "BlockedItem",
    "used": "UsedItem", "unused": "UnusedItem", "cold": "ColdDrink", "full": "ContainsLiquid",
    "broken": "BrokenItem", "intact": "IntactItem", "single-use": "SingleUseItem", "reusable": "ReusableItem",
    "recyclable": "RecyclingCandidate",
    "made of glass": "made_of some GlassMaterial", "made of plastic": "made_of some Plastic",
    "made of metal": "made_of some Metal", "made of aluminium": "made_of value aluminium",
    "plastic": "made_of some Plastic", "metal": "made_of some Metal", "aluminium": "made_of value aluminium",
    "on the island": "located_at value island", "from the island": "located_at value island",
    "in the fridge": "located_at value fridge", "from the fridge": "located_at value fridge",
    "on the sink counter": "located_at value sink_counter",
}
FILLERS = {"the", "a", "an", "all", "that", "which", "is", "are"}
# Places are only for wiping: "the place of the can", or all of them.
PLACE_OF = r"(?:the )?(?:places?|spots?) (?:of|under) (.+)"
ALL_PLACES = r"(?:the )?(?:counter|island|table|places|everything)"


class NotUnderstood(ValueError):
    """Tiago cannot do anything with this request. The text says why."""


@dataclass
class Part:
    """One action with what it is for, in the words of the request."""
    action: str
    kind: str | None  # from ACTIONS
    things: list = field(default_factory=list)  # any of them
    places_of: list = field(default_factory=list)  # the same, for the places of these things
    but_not: list = field(default_factory=list)
    all_places: bool = False

    def verb(self):
        return self.action.removesuffix(" me")

    def descriptions(self):
        return [*self.things, *self.places_of, *self.but_not]


@dataclass
class Understood:
    goals: set
    objects: dict  # {words of a description: (class expression, names of the objects)}
    sentence: str  # what Tiago says about it
    settings: Path | None = None  # of the plan, once there is one


def help_text():
    return (f"\nI understand\n  actions: {', '.join(ACTIONS)}\n  things: {', '.join(THINGS)}\n"
            "  places, to wipe them: the counter, the place of the can\n"
            "  between them: and, then, except")


def listed(words):
    """a, b and c"""
    return ", ".join(words[:-1]) + " and " * (len(words) > 1) + words[-1]


def longest_first(words):
    return sorted(words, key=len, reverse=True)


def expression(words):
    """A description of things as one class expression."""
    rest, parts = f" {words} ", []
    for known in longest_first(THINGS):
        if f" {known} " in rest:
            rest = rest.replace(f" {known} ", "  ", 1)
            if THINGS[known]:
                parts.append(THINGS[known])
    unknown = [word for word in rest.split() if word not in FILLERS]
    if unknown:
        raise NotUnderstood(f"I do not know the word {unknown[0]!r}. {help_text()}")
    if rest == f" {words} ":
        raise NotUnderstood(f"I do not know what {words!r} is. {help_text()}")
    return " and ".join(["MovableObject", *(f"({part})" if " " in part else part for part in parts)])


def pieces_of(request):
    """The request without polite words, cut at every "and", "then" and comma."""
    text = re.sub(r"[^a-z\- ,]", " ", request.lower())
    text = " ".join(re.sub(POLITE, " ", text).split())
    text = re.sub(SPLIT_ACTION, r"\1 away \2", text)
    for piece in re.split(r"(?:\s*(?:\band then\b|\bthen\b|\band\b|,))+\s*", text):
        meaning = next((meaning for words, meaning in SAME_AS.items() if re.fullmatch(words, piece)), piece)
        yield from filter(None, meaning.split(" and "))


def parse(request):
    """The parts of a request. A piece without an action belongs to the one before it."""
    parts, excluding = [], False
    for piece in pieces_of(request):
        action = next((words for words in longest_first(ACTIONS) if f"{piece} ".startswith(f"{words} ")), None)
        if action:
            parts.append(Part(action, ACTIONS[action]))
            piece, excluding = piece[len(action):].strip(), False
        elif not parts:
            raise NotUnderstood(f"I do not know what to do with {piece!r}. {help_text()}")
        part = parts[-1]
        wanted, *unwanted = re.split(r"\s*\b(?:except|but not)\b\s*", piece)
        for words, excluded in ((wanted, excluding), *((other, True) for other in unwanted)):
            if not words:
                continue
            if part.kind == "WIPE":
                place = re.fullmatch(PLACE_OF, words)
                if re.fullmatch(ALL_PLACES, words) and not excluded:
                    part.all_places = True
                    continue
                if not place:
                    raise NotUnderstood(f"I can only {part.action} places, for example the place of the can.")
                words = place[1]
            expression(words)  # stops here if a word is unknown
            (part.but_not if excluded else part.places_of if part.kind == "WIPE" else part.things).append(words)
        excluding = excluding or bool(unwanted)
    for part in parts:
        if not (part.things or part.places_of or part.all_places):
            example = {"WIPE": "the counter", FOR_THE_GUEST: "a drink"}.get(part.kind, "everything")
            raise NotUnderstood(f"What shall I {part.verb()}? For example: {part.action} {example}.")
    if not parts:
        raise NotUnderstood(f"I heard no request. {help_text()}")
    return parts


def find_things(ontology, expressions):
    """{class expression: names of the objects that belong to it}, found by HermiT."""
    from owlready2 import And
    from ontology_reasoning import reasoned

    names = {text: f"Asked{number}" for number, text in enumerate(sorted(expressions), 1)}

    def construct(onto, part):
        """One part of an expression: a class, "property some class" or "property value thing"."""
        *relation, name = part.strip("()").split()
        if onto[name] is None:
            raise AttributeError(name)
        return getattr(onto[relation[0]], relation[1])(onto[name]) if relation else onto[name]

    def define(onto):
        for text, name in names.items():
            try:
                kinds = [construct(onto, part) for part in text.split(" and ")]
            except AttributeError:  # this kitchen has nothing of the kind, so its file has no such class
                continue
            asked = type(onto.MovableObject)(name, (onto.MovableObject,), {})
            asked.equivalent_to = [And(kinds) if len(kinds) > 1 else kinds[0]]

    onto = reasoned(ontology, define)
    return {text: {thing.name for thing in onto.MovableObject.instances()
                   if onto[name] and onto[name] in thing.INDIRECT_is_a}
            for text, name in names.items()}


def understand(config, request, find=find_things):
    """What a request means in the kitchen of this problem. `find` can be replaced in a test."""
    parts = parse(request)
    meaning = {words: expression(words) for part in parts for words in part.descriptions()}
    found = find(config.ontology, set(meaning.values())) if meaning else {}
    facts = {tuple(fact) for fact in sections(read_expr(config.problem))[":init"] if fact[0] != "="}
    place_of = {fact[1]: fact[2] for fact in facts if fact[0] == "object_at"}
    objects = {words: (text, sorted(found[text] & place_of.keys())) for words, text in meaning.items()}
    world = World(config, facts, place_of)
    for part in parts:
        (world.wipe if part.kind == "WIPE" else world.sort)(part, lambda descriptions: {
            obj for words in descriptions for obj in objects[words][1]})
    if not world.goals:
        raise NotUnderstood(" ".join(world.remarks))
    # Whatever Tiago opens on the way, it closes again, and it does not stop with something in its hand.
    world.goals |= {fact for fact in facts if fact[0] in ("closed", "hand_empty")}
    work = listed([pattern.format(listed(things)) for pattern, things in world.work.items()])
    return Understood(world.goals, objects, " ".join([f"I understand. I {work}.", *world.remarks]))


class World:
    """The start of a problem, and what a request asks for in it."""

    def __init__(self, config, facts, place_of):
        self.facts, self.place_of = facts, place_of
        self.routes = sorting_routes(config.ontology.name)
        self.reasons = sorting_reasons(config.ontology.name)
        self.sorted = {fact[1] for fact in facts if fact[0] == "sorted_at"}
        self.to_look_at = {goal[1] for goal in goals_of(config.problem) if goal[0] == "place_seen"}
        self.goals, self.remarks = set(), []
        self.work = {}  # {"take {} to the recycling area": [things]}, for the answer

    def sort(self, part, named):
        chosen = named(part.things) - named(part.but_not)
        if not chosen:
            self.remarks.append(f"I find nothing here that is {' or '.join(map(repr, part.things))}.")
        elsewhere = []
        for obj in sorted(chosen):
            name, (place, *_) = spoken_name(obj), self.routes.get(obj, (None,))
            kind = KINDS[place][0] if place else None
            if obj in self.sorted:
                self.remarks.append(f"The {name} is already where it belongs.")
            elif kind and (kind == part.kind or (not part.kind and kind != FOR_THE_GUEST)):
                self.add(f"take {{}} to the {plain_words(place)}", f"the {name}", ("sorted_at", obj, place))
            else:  # the ontology knows better where it belongs
                elsewhere.append(obj)
        if elsewhere:
            names = listed([f"the {spoken_name(obj)}" for obj in elsewhere])
            self.remarks.append(f"I do not {part.verb()} {names}{' to you' if part.kind == FOR_THE_GUEST else ''}. " + (
                self.reasons[elsewhere[0]] if len(elsewhere) == 1 else "They belong somewhere else."))

    def wipe(self, part, named):
        tools = {("tool_at", *fact[1:]) for fact in self.facts if fact[0] == "tool_at"}
        dirty = {fact[1] for fact in self.facts if fact[0] == "dirty"}
        under = {place: obj for obj, place in self.place_of.items()}
        places = {self.place_of[obj] for obj in named(part.places_of)}
        if part.all_places:
            places |= (dirty | self.to_look_at) & under.keys()
        places -= {self.place_of[obj] for obj in named(part.but_not)}
        if not tools or not places:
            self.remarks.append("There is nothing to wipe here." if tools else "I have no sponge in this kitchen.")
            return
        for place in sorted(places):
            name = f"the place of the {spoken_name(under[place])}"
            if place in dirty:
                self.add("wipe {}", name, ("clean", place), *tools)
            elif place in self.to_look_at:  # if it is dirty, Tiago sets itself the goal to clean it
                self.add("look at {} and wipe what is dirty", name, ("place_seen", place), *tools)
            else:
                self.remarks.append(f"{name[0].upper()}{name[1:]} is not dirty.")

    def add(self, pattern, name, *goals):
        things = self.work.setdefault(pattern, [])
        if name not in things:
            things.append(name)
        self.goals |= set(goals)


def plan(config, understood, folder=FOLDER):
    """Plan for the goals of a request. Complete what Tiago says about it."""
    folder.mkdir(parents=True, exist_ok=True)
    problem = folder / "problem.pddl"
    facts = {tuple(fact) for fact in sections(read_expr(config.problem))[":init"] if fact[0] != "="}
    problem.write_text(with_new_state(config.problem, facts, understood.goals,
                                      dropped=set(goals_of(config.problem)) - understood.goals))
    understood.settings = plan_and_build(config, problem, folder)
    steps = (folder / "plan.txt").read_text().splitlines()
    state = run_steps(config.domain, problem, steps)[2]
    asked = {goal[1] for goal in understood.goals}
    also = [f"take the {spoken_name(fact[1])} to the {plain_words(fact[2])}" for fact in sorted(state - facts)
            if fact[0] == "sorted_at" and fact[1] not in asked]
    if also:
        understood.sentence += f" For that I also have to {listed(also)}."
    (folder / "sentence.txt").write_text(understood.sentence + "\n")
    return understood


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("problem", type=tamp_config.number_or_path, help="number, or path of a settings file")
    parser.add_argument("request", help="for example: put away everything fragile")
    parser.add_argument("--plan", action="store_true", help="plan as well, and build the Behavior Tree")
    args = parser.parse_args()
    try:
        config = tamp_config.load(args.problem)
        understood = understand(config, args.request)
        for words, (text, objects) in understood.objects.items():
            print(f"{words!r} is the class: {text}\n  {', '.join(objects) or 'nothing here'}")
        print("Goals: " + " ".join(f"({' '.join(goal)})" for goal in sorted(understood.goals)))
        if args.plan:
            plan(config, understood)
        print(f"TIAGO SAYS: {understood.sentence}")
    except NotUnderstood as error:
        parser.exit(1, f"TIAGO SAYS: {error}\n")
    except (ValueError, KeyError, RuntimeError) as error:
        parser.exit(1, f"No plan was made: {error}\n")
    except ImportError as error:
        parser.exit(1, f"{error}. This needs owlready2, which the course image has\n")


if __name__ == "__main__":
    main()
