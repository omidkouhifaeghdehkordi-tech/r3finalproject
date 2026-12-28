# Two-person workflow

Person A owns PDDL, ontology, symbolic checks, and those report sections. Person B owns scene, controls, motion planning, benchmark, and those report sections. Both review integration, final test, documentation, and presentation.

Create a GitLab **group** project whose display name is exactly **Final Work** by presentation day. Do not push without permission. Use `main` for reviewed work and short branches such as `a/pddl-first-problem`, `b/tiago-baseline`, `both/bt-integration`. Open merge requests with a concise change summary, validation commands and results, evidence links, and a reviewer from the other person. Merge only after review and a clean check.

Avoid simultaneous edits to shared XML/YAML. Assign one owner per scenario/config file for each milestone, communicate planned field changes before editing, and integrate through small merge requests. Person A may define symbolic IDs while Person B confirms geometric names; both approve the mapping before BT work.

Use lowercase snake_case for authored filenames and symbolic IDs where supported. Preserve upstream `tiago` and Kautham joint/control spelling exactly. Put reference copies in `reference/` and authored files at the scenario level. Keep paths relative, avoid machine-specific directories, and explain intentional parameter changes in the merge request.

Definition of done: an artifact exists, its syntax/static checks pass, its runtime behavior is demonstrated when runtime is required, evidence is stored, and `REQUIREMENTS_MATRIX.md` plus `VALIDATION_LOG.md` are updated. A copied XML is not a validated scene; a planner output is not a BT execution. Each milestone gets a cross-review and a reproduction attempt by the other person.

