# Kitchen sorting ontology

Open **one** file in Protégé. Each is complete, without imports:

- `kitchen_sorting.owl`: classes, properties, rules and scene, without a task state.
- `problem_01_initial.owl`, `problem_02_initial.owl`, `problem_03_initial.owl`: the same, plus the initial state of the matching PDDL problem.

The files state material, use and position. HermiT infers the destination of the can and the glass, the station at the sink, and which glass needs emptying. `inferred_facts.json` holds its results for the robot. Do not edit these files by hand: `scripts/build_ontology.py` writes them together.

See the [design](../docs/ONTOLOGY_DESIGN.md) and the [reasoning tests with pictures](../docs/ONTOLOGY_REASONING_TESTS.md).
