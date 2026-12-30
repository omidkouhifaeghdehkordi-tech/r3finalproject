# Kitchen sorting identifiers and stations

Kautham poses are in the kitchen world frame, in metres. The two pickup stations use the existing object-specific controls.

| Identifier | Meaning |
| --- | --- |
| `tiago` | Robot executing both sorting routes. |
| `kitchen` | Composite kitchen obstacle at the world origin. |
| `cokecan_1` | Recycling candidate at original source pose `(1.100, 0.000, 0.905)`. |
| `glass_1` | Glass storage candidate at original source pose `(1.300, 0.400, 0.900)`. |
| `pickup_area` | Can pickup base `(0.300, -0.030)`, yaw 0°. |
| `glass_pickup_area` | Glass pickup base `(0.500, 0.370)`, yaw 0°. |
| `recycling_area` | Orange tray, can placement target `(1.470, -0.580, 0.910)`. Tiago base `(1.500, -1.380)`, yaw 90°. |
| `glass_storage` | Blue sink tray, upright glass placement target `(0.750, 1.200, 0.904)`. Tiago base `(0.400, 0.500)`, yaw 90°. Also the sink station: the right basin, x 0.20 to 0.48 and y 1.07 to 1.25, is in front of this stop. |

Tiago can drive between all four stations in both directions. The planner chooses the shortest drive that sorts everything: in Problem 2 from the start to the glass pickup, storage, can pickup and recycling. Problem 3 starts Tiago at recycling and the glass already sorted at storage in its symbolic initial state. See [PDDL design](PDDL_DESIGN.md) and [execution evidence](BT_EXECUTION_TEST.md).
