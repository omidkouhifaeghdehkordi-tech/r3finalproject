# Architecture decision notes

> **Early notes from November 2026, kept as a record.** The finished design is in [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md), and the scenario files are listed in the [scenario README](../scenarios/kitchen_sorting/README.md).

The first implementation should use a small MOVE/PICK/PLACE vocabulary with one can and one glass. Keep the PDDL object IDs, Kautham obstacle names, BT ports, and ontology individual IDs aligned through a single documented mapping when authored. The current demo uses `cokecan_1` and `glass_1`, while its PDDL example uses `redcan`; do not copy that mismatch.

Geometry is the constraint on symbolic design. The original query is user-verified, and the custom retract query has a single console solution. The former `cokecan_2` and `glass_2` sites are candidate destinations, not validated placements. Test grasp and placement regions before fixing PDDL goals or BT arguments. The static scene models objects as obstacles; attachment/detachment and object pose updates still require a verified course runtime. Later planner settings should follow benchmark data.

Preserve unchanged upstream files in `reference/`; author scenario files in `scenarios/kitchen_sorting/`. The custom Kautham problem is `kitchen_sorting_kautham_problem.xml`; `kitchen_sorting_benchmarking.xml` is planned. TAMP config and BT XML filenames remain undecided until the official tutorial and runtime are available. No invalid placeholders are used.

