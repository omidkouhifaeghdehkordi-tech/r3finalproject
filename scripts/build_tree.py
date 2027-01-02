#!/usr/bin/env python3
"""Build the main Behavior Tree of a problem from its plan.

  build_tree.py             saved plans -> main trees in scenarios/kitchen_sorting/BTs/
  build_tree.py 2 --replan  plan Problem 2 now and write plan, tree and settings to
                            build/plan_and_go/, for the start scripts
  build_tree.py 2 --replan --problem-file my_problem.pddl

The main tree is a chain: open the scene, one SubTree per step of the plan, check the
goal. Everything the robot decides while it moves is inside these SubTrees, which are
written by hand in sorting_subtrees.xml. With plan_again="yes" in the settings file the
chain gets a second branch: if the facts of the plan turn out to be wrong, plan again and
go on with the new tree. That tree has the same branch, for the next surprise.
"""

import argparse
from pathlib import Path
import re
from textwrap import indent
from xml.sax.saxutils import quoteattr

import tamp_config
from validate_pddl_plan import domain_data, read_expr, replay

SUBTREES = tamp_config.SCENE / "BTs/sorting_subtrees.xml"
OUTPUT = Path(__file__).resolve().parents[1] / "build/plan_and_go"
# The SubTree that carries out each PDDL action.
SUBTREE_OF_ACTION = {
    "classify_for_sorting": "ClassifyTask", "pick_for_sorting": "PickForSortingTask",
    "transport_object": "TransportObjectTask", "return_empty": "ReturnEmptyTask",
    "empty_glass": "EmptyGlassTask", "recycle_can": "RecycleCanTask", "store_glass": "StoreGlassTask",
    "pick_blocking_object": "PickForSortingTask", "recycle_item": "RecycleCanTask",
    "take_sponge": "TakeSpongeTask", "carry_sponge": "TransportObjectTask",
    "wipe_place": "WipePlaceTask", "put_back_sponge": "PutBackSpongeTask",
    "look_into_glass": "LookIntoGlassTask", "look_at_place": "LookAtPlaceTask",
    "open_appliance": "OpenApplianceTask", "close_appliance": "CloseApplianceTask",
    "load_dishwasher": "LoadDishwasherTask",
    "take_out_drink": "TakeOutDrinkTask", "serve_drink": "ServeDrinkTask",
}
# Actions that mean more in the PDDL, but are the same work for the robot.
SAME_WORK = {"pick_blocking_object": "pick_for_sorting", "recycle_item": "recycle_can"}
# PDDL parameter -> port of the SubTree, in the order in which the ports are written.
PORTS = {"?r": "robot", "?o": "object_id", "?t": "object_id", "?a": "object_id", "?to": "destination",
         "?at": "destination", "?from": "source", "?in": "appliance"}
NOTE = "  <!-- Built from the plan by scripts/build_tree.py. Do not edit by hand. -->\n"


def robot_work(domain, steps):
    """[(action, {port: value})]: what the robot has to do in each step of a plan."""
    actions = domain_data(read_expr(domain))[3]
    work = []
    for step in steps:
        action, *arguments = step[1:-1].split()
        values = dict(zip(actions[action][0], arguments))
        work.append((SAME_WORK.get(action, action),
                     {port: values[parameter] for parameter, port in PORTS.items() if parameter in values}))
    return work


def main_tree(domain, steps, tree_id, plan_again=False, open_scene=True):
    """The XML of one main tree, for the steps of a plan that was already checked."""
    lines = ["      <InitializeScenario/>\n"] if open_scene else []
    for action, values in robot_work(domain, steps):
        ports = "".join(f" {port}={quoteattr(value)}" for port, value in values.items())
        lines.append(f'      <SubTree ID="{SUBTREE_OF_ACTION[action]}"{ports}/>\n')
    chain = f'    <Sequence>\n{"".join(lines)}      <VerifyGoal/>\n    </Sequence>\n'
    if plan_again:
        chain = (f'    <Fallback name="plan_again_if_surprised">\n{indent(chain, "  ")}'
                 '      <Sequence>\n        <FoundSurprise/>\n        <PlanAgain/>\n        <RunNewPlan/>\n'
                 '      </Sequence>\n    </Fallback>\n')
    return f'{NOTE}  <BehaviorTree ID="{tree_id}">\n{chain}  </BehaviorTree>\n'


def tree_file(tree, tree_id, subtrees):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<root BTCPP_format="4" main_tree_to_execute="{tree_id}">\n'
            f'  <include path={quoteattr(str(subtrees))}/>\n{tree}</root>\n')


def with_main_tree(config):
    """The tree file of a problem with its main tree built anew. Other trees in it stay."""
    steps, _ = replay(config.domain, config.problem, config.plan)
    tree = main_tree(config.domain, steps, config.tree_id, config.plan_again)
    if not config.tree_file.is_file():
        return tree_file(tree, config.tree_id, SUBTREES.name)
    text = config.tree_file.read_text()
    old = re.compile(rf'(?:{re.escape(NOTE)})?  <BehaviorTree ID="{config.tree_id}">.*?</BehaviorTree>\n', re.S)
    if len(old.findall(text)) != 1:
        raise ValueError(f"{config.tree_file.name}: expected one tree {config.tree_id}")
    return old.sub(lambda _: tree, text)


def plan_and_build(config, problem, folder, open_scene=True):
    """Solve a problem now. Write plan, tree and settings file, and return the settings file.

    A tree that takes over from a running one must not open the scene again.
    """
    from plan_tasks import SHORTEST, solve

    text, steps, cost, *_ = solve(problem, SHORTEST)
    folder.mkdir(parents=True, exist_ok=True)
    plan, tree, settings = (folder / name for name in ("plan.txt", "tree.xml", "tampconfig.xml"))
    plan.write_text(text)
    chain = main_tree(config.domain, steps, config.tree_id, config.plan_again, open_scene)
    tree.write_text(tree_file(chain, config.tree_id, SUBTREES))
    plan_again = ' plan_again="yes"' if config.plan_again else ""
    kitchen = f'    <Kitchen file={quoteattr(str(config.kitchen))} />\n' if config.kitchen else ""
    settings.write_text(f'<?xml version="1.0"?>\n<TampConfig name="plan_and_go">\n'
                        f'    <Scene file={quoteattr(str(config.scene))} rviz={quoteattr(str(config.rviz))} />\n{kitchen}'
                        f'    <Ontology file={quoteattr(str(config.ontology))} />\n'
                        f'    <Domain file={quoteattr(str(config.domain))} />\n'
                        f'    <Problem file={quoteattr(str(problem.resolve()))} />\n'
                        f'    <Plan file={quoteattr(str(plan))} />\n'
                        f'    <BehaviorTree file={quoteattr(str(tree))} id="{config.tree_id}"{plan_again} />\n'
                        f'</TampConfig>\n')
    print(f"New plan for {problem.name}: {len(steps)} steps, {cost / 100:.2f} m of driving")
    print("\n".join(f"  {index:2} {step}" for index, step in enumerate(steps, 1)), flush=True)
    return settings


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("problems", nargs="*", type=int, metavar="PROBLEM", help="default: all")
    parser.add_argument("--replan", action="store_true", help="run the planner instead of using the saved plan")
    parser.add_argument("--problem-file", type=Path, help="with --replan: a changed copy of the PDDL problem")
    args = parser.parse_args()
    if (args.replan and len(args.problems) != 1) or (args.problem_file and not args.replan):
        parser.error("--replan needs one problem number, and --problem-file needs --replan")
    try:
        if args.replan:
            config = tamp_config.load(args.problems[0])
            problem = args.problem_file or config.problem
            if not problem.is_file():
                raise ValueError(f"file not found: {problem}")
            plan_and_build(config, problem, OUTPUT)
            return
        for number in args.problems or tamp_config.available():
            config = tamp_config.load(number, tree_exists=False)
            text = with_main_tree(config)
            config.tree_file.write_text(text)
            print(f"Problem {number}: {config.tree_id} in {config.tree_file.name}")
    except (ValueError, KeyError, RuntimeError) as error:
        parser.exit(1, f"No tree was built: {error}\n")


if __name__ == "__main__":
    main()
