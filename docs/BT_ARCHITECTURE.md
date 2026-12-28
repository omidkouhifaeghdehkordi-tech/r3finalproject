# Executable Behavior Tree architecture

The two problem trees include the same sorting subtrees and use one `StageSession` per execution. BehaviorTree.CPP 4.11 stateful nodes send robot, object and location ports over a Unix socket to the ROS stage server. Nodes remain `RUNNING` during Kautham operations and return the checked result. The server validates the saved plan and matches each tick against the next action before advancing the cursor.

The classification node commits a destination to the session. Pick, loaded transport and placement require the same assignment. `RecycleCanTask` and `StoreGlassTask` share placement checks and pre-motion planning, then invoke separate manipulation stages. Both consume their assignment only after a successful release and pose check. `VerifyGoal` checks the resulting completed assignments against the PDDL goals and re-queries the objects.

Problem 2 uses one ROS client and one Kautham scene. Its empty return begins from the actual can postrelease state. The can is checked throughout the return, after loaded glass navigation, after glass placement and at the final goal.

Existing arm and base replay retain collision checks, rigid-transform verification and restoration after planning queries. Glass placement can try Range 0.10/30 s and 0.05/60 s, followed by one 0.10/90 s attempt. Only the pre-motion plan stage is under the BT retry decorator. `--inject-place-plan-failure-once` can exercise that boundary.

See [PDDL-to-BT mapping](PDDL_TO_BT_MAPPING.md) and [execution evidence](BT_EXECUTION_TEST.md).
