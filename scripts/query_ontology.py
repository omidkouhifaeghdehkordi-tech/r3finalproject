#!/usr/bin/env python3
"""Ask the reasoned ontology the questions in ontologies/QUERIES.md.

    python3 scripts/query_ontology.py
    python3 scripts/query_ontology.py 5

HermiT runs first, so the answers include what it infers. No file is changed.
Needs owlready2 and Java, which the course image has.
"""

import argparse
import re

from ontology_contract import BASE, OUT

QUERIES = OUT / "QUERIES.md"


def read_queries():
    """{number: (question, OWL file, columns, SPARQL)}. The prefix of a query names the file."""
    found = {}
    for number, question, text in re.findall(r"^## (\d+)\. (.+?)\n+```sparql\n(.+?)```",
                                             QUERIES.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL):
        filename = re.search(rf"^PREFIX : <{re.escape(BASE)}([\w.]+)#>$", text, re.MULTILINE)[1]
        columns = re.findall(r"\?(\w+)", re.search(r"^SELECT (.+)$", text, re.MULTILINE)[1])
        found[int(number)] = (question, filename, columns, text)
    return found


def reasoned_world(filename):
    """The OWL file after HermiT, with every inferred class written down.

    HermiT, as Owlready2 calls it, writes only the most specific class of an individual. SPARQL
    does not reason, so it would miss the others.
    """
    from owlready2 import Thing, ThingClass
    from ontology_reasoning import reasoned
    onto = reasoned(OUT / filename)
    for thing in onto.individuals():
        for kind in list(thing.INDIRECT_is_a):
            if isinstance(kind, ThingClass) and kind is not Thing and kind not in thing.is_a:
                thing.is_a.append(kind)
    return onto.world


def answers(numbers=None):
    """For each query: its number, the question, the OWL file, the columns and the rows."""
    queries, worlds = read_queries(), {}
    for number in numbers or queries:
        question, filename, columns, text = queries[number]
        if filename not in worlds:
            worlds[filename] = reasoned_world(filename)
        rows = sorted([getattr(value, "name", value) for value in row]
                      for row in worlds[filename].sparql(text))
        yield number, question, filename, columns, rows


def table(columns, rows):
    lines = [columns, *([f"{value:g}" if isinstance(value, float) else str(value) for value in row]
                        for row in rows)]
    widths = [max(map(len, column)) for column in zip(*lines)]
    return "\n".join("  " + "  ".join(f"{value:{width}}" for value, width in zip(line, widths)).rstrip()
                     for line in lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("numbers", nargs="*", type=int, metavar="NUMBER", help="otherwise all questions")
    args = parser.parse_args()
    if not read_queries().keys() >= set(args.numbers):
        parser.error(f"choose from the questions {', '.join(map(str, read_queries()))}")
    try:
        for number, question, filename, columns, rows in answers(args.numbers):
            print(f"{number}. {question}  [{filename}]")
            print(table(columns, rows) if rows else "  nothing")
            print()
    except ImportError as error:
        parser.error(f"{error}. This needs owlready2, which the course image has")


if __name__ == "__main__":
    main()
