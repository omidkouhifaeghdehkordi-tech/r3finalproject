# Models

Copied from `kautham_demos` commit `186b38c6ceef0144c0a5c9e103357377c7d45f27`. Tiago's default xacro uses the PMB2 base, PAL gripper, PAL utilities and Tiago description. These five robot folders and the kitchen, glass and can folders are copied with their internal relative layout and existing attribution headers. The project scene and real Problem 1 BT have been run in Kautham. See `docs/SOURCE_INVENTORY.md` for precise source paths and dependency notes.

`obstacles/kitchen_stuff/sorting_containers/recycling_tray.urdf` and `glass_storage_tray.urdf` are original project models from Milestone 8A, built entirely from colored URDF box primitives. Their visual and collision geometry, dimensions and tested scope are documented in `docs/SCENE_ENHANCEMENTS.md`.

Later additions:

| Path | Origin | Used for |
| --- | --- | --- |
| `obstacles/kitchen_stuff/sorting_containers/recycling_tray_long.urdf` | Our own, simple boxes | Orange tray of the messy kitchen, with room for the can and the bottle |
| `obstacles/kitchen_stuff/bottle/bottle.urdf` | Our own, two cylinders | Plastic bottle in front of the glass, Problems 4 to 7 |
| `obstacles/kitchen_stuff/sponge/sponge.urdf` | Our own, one box | Tool for wiping the counter, Problems 6 and 7 |
| `obstacles/kitchen_stuff/box/box.urdf` | Our own, one box of 35 cm | Appears in the way of a drive with the option `--box`. It is in no scene file: the program adds it while the scene runs |
| `obstacles/3D-environments/kitchen_without_doors/` | The course kitchen without the front of the dishwasher and without the fridge, made by `scripts/make_kitchen_without_doors.py`. Nothing else is changed | Problems 8 and 9 |
| `obstacles/kitchen_stuff/appliances/` | Our own, simple boxes: a drawer for the dishwasher, a hollow fridge and its door | Problems 8 and 9. Tiago opens the fridge only in Problem 9 |
| `obstacles/kitchen_stuff/drink/drink.urdf` | Our own, simple shapes | The full can in the fridge, Problem 9 |
| `robots/robot_instances/tiago_dual_robot/`, `robots/robot_descriptions/tiago_dual_description/` | Unchanged, from the Kautham demos of the course image | Tiago with two arms, only to compare the drives |
