# Next steps, agreed on 2 January 2027

**Nothing here is built yet.** The user likes these ideas, wants to settle the camera first, and will then ask for all of them. Each part gets its own branch. Never commit to `frozen-2027-01-02`, `final-report`, `obstacle` or an older branch. What does not work reliably by 8 January stays out.

## Order

1. Reliability test of the frozen version: many complete runs with random kitchens, missed grasps and boxes.
2. Dishwasher, as a pull-out drawer.
3. Cold drink from the fridge.
4. Camera.
5. Live view of the tree, then Tiago's memory and requests in words if there is time.

One page of explanation for each part, for both students. One story for the demo: Tiago clears up after a guest and serves a cold drink.

## Dishwasher and fridge: what was checked

Only with inverse kinematics and joint limits. **Collisions are not tested.**

- The kitchen is one mesh, `kitchen_simple.dae`, but its parts are separate. The dishwasher is at x .52 to .96, y .93 to 1.54, hollow, with its own front panel. The fridge is a closed block at x -1.31 to -.75, y -1.55 to -.92. Its upper door panel covers z .60 to 1.82, and the long vertical handle is on the side of the oven.
- Work on our own copy of the kitchen, and keep the course file unchanged. The fridge needs a hollow body and a shelf.
- Pulling the dishwasher front by 35 cm works from (.45 to .60, .15), facing it. Placing something inside works from several places.
- Opening the fridge door by 90 degrees works from (0, -1.0), if the hand may turn around the vertical handle. A drink 10 cm behind the front is in reach, one at 20 cm was not.
- `ObsPos`, or `RemoveObstacle` and `AddObstacle`, may move the door. To be tested.
- PDDL: a door can only be opened with an empty hand, so the dishwasher has to be opened before the glass is picked up. Ontology: used or clean glass, empty can or full drink.

## Camera: what the course has

- Practical P1 says "no vision system is used to locate objects". Positions come from `cells.yaml` with `GetPregraspAndGraspFromCell`. The only sensor in the trees is the gripper, `ObjectDetected`.
- Practical P2 starts from the position that Kautham knows (`GetGraspingPose`), adds an offset and uses inverse kinematics. It says that its Gazebo and Kautham setup gives no real vision feedback.
- The TAMP tutorial says that in a real application "an additional part of the BT would query the robot's perception system to obtain the poses of the objects", and that this is not covered in the course.
- The lab repository (`gitioc.upc.edu/teaching/muar/robotics-iii/sources/robotics-iii-labs`, public) still has the camera programs. `tablesens` starts a RealSense camera and `aruco_ros`, and finds where the camera is from fixed markers. `aruco_broadcaster` publishes a TF frame for every marker and has the service `get_marker_Tf`. The chess pieces of `chesslab_setup2` carry ArUco markers.
- Tiago's head has an Orbbec Astra camera, but it is commented out in `head.urdf.xacro`. Its place on `head_2_link` is still in `eye_hand_calibration.urdf.xacro`: (.0908, .08, 0). The angle of view in the camera files is 63 degrees.

## Camera: proposal

1. A camera program calculates a colour and a depth picture from the scene, at the place of the camera. Only this program may read what is really there.
2. OpenCV finds the ArUco markers: which object, and where from the camera.
3. TF, from the camera over the head to the room, as in the lab.
4. A `LookAround` SubTree raises the torso, turns the head, takes the picture and looks again if nothing is found. An object that is not seen stays unknown.
5. The results become PDDL facts through `Findings`. A difference leads to a new plan, as in Problem 7.
6. Second step: Tiago grasps at the position that it saw, with an offset and inverse kinematics as in P2.

Liquid in the glass and dirt have no marker. They have to be drawn and found by colour, or stay simulated.

## Camera: first test, not part of the project

Calculated pictures, torso at .35 m, head tilted down by 32 degrees, markers of 26 and 30 mm, arm not drawn:

| Pictures | Error of the position |
| --- | --- |
| Markers, 1280 x 960 | 0.1 to 2.0 cm |
| Markers, 640 x 480 | 0.8 to 11.4 cm, and some markers were missed |
| Colour and depth without markers, 640 x 480 | 0.1 to 0.5 cm for most objects, up to 3.7 cm for the sponge and objects at the edge |

With the bottle in front of it, the marker of the glass was not found in any setting. Without the bottle it was. Still open: does the arm hide something, how exact must a grasp be, and the camera on the laptop.
