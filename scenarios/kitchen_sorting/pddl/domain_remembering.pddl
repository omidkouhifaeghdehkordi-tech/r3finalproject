; domain_finding_out.pddl for a second visit. Tiago remembers how it found the kitchen, so a place
; can be dirty in the facts before Tiago has seen it. Only one thing is new: wipe_place needs a
; place that Tiago has looked at, because its memory may be wrong.
(define (domain kitchen_sorting_remembering)
  (:requirements :strips :typing :equality :action-costs)
  (:types robot movable_object tool location)
  (:predicates
    (robot_at ?r - robot ?l - location)
    (object_at ?o - movable_object ?l - location)
    (hand_empty ?r - robot)
    (holding ?r - robot ?o - movable_object)
    (connected ?from - location ?to - location)
    (valid_destination ?o - movable_object ?l - location)
    (recycling_candidate ?o - movable_object)
    (glass_storage_candidate ?o - movable_object)
    (recycling_station ?l - location)
    (glass_storage_station ?l - location)
    (awaiting_classification ?o - movable_object)
    (assigned_destination ?o - movable_object ?l - location)
    (sorted_at ?o - movable_object ?l - location)
    ; A glass is in exactly one of these two states. Cans have neither.
    (contains_liquid ?o - movable_object)
    (is_empty ?o - movable_object)
    (sink_station ?l - location)
    ; The arm cannot reach ?behind as long as ?front stands there.
    (blocks ?front ?behind - movable_object)
    (reachable ?o - movable_object)
    ; Cleaning. A place can only be wiped after its object was taken away.
    (place_empty ?l - location)
    (dirty ?l - location)
    (clean ?l - location)
    (tool_at ?t - tool ?l - location)
    (holding_tool ?r - robot ?t - tool)
    (tool_place ?l - location)
    ; What Tiago has looked at.
    (contents_seen ?o - movable_object)
    (place_seen ?l - location)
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
                       (assigned_destination ?o ?to) (reachable ?o))
    :effect (and (holding ?r ?o) (not (object_at ?o ?from)) (not (hand_empty ?r))
                 (place_empty ?from)))

  ; The same motion for an object that blocks another one. Afterwards the way is free.
  (:action pick_blocking_object
    :parameters (?r - robot ?o ?behind - movable_object ?from ?to - location)
    :precondition (and (robot_at ?r ?from) (object_at ?o ?from) (hand_empty ?r)
                       (assigned_destination ?o ?to) (reachable ?o) (blocks ?o ?behind))
    :effect (and (holding ?r ?o) (not (object_at ?o ?from)) (not (hand_empty ?r))
                 (place_empty ?from) (reachable ?behind) (not (blocks ?o ?behind))))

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

  (:action recycle_item
    :parameters (?r - robot ?o - movable_object ?to - location)
    :precondition (and (robot_at ?r ?to) (holding ?r ?o) (assigned_destination ?o ?to)
                       (recycling_candidate ?o) (recycling_station ?to))
    :effect (and (object_at ?o ?to) (sorted_at ?o ?to) (hand_empty ?r)
                 (not (holding ?r ?o)) (not (assigned_destination ?o ?to))))

  ; Only a glass that holds liquid can and must be emptied, and only at a sink.
  (:action empty_glass
    :parameters (?r - robot ?o - movable_object ?at - location)
    :precondition (and (robot_at ?r ?at) (holding ?r ?o) (glass_storage_candidate ?o)
                       (contains_liquid ?o) (sink_station ?at))
    :effect (and (is_empty ?o) (not (contains_liquid ?o))))

  (:action store_glass
    :parameters (?r - robot ?o - movable_object ?to - location)
    :precondition (and (robot_at ?r ?to) (holding ?r ?o) (assigned_destination ?o ?to)
                       (glass_storage_candidate ?o) (glass_storage_station ?to)
                       (is_empty ?o) (contents_seen ?o))
    :effect (and (object_at ?o ?to) (sorted_at ?o ?to) (hand_empty ?r)
                 (not (holding ?r ?o)) (not (assigned_destination ?o ?to))))
  ; The sponge is a tool: it is not sorted, needs no destination, and always comes back.
  (:action take_sponge
    :parameters (?r - robot ?t - tool ?from - location)
    :precondition (and (robot_at ?r ?from) (tool_at ?t ?from) (hand_empty ?r))
    :effect (and (holding_tool ?r ?t) (not (tool_at ?t ?from)) (not (hand_empty ?r))))

  (:action carry_sponge
    :parameters (?r - robot ?t - tool ?from ?to - location)
    :precondition (and (robot_at ?r ?from) (holding_tool ?r ?t) (connected ?from ?to)
                       (not (= ?from ?to)))
    :effect (and (robot_at ?r ?to) (not (robot_at ?r ?from))
                 (increase (total-cost) (distance ?from ?to))))

  (:action wipe_place
    :parameters (?r - robot ?t - tool ?at - location)
    :precondition (and (robot_at ?r ?at) (holding_tool ?r ?t) (dirty ?at) (place_empty ?at)
                       (place_seen ?at))
    :effect (and (clean ?at) (not (dirty ?at))))

  (:action put_back_sponge
    :parameters (?r - robot ?t - tool ?to - location)
    :precondition (and (robot_at ?r ?to) (holding_tool ?r ?t) (tool_place ?to))
    :effect (and (tool_at ?t ?to) (hand_empty ?r) (not (holding_tool ?r ?t))))

  ; Looking. A plan cannot say what Tiago will see, so it assumes what Tiago remembers, and the best
  ; for the rest. If that is wrong, Tiago corrects the facts and plans again.
  (:action look_into_glass
    :parameters (?r - robot ?o - movable_object ?at - location)
    :precondition (and (robot_at ?r ?at) (object_at ?o ?at) (hand_empty ?r)
                       (glass_storage_candidate ?o))
    :effect (contents_seen ?o))

  ; The place under an object can only be seen when the object is gone.
  (:action look_at_place
    :parameters (?r - robot ?at - location)
    :precondition (and (robot_at ?r ?at) (place_empty ?at))
    :effect (place_seen ?at))
)
