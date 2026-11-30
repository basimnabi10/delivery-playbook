#!/usr/bin/env python3
"""sync: the single door for changes. Validate, branch, commit, push, open the pull request.

  python3 scripts/sync.py --function project --topic weekly-update-2026-11-16 -m "Weekly update" [--title T] [--base B] [--dry-run]

Order of work, and it stops at the first failure:
  1. validate.py must pass. If it fails, nothing is branched or committed.
  2. create the branch from where you are (the agent never commits to the base branch). Its name follows the
     project's git.branch_naming convention, <function>/<topic> by default. It does this when
     you are on the base branch or on a detached HEAD (a worktree made from origin/main is detached). On any other
     branch it commits there.
  3. stage everything not ignored, then scan the staged files for secrets
  4. commit, push, and open the pull request with `gh`
If `gh` is missing or not signed in, the exact commands to run yourself are printed instead.
The base branch is --base, else code.merge_branch in registry.yml, else main.

Working without a pull request is not a project setting. It is an exception for one task the person approved:
record it first with `scripts/conventions.py exception git.pull_request_required --task "..." --reason "..." --by "..."`,
and bring that record into the base branch by its own pull request (sync with a topic such as exception-D-nnn); the
person's merge of it is the approval on record. Then run sync with --exception D-nnn, which refuses while the entry is
not on the base branch. sync pushes the branch, opens no pull request, says so, and adds the commit
to the exception's entry in the deviation log. Bringing the branch into the base branch still needs the person.
The pull request title is --title, or else the first line of the commit message.

Stacked pull requests (a backfill in parts): check out the branch of the part below, then run sync with
--base <that branch>. The new branch starts from it, and its pull request targets it instead of main.
The first commit of a new repo is the only one made straight to main, and new_delivery_repo.py makes it.
"""
import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_root, get_path, load_yaml, run  # noqa: E402
import _conventions  # noqa: E402

HERE = Path(__file__).resolve().parent


def group(files):
    g = {}
    for f in files:
        top = f.split("/")[0]
        key = top if top in ("project", "product", "qa", "design", "playbook", "scripts", "out", "_inbox") else "root files"
        g.setdefault(key, []).append(f)
    return g


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    ap.add_argument("--function", required=True, choices=["project", "product", "qa", "design", "pmo"], help="the folder family your change belongs to")
    ap.add_argument("--topic", required=True, help="short kebab-case topic, for example weekly-update-2026-11-16")
    ap.add_argument("-m", "--message", required=True)
    ap.add_argument("--body-file", help="markdown file for the pull request description")
    ap.add_argument("--title", help="pull request title (default: the first line of the commit message)")
    ap.add_argument("--base", help="the branch the pull request targets (default: code.merge_branch, else main); on it, the new branch starts from it")
    ap.add_argument("--exception", metavar="D-nnn", help="an active, approved exception to working with a pull request (see conventions.py exception)")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--dry-run", action="store_true", help="validate and show the plan, change nothing")
    ap.add_argument("--no-pr", action="store_true", help="push the branch but do not open a pull request")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve() if args.root else find_root()
    git = lambda *a, **k: run(["git", *a], cwd=root, **k)  # noqa: E731
    reg = load_yaml(root / "registry.yml") if (root / "registry.yml").exists() else {}
    args.base = args.base or get_path(reg, "code.merge_branch") or get_path(reg, "code.production_branch") or "main"
    conv = _conventions.effective(root)
    exc = None
    if args.exception:
        entries, _ = _conventions.log_entries(root)
        exc = next((e for e in entries if e.get("id") == args.exception), None)
        if not exc or exc.get("kind") != "exception" or exc.get("convention") != "git.pull_request_required" or exc.get("status") != "active":
            print(f"ERROR: {args.exception} is not an active exception for working without a pull request. Record the approved task first "
                  "with scripts/conventions.py exception."); return 2
        if not _conventions.entry_on_base(root, args.exception, args.base, args.remote):
            print(f"ERROR: {args.exception} is not on {args.base} yet. Bring the exception's record into {args.base} by its own pull request "
                  "first (the person's merge is the approval on record), then run this again."); return 2

    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        print("ERROR: not inside a git repo"); return 2
    status = git("status", "--porcelain").stdout.splitlines()
    if not status:
        print("sync: nothing to sync, the working folder has no changes"); return 0
    files = sorted({line[3:].split(" -> ")[-1].strip('"') for line in status})

    v = run([sys.executable, str(HERE / "validate.py"), "--root", str(root)])
    print(v.stdout.rstrip())
    if v.returncode != 0:
        print("\nsync: validate failed. Nothing was branched or committed."); return 2

    pattern = conv.get("git.branch_naming") or "<function>/<topic>"
    branch = pattern.replace("<function>", args.function).replace("<topic>", args.topic)
    if branch == pattern:
        print(f"ERROR: the branch pattern {pattern!r} (git.branch_naming) has no <topic> placeholder"); return 2
    print(f"\nsync plan: branch {branch}, {len(files)} changed file(s)")
    for k, fs in group(files).items():
        print(f"  {k}: {len(fs)}")
    if args.dry_run:
        print("sync: dry run, nothing changed"); return 0

    cur = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    protected = {args.base, "main", "master", get_path(reg, "code.merge_branch") or "main"}
    if cur in protected or cur == "HEAD":   # never commit on a base branch; "HEAD" means detached
        if git("rev-parse", "--verify", "-q", f"refs/heads/{branch}").returncode == 0:
            print(f"ERROR: branch {branch} already exists. Pick another topic."); return 2
        if git("switch", "-c", branch).returncode != 0:
            print("ERROR: could not create the branch"); return 2
        if cur == "HEAD":
            print(f"sync: HEAD was detached; created {branch} from it")
    else:
        branch = cur
        print(f"sync: already on {branch}, committing there")
    if exc is not None:   # record the change under the exception, in the same commit
        entries, _ = _conventions.log_entries(root)
        for e in entries:
            if e.get("id") == exc["id"]:
                e.setdefault("commits", []).append(f"{branch}: {args.message.strip().splitlines()[0]}")
        _conventions.write_log(root, entries)
    git("add", "-A")
    s = run([sys.executable, str(HERE / "scan_visibility.py"), "--root", str(root), "--staged", "--secrets-only"])
    print(s.stdout.rstrip())
    if s.returncode != 0:
        git("reset", "-q")
        print("sync: the secret scan found something. Nothing was committed. Remove it and run sync again."); return 2
    c = git("commit", "-m", args.message)
    if c.returncode != 0:
        print(f"ERROR: commit failed\n{c.stderr or c.stdout}"); return 2
    print(f"sync: committed on {branch}")

    gh = shutil.which("gh")
    push_cmd = f"git push -u {args.remote} {branch}"
    p = git("push", "-u", args.remote, branch)
    if p.returncode != 0:
        print(f"sync: the push failed ({p.stderr.strip().splitlines()[-1] if p.stderr.strip() else 'unknown'}).")
        print(f"Run this yourself, then open the pull request:\n  {push_cmd}"); return 3
    print(f"sync: pushed {branch}")
    if exc is not None:
        print(f"sync: no pull request, under exception {exc['id']} ({'; '.join(exc.get('tasks') or [])}). The commit is recorded in the "
              f"deviation log. Bringing {branch} into {args.base} still needs the person's approval.")
        return 0
    if args.no_pr:
        return 0
    title = args.title or args.message.strip().splitlines()[0]
    body = Path(args.body_file).read_text() if args.body_file else f"{args.message}\n\nChanged: " + ", ".join(f"{k} ({len(v)})" for k, v in group(files).items())
    if gh:
        pr = run(["gh", "pr", "create", "--base", args.base, "--head", branch, "--title", title, "--body", body], cwd=root)
        if pr.returncode == 0:
            print(f"sync: pull request opened: {pr.stdout.strip()}"); return 0
        print(f"sync: gh could not open the pull request ({pr.stderr.strip().splitlines()[-1] if pr.stderr.strip() else 'error'}).")
    print("Open the pull request yourself:\n  " + f'gh pr create --base {args.base} --head {branch} --title "{title}" --fill\n  or on GitHub: compare {branch} with {args.base}.')
    return 0


if __name__ == "__main__":
    sys.exit(main())
