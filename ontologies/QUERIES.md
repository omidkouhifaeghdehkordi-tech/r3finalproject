# Questions to the ontology

Each query works in two places:

- **In the course container:** `python3 scripts/query_ontology.py` runs HermiT and then all five. A number after it runs only one.
- **In Protégé:** open the OWL file that the prefix names, start HermiT with **Ctrl+R**, and paste the query into the view **Snap SPARQL Query**. [How to add that view](../docs/ONTOLOGY_REASONING_TESTS.md#questions-and-answers--2027-01-02).

Without the reasoner every one of them finds nothing, because each needs at least one inferred fact.

## 1. What is fragile and still stands on the island?

```sparql
PREFIX : <https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/problem_06_initial.owl#>
SELECT ?object ?material
WHERE {
  ?object a :FragileItem .
  ?object :located_at :island .
  ?object :made_of ?material .
}
```

## 2. What in the kitchen can Tiago lift with one arm, and how heavy is it in kg?

```sparql
PREFIX : <https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/problem_06_initial.owl#>
SELECT ?object ?mass
WHERE {
  ?object :located_at :kitchen .
  ?object a :LiftableItem .
  ?object :mass ?mass .
}
```

## 3. Where is each object, where does it belong, and how long is the drive in cm?

```sparql
PREFIX : <https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/problem_06_initial.owl#>
SELECT ?object ?now ?place ?cm
WHERE {
  ?object :object_at ?now .
  ?object :valid_destination ?place .
  ?drive :drive_from ?now .
  ?drive :drive_to ?place .
  ?drive :distance ?cm .
}
```

## 4. What stands in front of something else, and where can Tiago put it?

```sparql
PREFIX : <https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/problem_06_initial.owl#>
SELECT ?blocker ?blocked ?place
WHERE {
  ?blocked a :BlockedItem .
  ?blocker :blocks ?blocked .
  ?blocker :valid_destination ?place .
}
```

## 5. What is too heavy for one arm, and how heavy is it in kg?

```sparql
PREFIX : <https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/more_objects.owl#>
SELECT ?object ?mass
WHERE {
  ?object a :TooHeavyItem .
  ?object :mass ?mass .
}
```
