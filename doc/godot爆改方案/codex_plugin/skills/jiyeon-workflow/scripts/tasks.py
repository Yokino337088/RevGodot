"""Read-only work order and dependency validation for RevGodot."""
import argparse
import json
import re
from graphlib import TopologicalSorter
from pathlib import Path

PRIORITY = "B03 L01 B04 A01 A02 A03 A04 A05 H01 H02 A06 A07 R01 R02 R03 R04 E01 I01 N01 N02 N03 N04 V01 Q01".split()
TABLE = Path("技术文档/每日开发任务表.md")
ROUTES = {
    "BH": "coreclr", "NFQC": "domain", "REP": "editor", "V": "canvas",
    "TS": "showtime", "AI": "automation", "L": "performance", "D": "workflow",
}
SPECIAL = {
    "C06": "editor", "C07": "showtime", "C08": "editor",
    "D01": "automation", "D02": "performance", "D03": "automation",
    "D04": "performance", "D05": "performance", "D06": "editor",
    "D07": "showtime", "D10": "coreclr", "D11": "automation",
    "D12": "coreclr", "D13": "automation",
}


def locate(root):
    roots = [root] if root else [Path.cwd(), *Path.cwd().parents, Path(__file__).resolve().parents[3]]
    for base in roots:
        for folder in (base / "doc/godot爆改方案", base):
            if (folder / TABLE).is_file():
                return (folder / TABLE).resolve()
    raise SystemExit("Specify --root <RevGodot repository>")


def parse(source):
    result = {}
    header = ""
    prior = None
    for line in source.splitlines():
        if line.startswith("## "):
            header = line
            prior = None
        if line.startswith("|完成|编号|"):
            explicit = line.startswith("|完成|编号|前置|")
            continue
        if not line.startswith(("|✅|", "|⬜|")):
            continue
        status, key, third, fourth = line.strip("|").split("|")
        if key in result:
            raise ValueError("Duplicate task " + key)
        if explicit:
            deps = re.findall(r"[A-Z]\d\d", third)
            text = fourth
        else:
            deps = [prior] if prior else re.findall(r"[A-Z]\d\d", header.partition("依赖")[2].split("，")[0])
            for child, parent in re.findall(r"([A-Z]\d\d) (?:接|另依赖) ([A-Z]\d\d)", header):
                if key == child:
                    deps.append(parent)
            text = third + " · " + fourth
        route = SPECIAL.get(key) or next(v for k, v in ROUTES.items() if key[0] in k)
        result[key] = dict(done=status == "✅", paused=text.startswith("【暂停】"), needs=deps, skill="jiyeon-" + route, goal=text)
        prior = key
    if not result:
        raise ValueError("No tasks found")
    graph = {k: v["needs"] for k, v in result.items()}
    order = list(TopologicalSorter(graph).static_order())
    missing = set(order) - result.keys()
    if missing:
        raise ValueError(f"Missing tasks: {missing}")
    for v in result.values():
        v["blocked_by"] = [x for x in v["needs"] if not result[x]["done"]]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--task", type=str.upper)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    path = locate(args.root)
    tasks = parse(path.read_text(encoding="utf-8-sig"))
    ready = [k for k, v in tasks.items() if not v["done"] and not v["paused"] and not v["blocked_by"]]
    rank = PRIORITY
    chosen = args.task or next((k for k in rank + ready if k in ready), None)
    if chosen and chosen not in tasks:
        parser.error("Unknown task " + chosen)
    output = dict(source=str(path), total=len(tasks), completed=sum(v["done"] for v in tasks.values()),
                  ready=ready, selected=chosen, details=tasks.get(chosen))
    if args.all:
        output["tasks"] = tasks
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
