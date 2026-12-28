#!/usr/bin/env python3
"""Replay a classical STRIPS plan against the PDDL used in this project.

This intentionally supports :typing, :equality, and, not, and positive atoms.
Unsupported constructs fail explicitly instead of being silently ignored.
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
    if not requirements <= {":strips", ":typing", ":equality"}:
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
    elif form[0] == "not":
        delete.add(atom(form[1], env, objects, signatures))
    else:
        add.add(atom(form, env, objects, signatures))


def invariants(state, objects):
    robots = [name for name, kind in objects.items() if kind == "robot"]
    movable = [name for name, kind in objects.items() if kind == "movable_object"]
    for robot in robots:
        positions = [fact for fact in state if fact[0] == "robot_at" and fact[1] == robot]
        held = [fact for fact in state if fact[0] == "holding" and fact[1] == robot]
        if len(positions) != 1 or len(held) > 1 or (("hand_empty", robot) in state) != (len(held) == 0):
            raise ValueError(f"robot position or gripper invariant failed for {robot}")
    for obj in movable:
        count = sum((fact[0] == "object_at" and fact[1] == obj) or
                    (fact[0] == "holding" and fact[2] == obj) for fact in state)
        if count != 1:
            raise ValueError(f"object must be at one location or held once: {obj}")

        full, empty = ("contains_liquid", obj) in state, ("is_empty", obj) in state
        is_glass = ("glass_storage_candidate", obj) in state
        if full + empty != is_glass:
            raise ValueError(f"a glass is either full or empty, other objects are neither: {obj}")
        if full and any(fact[:2] == ("sorted_at", obj) for fact in state):
            raise ValueError(f"glass stored with liquid in it: {obj}")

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
                                 ("glass_storage_candidate", "glass_storage_station")))
            if ("valid_destination", obj, loc) not in state or not valid_role:
                raise ValueError(f"invalid sorting destination for {obj}: {loc}")
        if completed and ("object_at", obj, completed[0]) not in state:
            raise ValueError(f"sorted object is not at its verified destination: {obj}")


def validate(domain_path: Path, problem_path: Path, plan_path: Path):
    domain_name, types, signatures, actions = domain_data(read_expr(domain_path))
    problem = read_expr(problem_path)
    if problem[1][0] != "problem":
        raise ValueError("expected problem file")
    data = sections(problem)
    if data[":domain"][0] != domain_name:
        raise ValueError("problem references a different domain")
    objects = typed(data[":objects"])
    if not set(objects.values()) <= types:
        raise ValueError("problem uses an undefined type")
    state = {atom(fact, {}, objects, signatures) for fact in data[":init"]}
    invariants(state, objects)
    steps = []
    for line in plan_path.read_text().splitlines():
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
        steps.append(line)
    if not holds(data[":goal"][0], state, {}, objects, signatures):
        raise ValueError("final state does not satisfy goal")
    return steps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", type=Path)
    parser.add_argument("problem", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        steps = validate(args.domain, args.problem, args.plan)
    except (ValueError, KeyError, IndexError) as exc:
        parser.exit(1, f"INVALID: {exc}\n")
    print(f"VALID: {len(steps)} applicable actions; goal and invariants satisfied")
