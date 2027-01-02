# Kitchen sorting ontology

Open **one** file in Protégé. Each is complete, without imports:

- `kitchen_sorting.owl`: classes, properties, rules and scene, without a task state.
- `problem_01_initial.owl`, `problem_02_initial.owl`, `problem_03_initial.owl`: the same, plus the initial state of the matching PDDL problem.
- `problem_04_initial.owl`: the messy kitchen, with the bottle in front of the glass.
- `problem_05_initial.owl`: the same kitchen as Tiago believes it to be, without the fact that the bottle blocks the glass.
- `problem_06_initial.owl`: the messy kitchen with a sponge and two dirty places.
- `problem_07_initial.owl`: the messy kitchen as Tiago imagines it before it looks. The glass counts as empty, and nothing is said about dirt.
- `more_objects.owl`: as `kitchen_sorting.owl`, plus a bottle, a mug, a broken glass and a pot, which are not in the main scene.

[QUERIES.md](QUERIES.md) has five questions in SPARQL, for the course container or Protégé.

The files state material, mass, use, condition and position. HermiT infers the destination of each object, on which counter and in which room it is, the station at the sink, which glass needs emptying, and which object is blocked, fragile or too heavy. `inferred_facts.json` holds its results for the robot, with the reasons in words. Do not edit these files by hand: `scripts/build_ontology.py` writes them together.

See the [design](../docs/ONTOLOGY_DESIGN.md) and the [reasoning tests with pictures](../docs/ONTOLOGY_REASONING_TESTS.md).
