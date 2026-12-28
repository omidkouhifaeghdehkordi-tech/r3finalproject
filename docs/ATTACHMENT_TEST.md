# Can-1 ROS attachment test (Milestone 5A.3)

**Current update:** the apparent 6A can/gripper drift came from omitting `base_footprint_joint` in the independent FK check. Full actual-path attachment consistency and Problem 1 BT execution passed in Milestone 6B; see [attachment diagnosis](ATTACHMENT_TRANSFORM_DIAGNOSTIC.md) and [BT execution](BT_EXECUTION_TEST.md). The rest of this file records earlier test limitations.

Run `./scripts/run_can1_attachment_test.sh --transport` while the ROS server from `ROS_RUNTIME_SETUP.md` is running. Raw project-run output: `evidence/kautham/milestone5a3/can1_loaded_transfer_ros.txt`. Earlier exploratory probes and the unsuccessful placement check are described in `VALIDATION_LOG.md`.

The test opens `problem_01_can1_west_gripper_partial_close.xml`, confirms the open and partially closed gripper endpoints are collision free, and moves to the source-derived west grasp at the can. The normalized finger command is `0.5`. Full closure at `0` previously collided with `cokecan_1`; the test keeps collision checking enabled. The expanded Tiago URDF contains `gripper_link` and the coupled finger joints. This is a Kautham kinematic attachment, not a force or contact grasp assessment.

| Stage | Actual measured or returned result |
| --- | --- |
| Attach | `AttachObstacle2RobotLink(cokecan_1,tiago,gripper_link)` returned true; can position stayed `(1.100,0.000,0.905)` m. |
| Small arm lift | Attached goal collision free; Solve true; torso control `.885714286 → .9` lifted the can to `(1.100,0.000,0.910)` m, within 1 mm of the expected 5 mm displacement. |
| Arm retreat | Attached goal collision free; Solve true; can followed arm to approximately `(0.46226,-0.13830,0.39741)` m. |
| Loaded mobile route | Mobile start and goal collision free; Solve true; `GetPath(false)` returned 765 full robot states, from base `(0.300,-0.030)` to `(1.200,-1.200)` m. Can at endpoint `(1.30830,-1.03774,0.39741)` m agrees within 3 mm with its rigid transform under the 90° base rotation. |
| Detach | `DetachObstacle` returned true; can world position remained at the carried endpoint. Problem then closed. |

The test verifies object following by measured pose displacement and a rigid base-frame transform. No gripper-link world pose service was available in this interface, so the **full relative can-to-gripper 6D transform was not measured independently**. The attachment API establishes the kinematic linkage, and the observed lift and base rotation are consistent with it. `CheckCollision` can update the attached object's displayed pose; the test restores the current robot configuration after probing a candidate endpoint.

**Execution limit:** `Solve` and `GetPath` prove that Kautham found a geometric path. `SetRobotsConfig` then placed the robot at the solved endpoint. The test did not replay every path state through the service or animate it in RViz. Thus it demonstrates a loaded solved route and attached endpoint motion, not timed continuous execution.

**Placement blocker:** An exploratory switch to the copied source recycling arm control `controls/tiago_torso_arm_gripper_recycling.cntr` succeeded. The attached can at the arm home and candidate place goal caused `CheckCollision` to return false: `gripper_left_finger_link` versus `cokecan_1`. The collision query displayed the can at `(1.170,-0.400,0.910)` m, but no collision-free place plan or `SetRobotsConfig` to that goal was executed. Detach after that exploratory collision check left the can there in Kautham's mutable scene, which is **not** evidence of a valid placement. The repeatable project test stops at the loaded base endpoint and detaches there for cleanup; Problem 1 PLACE is still blocked.

Next: inspect attached-object collision exemptions across control-mode switches and verify a genuine contact-safe release/retreat at the recycling surface. Keep the original can and gripper geometry and collision detection intact. Capture Kautham/RViz screenshots of the grasp, loaded path and future placement when the GUI is run; no such screenshots are claimed here.

## Milestone 6A update (2026-11-24)

The earlier test above checked can movement but not a computed 6D gripper-relative transform. New `tiago_gripper_fk.py` expands the copied URDF and checks the transform using actual ROS joint states and `GetObstaclePos`. The 5 mm lift passed; arm retreat changed the local can translation by 0.10897 m. Replaying the actual arm path still exceeded 5 mm by state 5/576. This supersedes the earlier inference of rigid attachment over the entire arm retreat. The old `.99` finger offset moved each finger only 0.45 mm for command `1.0 → 0.5`; the additive source-mapped control moved each by 2.25 mm for `1.0 → 0.95` and stayed collision free. See [Milestone 6A analysis](COMPLETE_CAN_TRANSFER.md).
