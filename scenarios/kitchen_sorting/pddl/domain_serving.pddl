; domain_dishwasher.pddl plus a cold drink: Tiago takes it out of the fridge and serves it. What is
; new is marked with "New". While Tiago holds the drink it cannot close the fridge, so the planner
; has to go back to the fridge after serving.
(define (domain kitchen_sorting_serving)
  (:requirements :strips :typing :equality :action-costs)
  (:types robot movable_object appliance location)
  (:predicates
    (robot_at ?r - robot ?l - location)
    (object_at ?o - movable_object ?l - location)
    (hand_empty ?r - robot)
    (holding ?r - robot ?o - movable_object)
    (connected ?from - location ?to - location)
    (valid_destination ?o - movable_object ?l - location)
    (recycling_candidate ?o - movable_object)
    (recycling_station ?l - location)
    (awaiting_classification ?o - movable_object)
    (assigned_destination ?o - movable_object ?l - location)
    (sorted_at ?o - movable_object ?l - location)
    ; A glass is in exactly one of these two states. Cans have neither.
    (contains_liquid ?o - movable_object)
    (is_empty ?o - movable_object)
    (sink_station ?l - location)
    ; An appliance is either open or closed.
    (dishwasher_candidate ?o - movable_object)
    (dishwasher_station ?l - location)
    (open ?a - appliance)
    (closed ?a - appliance)
    (handle_at ?a - appliance ?l - location)   ; from ?l the hand reaches the handle
    (inside ?l - location ?a - appliance)      ; ?l can only be used while ?a is open
    (counter_place ?l - location)              ; New: things stand in the open there
    (serving_candidate ?o - movable_object)    ; New
    (serving_station ?l - location)            ; New
  )
  ; Driving distance in cm, measured in Kautham. Only driving has a cost.
  (:functions
    (distance ?from ?to - location) - number
    (total-cost) - number
  )

  (:action classify_for_sorting
    :parameters (?r - robot ?o - movable_object ?from ?to - location)
    :precondition (and (robot_at ?r ?from) (hand_empty ?r) (object_at ?o ?from)
                       (awaiting_classification ?o) (valid_destination ?o ?to))
    :effect (and (assigned_destination ?o ?to) (not (awaiting_classification ?o))))

  (:action pick_for_sorting
    :parameters (?r - robot ?o - movable_object ?from ?to - location)
    :precondition (and (robot_at ?r ?from) (object_at ?o ?from) (hand_empty ?r)
                       (assigned_destination ?o ?to) (counter_place ?from))
    :effect (and (holding ?r ?o) (not (object_at ?o ?from)) (not (hand_empty ?r))))

  ; New: like pick_for_sorting, but behind a door that has to be open.
  (:action take_out_drink
    :parameters (?r - robot ?o - movable_object ?from ?to - location ?in - appliance)
    :precondition (and (robot_at ?r ?from) (object_at ?o ?from) (hand_empty ?r)
                       (assigned_destination ?o ?to) (serving_candidate ?o)
                       (inside ?from ?in) (open ?in))
    :effect (and (holding ?r ?o) (not (object_at ?o ?from)) (not (hand_empty ?r))))

  (:action transport_object
    :parameters (?r - robot ?o - movable_object ?from ?to - location)
    :precondition (and (robot_at ?r ?from) (holding ?r ?o)
                       (assigned_destination ?o ?to) (connected ?from ?to)
                       (not (= ?from ?to)))
    :effect (and (robot_at ?r ?to) (not (robot_at ?r ?from))
                 (increase (total-cost) (distance ?from ?to))))

  (:action return_empty
    :parameters (?r - robot ?from ?to - location)
    :precondition (and (robot_at ?r ?from) (hand_empty ?r) (connected ?from ?to)
                       (not (= ?from ?to)))
    :effect (and (robot_at ?r ?to) (not (robot_at ?r ?from))
                 (increase (total-cost) (distance ?from ?to))))

  (:action recycle_can
    :parameters (?r - robot ?o - movable_object ?to - location)
    :precondition (and (robot_at ?r ?to) (holding ?r ?o) (assigned_destination ?o ?to)
                       (recycling_candidate ?o) (recycling_station ?to))
    :effect (and (object_at ?o ?to) (sorted_at ?o ?to) (hand_empty ?r)
                 (not (holding ?r ?o)) (not (assigned_destination ?o ?to))))

  ; Only a glass that holds liquid can and must be emptied, and only at a sink.
  (:action empty_glass
    :parameters (?r - robot ?o - movable_object ?at - location)
    :precondition (and (robot_at ?r ?at) (holding ?r ?o) (dishwasher_candidate ?o)
                       (contains_liquid ?o) (sink_station ?at))
    :effect (and (is_empty ?o) (not (contains_liquid ?o))))

  ; Open or close an appliance with its handle. The hand must be empty for that.
  (:action open_appliance
    :parameters (?r - robot ?a - appliance ?at - location)
    :precondition (and (robot_at ?r ?at) (hand_empty ?r) (handle_at ?a ?at) (closed ?a))
    :effect (and (open ?a) (not (closed ?a))))

  (:action close_appliance
    :parameters (?r - robot ?a - appliance ?at - location)
    :precondition (and (robot_at ?r ?at) (hand_empty ?r) (handle_at ?a ?at) (open ?a))
    :effect (and (closed ?a) (not (open ?a))))

  ; Like store_glass in domain.pddl, but the place is inside an appliance.
  (:action load_dishwasher
    :parameters (?r - robot ?o - movable_object ?to - location ?in - appliance)
    :precondition (and (robot_at ?r ?to) (holding ?r ?o) (assigned_destination ?o ?to)
                       (dishwasher_candidate ?o) (dishwasher_station ?to)
                       (inside ?to ?in) (open ?in) (is_empty ?o))
    :effect (and (object_at ?o ?to) (sorted_at ?o ?to) (hand_empty ?r)
                 (not (holding ?r ?o)) (not (assigned_destination ?o ?to))))

  ; New: put the drink in front of the guest.
  (:action serve_drink
    :parameters (?r - robot ?o - movable_object ?to - location)
    :precondition (and (robot_at ?r ?to) (holding ?r ?o) (assigned_destination ?o ?to)
                       (serving_candidate ?o) (serving_station ?to))
    :effect (and (object_at ?o ?to) (sorted_at ?o ?to) (hand_empty ?r)
                 (not (holding ?r ?o)) (not (assigned_destination ?o ?to))))
)
