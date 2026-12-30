; Only for comparing search methods (scripts/plan_tasks.py --compare). The kitchen scene
; has one can and one glass, so this problem is never executed by the robot.
(define (problem kitchen_sorting_four_objects)
  (:domain kitchen_sorting)
  (:objects
    tiago - robot
    can_1 can_2 glass_1 glass_2 - movable_object
    pickup_area glass_pickup_area recycling_area glass_storage - location)
  (:init
    (robot_at tiago pickup_area)
    (hand_empty tiago)
    (recycling_station recycling_area)
    (glass_storage_station glass_storage)
    (sink_station glass_storage)
    (object_at can_1 pickup_area) (awaiting_classification can_1)
    (recycling_candidate can_1) (valid_destination can_1 recycling_area)
    (object_at can_2 pickup_area) (awaiting_classification can_2)
    (recycling_candidate can_2) (valid_destination can_2 recycling_area)
    (object_at glass_1 glass_pickup_area) (awaiting_classification glass_1) (contains_liquid glass_1)
    (glass_storage_candidate glass_1) (valid_destination glass_1 glass_storage)
    (object_at glass_2 glass_pickup_area) (awaiting_classification glass_2) (contains_liquid glass_2)
    (glass_storage_candidate glass_2) (valid_destination glass_2 glass_storage)
    ; Tiago can drive between all stations, both ways. Lengths in cm, from
    ; benchmarking/drive_lengths.csv.
    (connected pickup_area glass_pickup_area) (= (distance pickup_area glass_pickup_area) 51)
    (connected pickup_area recycling_area) (= (distance pickup_area recycling_area) 229)
    (connected pickup_area glass_storage) (= (distance pickup_area glass_storage) 59)
    (connected glass_pickup_area pickup_area) (= (distance glass_pickup_area pickup_area) 51)
    (connected glass_pickup_area recycling_area) (= (distance glass_pickup_area recycling_area) 289)
    (connected glass_pickup_area glass_storage) (= (distance glass_pickup_area glass_storage) 28)
    (connected recycling_area pickup_area) (= (distance recycling_area pickup_area) 229)
    (connected recycling_area glass_pickup_area) (= (distance recycling_area glass_pickup_area) 289)
    (connected recycling_area glass_storage) (= (distance recycling_area glass_storage) 328)
    (connected glass_storage pickup_area) (= (distance glass_storage pickup_area) 59)
    (connected glass_storage glass_pickup_area) (= (distance glass_storage glass_pickup_area) 28)
    (connected glass_storage recycling_area) (= (distance glass_storage recycling_area) 328)
    (= (total-cost) 0))
  (:goal (and
    (sorted_at can_1 recycling_area)
    (sorted_at can_2 recycling_area)
    (sorted_at glass_1 glass_storage)
    (sorted_at glass_2 glass_storage)))
  (:metric minimize (total-cost))
)
