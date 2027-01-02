#!/usr/bin/env python3
"""Ask the ontology where an object belongs, and why.

Describe it with one word per fact. HermiT then finds the place, live:

    python3 scripts/ask_ontology.py single-use plastic
    python3 scripts/ask_ontology.py reusable broken ceramic --name "tea cup"

Without a description, all objects of the project are explained. No file is changed.
Needs owlready2 and Java, which the course image has.
"""

import argparse

from ontology_contract import MORE_OBJECTS_FILE, OUT

FACTS = {  # what is asked: {word: class, or material in the ontology}
    "use": {"single-use": "SingleUseItem", "reusable": "ReusableItem"},
    "condition": {"intact": "IntactItem", "broken": "BrokenItem"},
    "material": {"aluminium": "aluminium", "plastic": "pet_plastic", "glass": "ordinary_glass",
                 "ceramic": "stoneware"},
}
WORDS = [word for options in FACTS.values() for word in options]


def answer(words, name="object"):
    given = {fact: [word for word in options if word in words] for fact, options in FACTS.items()}
    for fact, found in given.items():
        if len(found) > 1:
            raise ValueError(f"choose one {fact}: {' or '.join(found)}")
    from ontology_reasoning import explain, reasoned, reasons

    def describe(onto):
        thing = onto.MovableObject("asked_object")
        for fact, found in given.items():
            for word in found:
                if fact == "material":
                    thing.made_of = onto[FACTS[fact][word]]
                else:
                    thing.is_a.append(onto[FACTS[fact][word]])

    onto = reasoned(OUT / MORE_OBJECTS_FILE, describe)
    sentence = explain(onto, onto.asked_object, name)
    if sentence:
        if onto.FragileItem in onto.asked_object.INDIRECT_is_a:
            *_, brittle = reasons(onto.asked_object, onto.FragileItem)
            sentence += f" Be careful with it, because {brittle}."
        return sentence
    missing = [f"{fact} ({' or '.join(FACTS[fact])})" for fact, found in given.items() if not found]
    return (f"I do not know where the {name} belongs: no definition fits what I was told." +
            (f" Not told: {', '.join(missing)}." if missing else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("facts", nargs="*", metavar="FACT", help=f"any of: {', '.join(WORDS)}")
    parser.add_argument("--name", default="object", help="what to call it in the answer")
    args = parser.parse_args()
    unknown = [word for word in args.facts if word not in WORDS]
    if unknown:
        parser.error(f"unknown fact: {', '.join(unknown)}. Use any of: {', '.join(WORDS)}")
    try:
        if args.facts:
            print(answer(args.facts, args.name))
        else:
            from ontology_reasoning import results
            for obj, sentence in results(OUT / MORE_OBJECTS_FILE)["reasons"].items():
                print(f"{obj}: {sentence}")
    except ValueError as error:
        parser.error(str(error))
    except ImportError as error:
        parser.error(f"{error}. This needs owlready2, which the course image has")


if __name__ == "__main__":
    main()
