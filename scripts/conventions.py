#!/usr/bin/env python3
"""conventions: the project's choices for the playbook's conventions, and the log of every override.

  python3 scripts/conventions.py list [--active]
  python3 scripts/conventions.py show git.flow
  python3 scripts/conventions.py set git.flow gitflow --reason "the client's release process needs a develop branch" --by "Dana Ortiz"
  python3 scripts/conventions.py set git.flow github-flow --by "Dana Ortiz"        back to the recommendation
  python3 scripts/conventions.py check
  python3 scripts/conventions.py exception git.pull_request_required --task "..." [--task "..."] --reason "..." --by "..."
  python3 scripts/conventions.py close D-004 --done "what was done"
  python3 scripts/conventions.py migrate-log [--out _inbox]

The playbook recommends; a project may choose differently (onboarding/conventions.md). A choice that differs from the
recommendation needs a reason. `set` writes the choice into conventions: in project.yml and an entry in
project/internal/hub-operations/playbook-deviations.yml together, so the two never drift: setting a convention back
to its recommendation removes the choice and retires the entry. `check` (also run by validate.py) fails when the two
disagree. `list --active` is the preflight line list. The choice is read as YAML, so a list is written [a, b].
Rules that protect the client or the data (visibility, secrets, client safety, the approval gates) are not
conventions and cannot be set here. A task-scoped convention (working without a pull request) is recorded as an
exception for one approved task with `exception`, brought into the base branch by its own pull request before the task
starts, and then used with scripts/sync.py --exception. `close` refuses an exception whose record is not on the base branch.
`migrate-log` turns an older repo's free-text playbook-deviations.md into proposals in _inbox/, one per entry, each
with a suggested convention and kind where one clearly matches. It writes nothing to the log and leaves the old file
alone: the person decides each proposal, the agent records the accepted ones with `set` or `exception`, and the person
deletes the old file when every entry is decided.
Exit codes: 0 done, 1 check failed or bad input.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_root, load_yaml  # noqa: E402
import _conventions as C  # noqa: E402


def dump_block(key, value):
    return yaml.safe_dump({key: value}, sort_keys=False, width=120, allow_unicode=True)


def replace_top_level(text, key, block):
    """Replace a top-level YAML key's block in text (keeping every other line and comment), or append it."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, l in enumerate(lines) if re.match(rf"{re.escape(key)}\s*:", l)), None)
    if start is None:
        if block is None:
            return text
        return text.rstrip("\n") + "\n" + block
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or lines[end][0] in " \t"):
        end += 1
    return "".join(lines[:start]) + (block or "") + "".join(lines[end:])


def write_log(root, entries, today):
    C.write_log(root, entries, today)


LEGACY = "project/internal/hub-operations/playbook-deviations.md"


def legacy_entries(text):
    """The entries of a free-text deviations file: each table row after a header row, and each bullet."""
    out, in_table = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            if not in_table:            # the first row of a table is its header
                in_table = True
                continue
            text_ = " | ".join(c for c in cells if c)
            if text_:
                out.append(text_)
            continue
        in_table = False
        m = re.match(r"[-*]\s+(.*)", s)
        if m and m.group(1).strip():
            out.append(m.group(1).strip())
    return out


def migrate_log(root, reg, entries, out):
    src = root / LEGACY
    if not src.exists():
        print(f"ERROR: {LEGACY} not found; nothing to migrate"); return 1
    rows = legacy_entries(src.read_text(encoding="utf-8"))
    known = {str(e.get("reason", "")).strip() for e in entries}
    rows = [r for r in rows if r not in known]
    if not rows:
        print(f"conventions: {LEGACY} has no entries left to migrate"); return 0
    props = []
    for i, text in enumerate(rows, 1):
        low = text.lower()
        cid = next((c for c in reg if c.lower() in low or c.split(".", 1)[1].replace("_", " ") in low), "")
        kind = "exception" if cid and reg[cid].get("scope") == "task" else "override"
        nxt = (f"python3 scripts/conventions.py exception {cid} --task \"...\" --reason \"...\" --by \"...\"" if kind == "exception" else
               f"python3 scripts/conventions.py set {cid or '<convention id>'} <choice> --reason \"...\" --by \"...\"")
        props.append({"id": f"P-deviations-{i:02d}", "target": C.LOG,
                      "proposal": {"text": text, "kind": kind, "convention": cid, "next": nxt},
                      "evidence": [{"source": LEGACY, "ref": f"entry {i}"}],
                      "confidence": "medium" if cid else "low", "visibility": "internal", "status": "proposed"})
    clash = [p["id"] for p in props if (out / f"{p['id']}.yml").exists()]
    if clash:
        print(f"ERROR: {len(clash)} migration proposal(s) are already in {out.name}/ ({clash[0]}...). Nothing was written."); return 1
    out.mkdir(parents=True, exist_ok=True)
    for p in props:
        (out / f"{p['id']}.yml").write_text(yaml.safe_dump(p, sort_keys=False, width=120, allow_unicode=True), encoding="utf-8")
    matched = sum(1 for p in props if p["proposal"]["convention"])
    print(f"conventions: {len(props)} proposal(s) written to {out.name}/ ({matched} with a suggested convention). Nothing was written to the "
          f"log, and {LEGACY} stays until the person has decided every entry and deletes it.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--today", dest="today_top", help="treat this date as today (for tests)")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--today", help="treat this date as today (for tests)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", parents=[common]); p.add_argument("--active", action="store_true")
    p = sub.add_parser("show", parents=[common]); p.add_argument("id")
    p = sub.add_parser("set", parents=[common]); p.add_argument("id"); p.add_argument("choice"); p.add_argument("--reason", default=""); p.add_argument("--by", required=True)
    sub.add_parser("check", parents=[common])
    p = sub.add_parser("exception", parents=[common]); p.add_argument("id"); p.add_argument("--task", action="append", required=True)
    p.add_argument("--reason", required=True); p.add_argument("--by", required=True)
    p = sub.add_parser("close", parents=[common]); p.add_argument("entry"); p.add_argument("--done", action="append", default=[])
    p = sub.add_parser("migrate-log", parents=[common]); p.add_argument("--out", default="_inbox")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve() if a.root else find_root()
    today = a.today or a.today_top or date.today().isoformat()
    reg = C.registry(root)
    pfile = root / "project.yml"
    project = load_yaml(pfile) if pfile.exists() else {}
    entries, _ = C.log_entries(root)

    if a.cmd == "list":
        if a.active:
            lines = C.active_lines(root)
            print("\n".join(lines) if lines else "conventions: no active overrides or exceptions; the project follows every recommendation")
            return 0
        eff, chosen = C.effective(root, project), C.settings(project)
        for cid, c in reg.items():
            mark = "override" if cid in chosen and not C.same(chosen[cid].get("choice"), c["recommended"]) else "recommended"
            val = eff[cid]
            shown = f"{len(val)} environment(s)" if c.get("type") == "environments" else repr(val)
            print(f"{cid:28} {shown:32} {mark}")
        return 0

    if a.cmd == "show":
        c = reg.get(a.id)
        if not c:
            print(f"ERROR: no convention {a.id}"); return 1
        print(f"{c['id']}: {c['description']}\n  recommended: {c['recommended']!r}\n  alternatives: {c.get('alternatives')}\n  why: {c['why']}")
        print(f"  this project: {C.effective(root, project)[a.id]!r}")
        for e in entries:
            if e.get("convention") == a.id:
                print(f"  {e['id']} {e.get('kind', 'override')} {e['status']}: {e['chosen']!r}, {e['reason']} ({e['decided_by']}, {e['decided_on']})")
        return 0

    if a.cmd == "check":
        structure = load_yaml(C.schemas_dir(root) / "structure.yml")
        errs = C.problems(root, project, structure)
        for e in errs:
            print("ERROR", e)
        print(f"conventions: {'ok' if not errs else str(len(errs)) + ' problem(s)'}")
        return 1 if errs else 0

    if a.cmd == "exception":
        c = reg.get(a.id)
        if not c or c.get("scope") != "task":
            print(f"ERROR: {a.id} is not a convention that allows a task exception"); return 1
        if not a.reason.strip():
            print("ERROR: give the person's reason with --reason"); return 1
        n = max([int(e["id"][2:]) for e in entries if str(e.get("id", "")).startswith("D-")] + [0]) + 1
        entries.append({"id": f"D-{n:03d}", "kind": "exception", "convention": a.id, "recommended": c["recommended"], "chosen": c["alternatives"][0],
                        "reason": a.reason.strip(), "decided_by": a.by, "decided_on": today, "status": "active", "tasks": a.task})
        write_log(root, entries, today)
        print(f"D-{n:03d}: exception to {a.id} for {len(a.task)} approved task(s), recorded. Next, bring this record into the base branch by "
              f"its own pull request (scripts/sync.py --topic exception-D-{n:03d} ...); once it is merged, use it with: scripts/sync.py --exception D-{n:03d}. "
              f"Close it when the tasks are done: scripts/conventions.py close D-{n:03d} --done \"...\"")
        return 0

    if a.cmd == "migrate-log":
        return migrate_log(root, reg, entries, Path(a.out) if Path(a.out).is_absolute() else root / a.out)

    if a.cmd == "close":
        e = next((x for x in entries if x.get("id") == a.entry), None)
        if not e or e.get("kind") != "exception" or e.get("status") != "active":
            print(f"ERROR: {a.entry} is not an active exception"); return 1
        base = C.base_branch(root)
        if not C.entry_on_base(root, a.entry, base):
            print(f"ERROR: {a.entry} is not on {base}, so closing it here would leave no record there. Bring its record into {base} "
                  "by its own pull request first."); return 1
        e["status"], e["retired_on"] = "retired", today
        e["tasks"] = (e.get("tasks") or []) + [f"done: {d}" for d in a.done]
        write_log(root, entries, today)
        print(f"{a.entry} closed"); return 0

    # set
    c = reg.get(a.id)
    if not c:
        print(f"ERROR: no convention {a.id}. See: python3 scripts/conventions.py list"); return 1
    if c.get("scope") == "task":
        print(f"ERROR: {a.id} is not a standing project choice. It is only an exception for one task the person approved: see scripts/sync.py --exception."); return 1
    try:
        choice = yaml.safe_load(a.choice) if a.choice.strip() else ""
    except yaml.YAMLError as e:
        print(f"ERROR: cannot read the choice: {e}"); return 1
    if c.get("type") in ("text", "pattern") and not isinstance(choice, str):
        choice = a.choice
    structure = load_yaml(C.schemas_dir(root) / "structure.yml")
    tp = C.type_problem(c, choice, {d["path"] for d in structure.get("dirs", []) if d.get("stage") == "S2"})
    if tp:
        print(f"ERROR: {a.id} {tp}"); return 1
    default = C.same(choice, c["recommended"])
    if not default and not a.reason.strip():
        print(f"ERROR: {choice!r} differs from the recommendation ({c['recommended']!r}). Give the reason with --reason; an override without one is not recorded."); return 1
    for e in entries:
        if e.get("convention") == a.id and e.get("status") == "active" and e.get("kind", "override") == "override":
            e["status"], e["retired_on"] = "retired", today
    group, name = a.id.split(".", 1)
    conv = (project or {}).get("conventions") or {}
    if default:
        (conv.get(group) or {}).pop(name, None)
        if group in conv and not conv[group]:
            conv.pop(group)
    else:
        conv.setdefault(group, {})[name] = {"choice": choice, "reason": a.reason.strip()}
        n = max([int(e["id"][2:]) for e in entries if str(e.get("id", "")).startswith("D-")] + [0]) + 1
        entries.append({"id": f"D-{n:03d}", "kind": "override", "convention": a.id, "recommended": c["recommended"], "chosen": choice,
                        "reason": a.reason.strip(), "decided_by": a.by, "decided_on": today, "status": "active"})
    text = pfile.read_text() if pfile.exists() else ""
    pfile.write_text(replace_top_level(text, "conventions", dump_block("conventions", conv) if conv else None))
    write_log(root, entries, today)
    if default:
        print(f"{a.id}: back to the recommendation ({c['recommended']!r}); any active override is retired")
    else:
        print(f"{a.id}: set to {choice!r} and logged as {entries[-1]['id']}. Offer once to add a playbook-ledger idea asking whether the "
              f"recommendation itself should change (python3 scripts/feedback.py add --step other --kind idea --raw \"...\").")
    return 0


if __name__ == "__main__":
    sys.exit(main())
