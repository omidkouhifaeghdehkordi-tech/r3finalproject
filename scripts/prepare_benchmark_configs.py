#!/usr/bin/env python3
"""Generate comparable Kautham benchmark XML from verified task queries."""

from pathlib import Path
import copy
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "scenarios/kitchen_sorting"
CONFIGS = (("rrt_r010", "omplRRT", "0.1"),
           ("connect_r010", "omplRRTConnect", "0.1"),
           ("connect_r005", "omplRRTConnect", "0.05"))
EXPERIMENTS = {
    "arm": "problem_01_can1_west_arm_approach.xml",
    "base_empty": "problem_01_pickup_west_to_recycling_base_empty.xml",
}
SCENARIO_BENCHMARK = "kitchen_sorting_benchmarking"


def write(tree, path):
    ET.indent(tree, space="    ")
    tree.write(path, encoding="unicode", xml_declaration=True)
    print(path.relative_to(ROOT))


def main():
    for experiment, template in EXPERIMENTS.items():
        source = ET.parse(SCENE / template).getroot()
        problem_files = []
        for alias, planner, range_value in CONFIGS:
            root = copy.deepcopy(source)
            root.set("name", f"benchmark_{experiment}_{alias}")
            root.find("./Planner/Parameters/Name").text = planner
            for parameter in root.findall("./Planner/Parameters/Parameter"):
                if parameter.get("name") == "Range":
                    parameter.text = range_value
            target = SCENE / f"benchmark_{experiment}_{alias}.xml"
            write(ET.ElementTree(root), target)
            problem_files.append((alias, target.name))
        outputs = [(f"kitchen_sorting_{experiment}_{kind}", f"benchmark_{experiment}_{kind}", count)
                   for kind, count in (("smoke", 1), ("10runs", 10))]
        if experiment == "arm":  # also under the file name that the course asks for
            outputs.append((SCENARIO_BENCHMARK, SCENARIO_BENCHMARK, 10))
        for benchmark_name, stem, count in outputs:
            benchmark = ET.Element("Benchmark", Name=benchmark_name)
            for alias, filename in problem_files:
                ET.SubElement(benchmark, "Problem", File=filename, PlannerAlias=alias)
            for name, value in (("maxTime", "15.0"), ("maxMem", "8000.0"),
                                ("runCount", str(count)), ("displayProgress", "false"),
                                ("filename", f"{stem}.log")):
                ET.SubElement(benchmark, "Parameter", Name=name, Value=value)
            write(ET.ElementTree(benchmark), SCENE / f"{stem}.xml")


if __name__ == "__main__":
    main()
