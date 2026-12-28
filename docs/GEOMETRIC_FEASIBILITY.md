# Problem 1 geometric feasibility audit

**Current geometry (Milestone 8B, 2026-11-26):** The active can target is `(1.470,-0.580,0.910)` m, with Tiago at `(1.500,-1.380)` m yaw 90°. The separate glass pickup station is `(0.500,0.370)` m yaw 0°, and glass storage station is `(0.400,0.500)` m yaw 90°. Glass target is `(0.750,1.200,0.904)` m in the blue sink-side tray. Both active tray locations and collision models are specified in [scene enhancements](SCENE_ENHANCEMENTS.md). The current can BT and standalone glass transfer passed real Kautham ROS execution. A combined Problem 2 BT remains pending. Earlier text below is a retained historical audit.

**Current update (Milestone 6B):** the complete can transfer and PDDL Problem 1 BT passed geometric Kautham ROS checks; see [attachment diagnosis](ATTACHMENT_TRANSFORM_DIAGNOSTIC.md) and [BT execution](BT_EXECUTION_TEST.md). The earlier audit below is retained as a historical record. Grip force, gravity-supported placement and screenshots remain open.

**Result:** complete PICK → MOVE → PLACE is not yet demonstrated. Kautham ROS now verifies kinematic attachment, attached arm motion, a solved loaded base route with endpoint movement, and detachment. Collision-free placement at the candidate remains blocked. The original Kautham models and example files remain unchanged. See [attachment test](ATTACHMENT_TEST.md) for current evidence; the earlier audit below describes prior milestones.

## Source coordinates and states

The Kautham world frame is the kitchen URDF frame: its obstacle `Home` is `(0,0,0)` with zero rotation. Object `Home` values below are world-frame metres from `kitchen_sorting_kautham_problem.xml`. The Tiago base positions and orientations are **resolved by Kautham console** from normalized control values, not guessed from the YAML. `initial_robot_config/tiago_initial_config.yaml` is an upstream TAMP reference and is not consumed by these standalone Kautham XML queries.

| Region / item | Position or normalized control | Frame / source | Verification |
| --- | --- | --- | --- |
| `pickup_area` / `cokecan_1` | `(1.100, 0.000, 0.905)` | World, can `Home` | Object in scene; grasp station unverified |
| `pickup_area` / `glass_1` | `(1.300, 0.400, 0.900)` | World, glass `Home` | Object in scene; grasp unverified |
| `recycling_area` candidate | `(1.170, -0.400, 0.910)` | World, removed upstream `cokecan_2` `Home` | Empty site; release and surface support unverified |
| `glass_storage` candidate | `(1.400, -0.300, 0.900)` | World, removed upstream `glass_2` `Home` | Empty site; unverified |
| Reference Tiago base start | `(1.2,-1.2,0.0055)`; yaw quaternion `(0,0,0.707107,0.707107)` | Kautham console `startompl`, controls `(0.700,0.300,0.250)` | Valid arm and base query start |
| Reference Tiago base goal | `(-0.15,0.3,0.0055)`; yaw quaternion `(0,0,1,~0)` | Kautham console `goalompl`, controls `(0.475,0.550,0.500)` | Valid empty-hand base query goal; PDDL region mapping unverified |

The can collision mesh is `models/obstacles/kitchen_stuff/cokecan/cokecan.stl`, scaled by 0.0254 and shifted down 0.00255 m in its URDF. Its calculated **local collision AABB** is approximately X `[-0.03775,0.03327]`, Y `[-0.03680,0.03422]`, Z `[-0.00255,0.12702]` m. These are mesh bounds, not a measured tabletop plane or a collision-free footprint. The kitchen uses the single `kitchen_simple.dae` mesh for visual and collision geometry at world origin; the URDF has no separate named countertop surfaces or dimensions. Surface contact and clearance at both candidates must be inspected in Kautham with the can placed there.

## Robot configuration and controls

The custom scene fixes base controls through `tiago_torso_arm.cntr`: base normalized `(X,Y,Z,X1,X2,X3)=(.700,.300,.500,0,.500,.250)`, wheels `.5`, head `.5`, and finger offsets `.99`. Eight active controls are torso and `arm_1_joint` through `arm_7_joint`. The tested reference-derived arm query goes from normalized home `(.200,.020,.590,.690,.750,.150,.960,.500)` to `(.900,.500,.930,.620,.570,.825,.110,.550)` in that order. Its reverse is the user-verified custom retract query. The source TAMP configuration labels the latter arm tuple a `topgrasp` for **`cokecan_2` at `(1.170,-.400,.910)`**, not for `cokecan_1` at `(1.100,0,.905)`. The current scene has no `cokecan_2`; the endpoint therefore cannot be called a verified grasp.

The copied upstream `tiago_only_mobile.cntr` exposes exactly `tiago_x`, `tiago_y`, `tiago_rz` and fixes the torso/arm at the same home tuple, fingers fully open. The tested base route uses upstream TAMP normalized start `(.700,.300,.250)` and goal `(.475,.550,.500)`. Its endpoints are valid with the can static in the custom scene, but the PDDL `pickup_area` and `recycling_area` are symbolic regions without defined base-station tolerances. The reference route must be mapped to those regions before MOVE is executable. A fully folded transport posture and attached-can clearance have not been verified.

The robot xacro defaults to a PAL gripper. The upstream TAMP Pick and Transfer examples use `gripper_link` as the attachment link; the PAL gripper xacro defines the link and left/right finger joints. Standalone Kautham console has no object attachment operation in this project. The course TAMP tutorial identifies `kautham_ros` and `ktmpb` as service/client packages; neither is present in the current ROS package list. The installed `behaviortree_cpp` and Nav2 BT packages do not supply the course-specific Tiago action nodes.

## Feasibility judgment and smallest next correction

A can center at the vacant former `cokecan_2` pose is a meaningful **candidate** because the source example modeled a can there. That is evidence of an intended object site, not a valid placement transition. The actual PICK source is `cokecan_1`, which has no known-good grasp configuration in the checked reference. The smallest next step is to validate a grasp for `cokecan_1` using Kautham IK/TAMP services or carefully measured arm controls, then validate detachment at the existing candidate. Preserve the PDDL coordinates until those checks show a necessary change. If the site fails, record the tested replacement pose and update scene/PDDL/BT mapping together.

Expanded `tiago.urdf.xacro` with ROS 2 Jazzy `xacro` and parsed the generated URDF: `gripper_link`, `gripper_left_finger_joint`, `gripper_right_finger_joint`, and `arm_1_joint` through `arm_7_joint` are present. `arm_tool_joint` also exists as a non-control tool joint. This confirms link/joint identity, not attachment service availability.

## Milestone 5A.2 update — task-aligned stations and limitations

The previous audit above describes the Milestone 5A state. The current verified station mapping is **pickup** `(0.300,-0.030,0.0055)`, yaw 0°, and **recycling** `(1.200,-1.200,0.0055)`, yaw 90°. The former comes from rotating the university can-2 base/gripper relationship −90° about the cylindrical can-1; its torso goal is lowered 0.005 m to `0.885714286`. `scripts/derive_can_stations.py` recomputes the values from the copied reference XML and Kautham console calibration. The direct translated station `(1.13,-0.8)` collides with the kitchen; the rotated west station instead yields a collision-free can-1 arm path. The task-aligned empty-hand route between stations and a static-can arm approach at the original recycling candidate also solve. See `CAN_TRANSFER_TEST.md` for exact files and raw results.

The can-1 source and recycling target are only 0.406 m apart, but the two verified robot stations are 1.476 m apart. This makes a real MOVE between workstations coherent for the chosen approach geometry. An attached-can path, full gripper closure, detachment and stable placement remain unverified. The source can-2 topgrasp is adapted only through a measured object-relative transform and collision-checked path; it is not yet a secured grasp.

## Milestone 6A update (2026-11-24)

At the recycling station, the attached can/left finger collision depends on the copied control's finger command. Command .5 maps to a physical 0.0225 m finger position and collides; command 1.0 maps to 0.045 m and is collision free at arm home and place goal. RRTConnect Range 0.1 with a 30 s budget solved an isolated placement, release and arm retreat at the original target `(1.170,-0.400,0.910)` m. No surface-contact screenshot or gravity-supported stability check exists. The integrated transfer is still blocked by 0.10897 m can-to-gripper transform drift during pickup arm retreat; see [Milestone 6A analysis](COMPLETE_CAN_TRANSFER.md). Historical statements above describe earlier milestones.
