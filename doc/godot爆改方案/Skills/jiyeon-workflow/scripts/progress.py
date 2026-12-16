"""RevGodot progress: run from the live source checkout. No third-party dependencies."""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

sys.dont_write_bytecode = True
import tasks


def write(path, text):
    data = text.encode("utf-8-sig")
    if path.exists() and path.read_bytes() == data:
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def safe(s):
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["check", "refresh", "finish"])
    cli.add_argument("task", nargs="?", type=str.upper)
    for arg in ("result", "evidence", "limits"):
        cli.add_argument("--" + arg, default="")
    args = cli.parse_args()
    root = Path(__file__).resolve().parents[3]
    if not (root / "sync_plugin.py").is_file() or not (root.parent.parent / "SConstruct").is_file():
        cli.error("Run the source Skills script in the engine repository, never the plugin copy.")
    table = root / tasks.TABLE
    home = table.with_name("README.md")
    out = root / "codex_plugin/研发进度"
    out.mkdir(exist_ok=True)
    lock = out / ".writing"
    lock.mkdir()
    try:
        source = table.read_text(encoding="utf-8-sig")
        items = tasks.parse(source)
        k = args.task
        if k and k not in items:
            cli.error("Unknown task")
        if args.action == "finish":
            if k and items[k]["paused"]:
                cli.error("Task is paused")
            if not k or items[k]["done"]:
                cli.error("Missing ID or task already complete")
            if items[k]["blocked_by"]:
                cli.error("Blocked by " + str(items[k]["blocked_by"]))
            vals = [v.strip() for v in (args.result, args.evidence, args.limits)]
            if not all(vals) or any(len(v.splitlines()) != 1 for v in vals):
                cli.error("Provide single-line --result --evidence --limits")
            source = source.replace("|⬜|" + k + "|", "|✅|" + k + "|", 1)
            source = source.rstrip() + f"\n\n## {k} 完工记录 · {date.today()}\n\n"
            source += "\n".join(f"- {a} · {v}" for a,v in zip(("成果","验收","限制"),vals)) + "\n"
            items = tasks.parse(source)
        history = {}
        for match in re.finditer(r"^## ([A-Z]\d+) 完工记录 · (\d{4}-\d\d-\d\d)\s*\n(.*?)(?=^## |\Z)",source,re.M|re.S):
            key,day,body = match.groups()
            if key in history or not body.strip():
                cli.error("Duplicate or empty record: " + key)
            history[key]=(day,body.strip())
        if set(history) != {i for i,t in items.items() if t["done"]} or any(t["blocked_by"] for t in items.values() if t["done"]):
            cli.error("Task states, prerequisites and completion records disagree")
        ready = [i for i,t in items.items() if not t["done"] and not t["paused"] and not t["blocked_by"]]
        nxt = next((i for i in tasks.PRIORITY + ready if i in ready),None)
        label = nxt or "全部完成"
        count,total = len(history),len(items)
        summary = f"已完成 {count}/{total}，下一项 {label}。"
        source = re.sub(r"建议下一项 .*?。",f"建议下一项 **{label}**。",source,count=1)
        source = re.sub(r"共 \d+ 项有效任务，已完成 \d+ 项",f"共 {total} 项有效任务，已完成 {count} 项",source,count=1)
        overview = re.sub(r"(?m)^(\[每日开发任务表与完成记录\].*? · ).*$",lambda m:m[1]+summary,home.read_text(encoding="utf-8-sig"))
        md = ["# RevGodot 研发进度",summary,"[完整任务表](研发进度表.csv) · 根据源码工作树的每日开发任务表生成。插件缓存只作快照，请勿手改。","## 可开始"]
        md.extend(f"- {i} · {items[i]['goal']}" for i in ready)
        md.extend(f"暂停 {i} · {t['goal']}" for i,t in items.items() if t["paused"] and not t["done"])
        md.append("## 已完成与验收证据")
        for i,(day,body) in reversed(list(history.items())):
            md += [f"### {i} · {day} · {items[i]['goal']}",body]
        buf=io.StringIO()
        writer=csv.writer(buf)
        writer.writerow(["编号","状态","任务与标准","前置","剩余阻塞","技能","完成日期","成果及验收记录"])
        for i,t in items.items():
            status="已完成" if t["done"] else ("已暂停" if t["paused"] else "待前置" if t["blocked_by"] else "可开始")
            day,body=history.get(i,("",""))
            writer.writerow([i,status,safe(t["goal"]),",".join(t["needs"]),",".join(t["blocked_by"]),t["skill"],day,safe(body)])
        files={table:source,home:overview,out/"研发进度.md":"\n\n".join(md)+"\n",out/"研发进度表.csv":buf.getvalue()}
        for path,text in files.items():
            if args.action=="check":
                if not path.exists() or path.read_bytes()!=text.encode("utf-8-sig"):
                    cli.error("Run refresh after checking source records: "+str(path))
            else:
                write(path,text)
        cmd=[sys.executable,root/"sync_plugin.py"]
        if args.action!="check":
            subprocess.run(cmd,check=True)
        subprocess.run(cmd+["--check"],check=True)
        print(summary)
        if k:
            print(json.dumps(items[k],ensure_ascii=False))
    finally:
        lock.rmdir()


if __name__=="__main__":
    run()
