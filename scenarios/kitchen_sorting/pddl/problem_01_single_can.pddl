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
    (connected pickup_area recycling_area)
    (connected recycling_area pickup_area)
    (valid_destination cokecan_1 recycling_area)
    (recycling_station recycling_area)
    (glass_storage_station glass_storage)
    (sink_station glass_storage)
    (recycling_candidate cokecan_1)
    (awaiting_classification cokecan_1))
  (:goal (sorted_at cokecan_1 recycling_area))
)
