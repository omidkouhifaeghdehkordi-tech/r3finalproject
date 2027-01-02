#!/usr/bin/env python3
"""Replay a classical STRIPS plan against the PDDL used in this project.

This intentionally supports :typing, :equality, and, not, positive atoms, and
:action-costs with fixed non-negative costs from the problem file. Unsupported
constructs fail explicitly instead of being silently ignored.
"""

import argparse
from pathlib import Path
import re


def read_expr(path: Path):
    source = re.sub(r";[^\n]*", "", path.read_text()).lower()
    tokens = re.findall(r"\(|\)|[^\s()]+", source)
    stack = []
    root = None
    for token in tokens:
        if token == "(":
            node = []
            if stack:
                stack[-1].append(node)
            stack.append(node)
        elif token == ")":
            if not stack:
                raise ValueError(f"unmatched ')' in {path}")
            root = stack.pop()
        elif stack:
            stack[-1].append(token)
        else:
            raise ValueError(f"text outside expression in {path}: {token}")
    if stack or root is None or not isinstance(root, list) or root[0] != "define":
        raise ValueError(f"invalid PDDL expression in {path}")
    return root


def sections(expr):
    return {part[0]: part[1:] for part in expr[2:] if isinstance(part, list)}


def typed(items):
    """Return name -> type for a flat PDDL typed list."""
    result = {}
    pending = []
    index = 0
    while index < len(items):
        token = items[index]
        if token == "-":
            if not pending or index + 1 >= len(items):
                raise ValueError("malformed typed list")
            for name in pending:
                result[name] = items[index + 1]
            pending = []
            index += 2
        else:
            pending.append(token)
            index += 1
    if pending:
        raise ValueError(f"untyped names: {pending}")
    return result


def domain_data(expr):
    if expr[1][0] != "domain":
        raise ValueError("expected domain file")
    data = sections(expr)
    requirements = set(data.get(":requirements", []))
    if not requirements <= {":strips", ":typing", ":equality", ":action-costs"}:
        raise ValueError(f"unsupported requirements: {requirements}")
    types = set(data[":types"])
    signatures = {}
    for predicate in data[":predicates"]:
        signatures[predicate[0]] = list(typed(predicate[1:]).values())
    actions = {}
    for block in expr[2:]:
        if isinstance(block, list) and block[0] == ":action":
            fields = {block[i]: block[i + 1] for i in range(2, len(block), 2)}
            parameters = typed(fields[":parameters"])
            actions[block[1]] = (parameters, fields[":precondition"], fields[":effect"])
    if not actions:
        raise ValueError("domain has no actions")
    return expr[1][1], types, signatures, actions


def function_data(expr):
    """Return function -> argument types. (total-cost) has none."""
    items = sections(expr).get(":functions", [])
    functions = {form[0]: list(typed(form[1:]).values()) for form in items[::3]}
    if items != [part for form in items[::3] for part in (form, "-", "number")]:
        raise ValueError("every function must be a number")
    if functions and functions.get("total-cost") != []:
        raise ValueError("action costs need (total-cost)")
    return functions


def initial_state(problem, objects, signatures, functions):
    """Split :init into its facts and the values of its functions."""
    facts, values = set(), {}
    for form in problem[":init"]:
        if form[0] != "=":
            facts.add(atom(form, {}, objects, signatures))
            continue
        term, number = atom(form[1], {}, objects, functions), form[2]
        if term in values or not number.isdigit():
            raise ValueError(f"expected one non-negative whole number: {form}")
        values[term] = int(number)
    if functions and values.get(("total-cost",)) != 0:
        raise ValueError("(total-cost) must start at 0")
    return facts, values


def atom(form, env, objects, signatures):
    name, *terms = form
    signature = signatures.get(name)
    if signature is None or len(terms) != len(signature):
        raise ValueError(f"unknown predicate or wrong arity: {form}")
    values = tuple(env.get(term, term) for term in terms)
    for value, required in zip(values, signature):
        if objects.get(value) != required:
            raise ValueError(f"type mismatch in {form}: {value} is not {required}")
    return (name, *values)


def holds(form, state, env, objects, signatures):
    if form[0] == "and":
        return all(holds(part, state, env, objects, signatures) for part in form[1:])
    if form[0] == "not":
        return not holds(form[1], state, env, objects, signatures)
    if form[0] == "=":
        return env.get(form[1], form[1]) == env.get(form[2], form[2])
    return atom(form, env, objects, signatures) in state


def effect(form, env, objects, signatures, add, delete):
    if form[0] == "and":
        for part in form[1:]:
            effect(part, env, objects, signatures, add, delete)
    elif form[0] == "increase":
        pass  # action_cost reads these
    elif form[0] == "not":
        delete.add(atom(form[1], env, objects, signatures))
    else:
        add.add(atom(form, env, objects, signatures))


def action_cost(form, env, objects, functions, values):
    """Sum of the (increase (total-cost) ...) effects of one action."""
    if form[0] == "and":
        return sum(action_cost(part, env, objects, functions, values) for part in form[1:])
    if form[0] != "increase":
        return 0
    if form[1] != ["total-cost"] or not isinstance(form[2], list):
        raise ValueError(f"unsupported cost effect: {form}")
    term = atom(form[2], env, objects, functions)
    if term not in values:
        raise ValueError(f"the problem gives no value for {term}")
    return values[term]


def invariants(state, objects):
    robots = [name for name, kind in objects.items() if kind == "robot"]
    movable = [name for name, kind in objects.items() if kind == "movable_object"]
    for robot in robots:
        positions = [fact for fact in state if fact[0] == "robot_at" and fact[1] == robot]
        held = [fact for fact in state if fact[0] in ("holding", "holding_tool") and fact[1] == robot]
        if len(positions) != 1 or len(held) > 1 or (("hand_empty", robot) in state) != (len(held) == 0):
            raise ValueError(f"robot position or gripper invariant failed for {robot}")
    for tool in (name for name, kind in objects.items() if kind == "tool"):
        # At no place: Tiago could not pick it up, see finding_out.py.
        if sum(fact[:2] == ("tool_at", tool) or (fact[0] == "holding_tool" and fact[2] == tool)
               for fact in state) > 1:
            raise ValueError(f"a tool cannot be at two places: {tool}")
    for place in (name for name, kind in objects.items() if kind == "location"):
        if {("dirty", place), ("clean", place)} <= state:
            raise ValueError(f"a place cannot be dirty and clean: {place}")
        if ("place_empty", place) in state and any(fact[0] == "object_at" and fact[2] == place for fact in state):
            raise ValueError(f"a place with an object is not empty: {place}")
    for name in (name for name, kind in objects.items() if kind == "appliance"):
        if (("open", name) in state) == (("closed", name) in state):
            raise ValueError(f"an appliance is either open or closed: {name}")
    for obj in movable:
        count = sum((fact[0] == "object_at" and fact[1] == obj) or
                    (fact[0] == "holding" and fact[2] == obj) for fact in state)
        if count != 1:
            raise ValueError(f"object must be at one location or held once: {obj}")

        full, empty = ("contains_liquid", obj) in state, ("is_empty", obj) in state
        is_glass = not {("glass_storage_candidate", obj), ("dishwasher_candidate", obj)}.isdisjoint(state)
        if full + empty != is_glass:
            raise ValueError(f"a glass is either full or empty, other objects are neither: {obj}")
        if full and any(fact[:2] == ("sorted_at", obj) for fact in state):
            raise ValueError(f"glass stored with liquid in it: {obj}")

        # Only in the domain of the messy kitchen.
        if ("reachable", obj) in state and any(fact[0] == "blocks" and fact[2] == obj for fact in state):
            raise ValueError(f"an object cannot be reachable and blocked: {obj}")

        pending = ("awaiting_classification", obj) in state
        assigned = [fact[2] for fact in state
                    if fact[:2] == ("assigned_destination", obj)]
        completed = [fact[2] for fact in state if fact[:2] == ("sorted_at", obj)]
        if pending + len(assigned) + len(completed) != 1:
            raise ValueError(f"expected exactly one sorting state for {obj}")
        if any(("holding", robot, obj) in state for robot in robots) and not assigned:
            raise ValueError(f"held object lacks a destination assignment: {obj}")
        for loc in assigned + completed:
            valid_role = any((candidate, obj) in state and (station, loc) in state
                             for candidate, station in (
                                 ("recycling_candidate", "recycling_station"),
                                 ("glass_storage_candidate", "glass_storage_station"),
                                 ("dishwasher_candidate", "dishwasher_station"),
                                 ("serving_candidate", "serving_station")))
            if ("valid_destination", obj, loc) not in state or not valid_role:
                raise ValueError(f"invalid sorting destination for {obj}: {loc}")
        if completed and ("object_at", obj, completed[0]) not in state:
            raise ValueError(f"sorted object is not at its verified destination: {obj}")


def run_steps(domain_path: Path, problem_path: Path, lines):
    """Apply steps to the initial state. Return them, their cost, the last state, and a goal check."""
    domain = read_expr(domain_path)
    domain_name, types, signatures, actions = domain_data(domain)
    functions = function_data(domain)
    problem = read_expr(problem_path)
    if problem[1][0] != "problem":
        raise ValueError("expected problem file")
    data = sections(problem)
    if data[":domain"][0] != domain_name:
        raise ValueError("problem references a different domain")
    objects = typed(data[":objects"])
    if not set(objects.values()) <= types:
        raise ValueError("problem uses an undefined type")
    if functions and data.get(":metric") != ["minimize", ["total-cost"]]:
        raise ValueError("expected (:metric minimize (total-cost))")
    state, values = initial_state(data, objects, signatures, functions)
    invariants(state, objects)
    steps, cost = [], 0
    for line in lines:
        line = line.split(";", 1)[0].strip().lower()
        if not line:
            continue
        if not (line.startswith("(") and line.endswith(")")):
            raise ValueError(f"invalid plan line: {line}")
        name, *args = line[1:-1].split()
        if name not in actions:
            raise ValueError(f"unknown action: {name}")
        parameters, precondition, effects = actions[name]
        if len(args) != len(parameters):
            raise ValueError(f"wrong action arity: {line}")
        env = dict(zip(parameters, args))
        for param, kind in parameters.items():
            if objects.get(env[param]) != kind:
                raise ValueError(f"wrong action argument type: {line}, {param}")
        if not holds(precondition, state, env, objects, signatures):
            raise ValueError(f"precondition false at step {len(steps) + 1}: {line}")
        add, delete = set(), set()
        effect(effects, env, objects, signatures, add, delete)
        state = (state - delete) | add
        invariants(state, objects)
        cost += action_cost(effects, env, objects, functions, values) if functions else 1
        steps.append(line)
    return steps, cost, state, holds(data[":goal"][0], state, {}, objects, signatures)


def replay(domain_path: Path, problem_path: Path, plan_path: Path):
    """Return the steps of a valid plan and its cost: the distance, or the number of steps."""
    text = plan_path.read_text()
    steps, cost, _, reached = run_steps(domain_path, problem_path, text.splitlines())
    if not reached:
        raise ValueError("final state does not satisfy goal")
    # Fast Downward writes the cost under the plan.
    written = re.search(r"^; cost = (\d+)", text, re.M)
    if written and int(written.group(1)) != cost:
        raise ValueError(f"the plan file says cost {written.group(1)}, the replay gives {cost}")
    return steps, cost


def goals_of(problem_path: Path):
    """The goals of a problem, as facts."""
    goal = sections(read_expr(problem_path))[":goal"][0]
    return [tuple(part) for part in (goal[1:] if goal[0] == "and" else [goal])]


def with_new_state(problem_path: Path, state, more_goals=(), dropped=()):
    """The text of a problem with other facts in its :init, and with more or fewer goals.

    The distances stay.
    """
    def text(part):
        return f"({' '.join(map(text, part))})" if isinstance(part, list) else part

    lines = []
    for part in read_expr(problem_path)[1:]:
        if part[0] == ":init":
            facts = [list(fact) for fact in sorted(state)] + [form for form in part[1:] if form[0] == "="]
            lines += ["  (:init", *(f"    {text(fact)}" for fact in facts), "  )"]
        elif part[0] == ":goal" and (more_goals or dropped):
            old = goals_of(problem_path)
            goals = [list(goal) for goal in old + [goal for goal in sorted(more_goals) if goal not in old]
                     if goal not in dropped]
            lines += ["  (:goal (and", *(f"    {text(goal)}" for goal in goals), "  ))"]
        else:
            lines.append(f"  {text(part)}")
    return "\n".join(["(define", *lines, ")"]) + "\n"


def validate(domain_path: Path, problem_path: Path, plan_path: Path):
    return replay(domain_path, problem_path, plan_path)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", type=Path)
    parser.add_argument("problem", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        steps, cost = replay(args.domain, args.problem, args.plan)
    except (ValueError, KeyError, IndexError) as exc:
        parser.exit(1, f"INVALID: {exc}\n")
    print(f"VALID: {len(steps)} applicable actions, cost {cost}; goal and invariants satisfied")
