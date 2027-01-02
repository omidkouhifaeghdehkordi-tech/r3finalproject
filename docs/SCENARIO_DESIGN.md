# Kitchen sorting scene design

Tiago and the supplied kitchen were selected because the reference Tiago problem was loaded and its RRTConnect arm motion was completed by the user. This provides a proven robot model, environment, controls, and query endpoints before task expansion.

The immutable baseline is `scenarios/kitchen_sorting/reference/tiago_kitchen_scenario.xml` with its own `reference/controls/` dependency. The project-specific `scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml` keeps the same Tiago model, kitchen geometry, first can and first glass poses, torso/arm control file, planner and parameters, except for the corrected animation parameter spelling. It removes `cokecan_2` and `glass_2` to reserve their original surface sites as **candidate** recycling and glass-storage regions. No new mesh, arbitrary world position, base pose, or grasp transform was introduced. The object IDs and exact coordinates are in `TASK_MODEL.md`.

The baseline's normalized RRTConnect query moved the torso and seven arm controls from configuration A to B. The custom query reverses those eight endpoints, B to A, to retract the arm toward the reference starting posture after a future approach. The base, wheels, head and fingers remain fixed by `tiago_torso_arm.cntr`. Reversing a completed path is a conservative first custom motion; actual grasping, placement, and navigation are future work. The reference query and custom query are independently launchable.

The source XML used `_Speed_Factor=5`, and the user's successful baseline GUI run reported that this name was unrecognized. The installed Kautham 5.3.0 GUI help and the [Kautham planner tutorial](https://sir.upc.edu/projects/kautham_tutorials/basic/overview/overview.html) spell the animation parameter `_Speed Factor` with a space. Only the project-specific XML was corrected to that supported spelling. This parameter changes animation speed, not the RRTConnect search. The reference remains unchanged.

The one-run Kautham console probe loaded the custom XML and reported an exact collision-checked solution; raw output is in `docs/evidence/kautham/milestone3_single_query_console.txt`. The script preflight also passed. The user subsequently reported that the custom GUI scene loaded and the RRTConnect GetPath/Start Move sequence completed. Codex could not capture a usable visual image in its own session. Distinct destination clearance and grasp reachability remain unverified. See `MILESTONE_3_TEST.md`.

The custom scene is intentionally the **basic** configuration. A cluttered variant should wait until the current scene is visually validated; adding an obstacle now would obscure whether a failure comes from geometry or the task definition.

## Messy kitchen — 30 December 2026

`kitchen_sorting_messy_kautham_problem.xml` is the cluttered variant that the paragraph above postponed. It is a copy of the main scene with three differences, and `scripts/check_sorting_containers.py` checks that there are no others:

| Difference | Where | Why |
| --- | --- | --- |
| A green plastic bottle | `(1.1, 0.4)` on the counter, 12 cm in front of the glass | Tiago's grasp of the glass touches it, so it has to go first |
| The orange tray is 31 cm long instead of 18 cm | Its left edge stays, the right edge moves by 13 cm | Can and bottle stand side by side, 6 cm apart |
| A yellow sponge | `(1.1, -0.35)` on the counter, 35 cm beside the can | Tiago wipes the counter with it in Problem 6, and in Problem 7 if it finds a dirty place. In Problems 4 and 5 it only stands there |

![Problem 4 in the messy kitchen](evidence/behavior_trees/problem_04/rviz_messy_kitchen.png)

The course models have no bottle, so `models/obstacles/kitchen_stuff/bottle/bottle.urdf` is our own: two cylinders, 27 cm high and 6 cm wide. The wide part has the height at which Tiago already grasps the glass, so the bottle is grasped with the same arm pose from a station 20 cm further back. The long tray is our short tray with other numbers. The sponge is a box of our own, 12 × 5 × 8 cm. Its narrow side fits between the fingers, and Tiago holds it like the can.

Before choosing the bottle we tried to use the can as the blocking object. That does not work with our grasps: the hand reaches the can from above and the glass from the front, and either the can is no obstacle, or the hand hits the glass while it takes the can.

The main scene did not change. Problems 1 to 3 use it, the others use the messy one. The settings file of a problem names its scene.

## Kitchen with a dishwasher — 2 January 2027

`kitchen_sorting_serving_kautham_problem.xml` is used by Problem 8. The can, both trays and Tiago are as in the main scene. The glass stands 20 cm nearer to the edge of the counter, the front of the dishwasher is a drawer that can slide, and the fridge is a model of its own. [APPLIANCES.md](APPLIANCES.md#the-scene) explains how it was made.

`kitchen_sorting_drink_kautham_problem.xml` is the same kitchen with a full can of drink in the fridge, for Problem 9.

## Milestone 5A isolated queries

`problem_01_reference_arm_approach.xml` reverses the existing custom retract, using the original can-2 TAMP arm endpoint as a reference-derived raised pose. `problem_01_reference_base_route.xml` uses the upstream `tiago_only_mobile.cntr` and its TAMP counter-to-counter controls, with the arm fixed at the upstream home tuple. Both solved in Kautham console on this custom two-object scene. Neither alters the known-good scene or proves the can-1 PICK/PLACE. The standalone mobile control was copied unchanged from the university Tiago_BT example. See `PROBLEM_01_MOTION_TEST.md` and `GEOMETRIC_FEASIBILITY.md`.

## Milestone 5A.2 task geometry

The original custom XML and its baseline launcher remain unchanged. Independent XMLs now test can-1 approach from a rotated west pickup base, empty-hand travel to the original recycling-side base, and static-can approach at the proposed target. The west base `(0.300,-0.030)` and torso goal `0.885714286` are calculated from the university can-2 topgrasp geometry, then checked by Kautham. The first direct translated pickup base collided with the kitchen; rejected outputs are retained in `docs/evidence/kautham/milestone5a2/`. A visual recycling marker was deferred until contact and placement are verified. See `CAN_TRANSFER_TEST.md`.
