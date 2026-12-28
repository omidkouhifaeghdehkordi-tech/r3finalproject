(define (problem kitchen_sorting_alternative_start)
  (:domain kitchen_sorting)
  (:objects
    tiago - robot
    cokecan_1 glass_1 - movable_object
    pickup_area glass_pickup_area recycling_area glass_storage - location)
  (:init
    (robot_at tiago recycling_area)
    (object_at cokecan_1 pickup_area)
    (object_at glass_1 glass_storage)
    (hand_empty tiago)
    (connected pickup_area recycling_area)
    (connected recycling_area pickup_area)
    (valid_destination cokecan_1 recycling_area)
    (valid_destination glass_1 glass_storage)
    (recycling_station recycling_area)
    (glass_storage_station glass_storage)
    (sink_station glass_storage)
    (recycling_candidate cokecan_1)
    (awaiting_classification cokecan_1)
    (glass_storage_candidate glass_1)
    (sorted_at glass_1 glass_storage)
    (is_empty glass_1))
  (:goal (and
    (sorted_at cokecan_1 recycling_area)
    (sorted_at glass_1 glass_storage)
    (robot_at tiago pickup_area)))
)
