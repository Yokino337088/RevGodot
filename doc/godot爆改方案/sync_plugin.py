"""Refresh the local, distributable Codex plugin from JiYeon source skills and design notes."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys

BASE = Path(__file__).resolve().parent
DEST = BASE / "codex_plugin"
BOOK = "技术文档"


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check", action="store_true")
    verify = args.parse_args().check
    plugin = json.loads((DEST / ".codex-plugin/plugin.json").read_text(encoding="utf-8-sig"))
    catalog = json.loads((BASE / ".agents/plugins/marketplace.json").read_text(encoding="utf-8-sig"))
    entry = catalog["plugins"][0]
    if plugin["name"] != entry["name"] or (BASE / entry["source"]["path"]).resolve() != DEST:
        raise SystemExit("Plugin and catalog disagree")
    source = BASE / "Skills"
    skills = {p.parent.name for p in source.glob("*/SKILL.md")}
    planner = source / "jiyeon-workflow/scripts/tasks.py"
    report = json.loads(subprocess.check_output(
        [sys.executable, "-X", "utf8", planner, "--root", BASE, "--all"], encoding="utf-8"))
    if {t["skill"] for t in report["tasks"].values()} != skills:
        raise SystemExit("Skill and task coverage differ")
    files = {}
    for origin, target in [(source, DEST / plugin["skills"]), (BASE / BOOK, DEST / BOOK)]:
        for p in origin.rglob("*"):
            if not p.is_file() or p.suffix not in {".md", ".svg", ".py", ".yaml"}:
                continue
            out = target / p.relative_to(origin)
            if not out.resolve().is_relative_to(DEST) or out.is_symlink():
                raise SystemExit(f"Unexpected path: {out}")
            text = p.read_text(encoding="utf-8-sig")
            if p.name == "每日开发任务表.md":
                text = text.replace("[Windows x64 构建脚本](../../../misc/scripts/jiyeon_build_windows.py)",
                                    "仓库内的 " + chr(96) + "misc/scripts/jiyeon_build_windows.py" + chr(96))
            if p.suffix == ".md":
                for ref in re.findall(r"\]\(([^)]+)\)", text):
                    if "://" not in ref and not (p.parent / ref.split("#")[0]).exists():
                        raise SystemExit(f"Missing reference: {ref}")
            files[out] = text
    for target in (DEST / "skills", DEST / BOOK):
        for path in target.rglob("*"):
            if path.is_file() and path.suffix in {".md", ".svg", ".py", ".yaml"} and path not in files:
                raise SystemExit(f"Review obsolete file: {path}")
    for out, text in files.items():
        if not out.exists() or out.read_text(encoding="utf-8-sig") != text:
            if verify:
                raise SystemExit(f"Out of date: {out}")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8", newline="\n")
    print(f"{plugin['name']} {plugin['version']} | {len(skills)} skills | {report['total']} tasks | {len(files)} files")


if __name__ == "__main__":
    main()
