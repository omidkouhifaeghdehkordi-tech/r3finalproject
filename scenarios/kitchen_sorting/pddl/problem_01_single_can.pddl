(define (problem kitchen_sorting_single_can)
  (:domain kitchen_sorting)
  (:objects
    tiago - robot
    cokecan_1 - movable_object
    pickup_area glass_pickup_area recycling_area glass_storage - location)
  (:init
    (robot_at tiago pickup_area)
    (object_at cokecan_1 pickup_area)
    (hand_empty tiago)
    (valid_destination cokecan_1 recycling_area)
    (recycling_station recycling_area)
    (glass_storage_station glass_storage)
    (sink_station glass_storage)
    (recycling_candidate cokecan_1)
    (awaiting_classification cokecan_1)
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
  (:goal (sorted_at cokecan_1 recycling_area))
  (:metric minimize (total-cost))
)
