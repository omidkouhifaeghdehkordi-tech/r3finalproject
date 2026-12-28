# Kitchen sorting ontology

Open **one** standalone RDF/XML OWL 2 file in Protégé:

- `kitchen_sorting.owl`: shared schema and scene individuals, without PDDL initial-state facts.
- `problem_01_initial.owl`, `problem_02_initial.owl`, `problem_03_initial.owl`: independent complete copies of the schema plus initial facts from the matching PDDL problem. Candidate facts correspond to HermiT entailments from each snapshot’s permissions and station roles. No network imports are required.

HermiT inferred `RecyclingCandidate(cokecan_1)` in all three snapshots and `GlassStorageCandidate(glass_1)` in Problems 2 and 3. Candidate membership is **not asserted**. See [design](../docs/ONTOLOGY_DESIGN.md), [reasoning tests and Protégé instructions](../docs/ONTOLOGY_REASONING_TESTS.md), and `scripts/validate_ontology.py`.

`evidence/` is reserved for genuine Protégé screenshots. No screenshots are committed yet. The `kitchen` individual denotes the single composite Kautham kitchen mesh; separate sink/cabinet/counter individuals are not supported by the scene file. Milestone 8A adds the two real tray obstacles as `KitchenFixture` individuals. Their `marksLocation` relations identify the existing PDDL destinations without adding symbolic locations.

