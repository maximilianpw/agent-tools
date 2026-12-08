import argparse
import difflib
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def prefetch(repo, path, rev):
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9._-]*", repo):
        raise ValueError("expected a GitHub owner/repo")
    if any(not re.fullmatch(r"[A-Za-z0-9._-]+", p) or p in {".", "..", ".git"}
           for p in path.split("/")):
        raise ValueError("expected a repository-relative skill directory")
    if rev != "HEAD" and not re.fullmatch(r"[a-f0-9]{40}", rev):
        raise ValueError("--rev must be a full Git commit")
    result = json.loads(subprocess.check_output([
        "nix-prefetch-git", "--quiet", "--url", f"https://github.com/{repo}.git",
        "--rev", rev, "--root-dir", path, "--sparse-checkout", f"/{path}/",
        "--non-cone-mode",
    ]))
    root = Path(result["path"])
    for file in root.rglob("*"):
        if file.is_symlink() and not file.resolve(strict=True).is_relative_to(root):
            raise ValueError(f"{path}: symlink escapes the skill directory: {file.name}")
    return result, (root / "SKILL.md").read_text().splitlines(keepends=True)


def commit(file, before, lock):
    # Lock the stable parent inode: rename replaces the file inode.
    fd = os.open(file.parent, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if (file.read_bytes() if file.exists() else None) != before:
            raise ValueError(f"{file} changed concurrently; retry")
        with tempfile.NamedTemporaryFile(dir=file.parent, delete=False, mode="w") as tmp:
            json.dump(lock, tmp, indent=2, sort_keys=True)
            tmp.write("\n")
        os.replace(tmp.name, file)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description="Manage a Nix skill lock in this checkout")
    parser.add_argument("--lock", type=Path, default=Path("skills.lock.json"))
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add")
    add.add_argument("repo", help="GitHub owner/repo")
    add.add_argument("--skill", required=True, dest="id")
    add.add_argument("--path", help="defaults to skills/<id>")
    add.add_argument("--harness", action="append", choices=["opencode"])
    commands.add_parser("list")
    for command in ["remove", "diff", "update"]:
        sub = commands.add_parser(command)
        sub.add_argument("id")
        if command != "remove":
            sub.add_argument("--rev", default="HEAD")
    add.add_argument("--rev", default="HEAD")
    args = parser.parse_args()
    before = args.lock.read_bytes() if args.lock.exists() else None
    lock = json.loads(before) if before is not None else {"version": 1, "skills": {}}
    if lock["version"] != 1 or not isinstance(lock["skills"], dict):
        raise ValueError("expected a version 1 skills lock")
    skills = lock["skills"]
    if args.command == "list":
        for id, entry in sorted(skills.items()):
            print(id, entry["repo"], entry["path"], entry["rev"], ",".join(entry.get("harnesses", ["all"])), sep="\t")
        return
    id = args.id
    if args.command == "add":
        if id in skills or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", id):
            raise ValueError(f"invalid or already locked skill id: {id}")
        entry = {"repo": args.repo, "path": args.path or f"skills/{id}"}
        if args.harness:
            entry["harnesses"] = sorted(set(args.harness))
        skills[id] = entry
    elif id not in skills:
        raise ValueError(f"unknown skill: {id}")
    else:
        entry = skills[id]
    if args.command == "remove":
        del skills[id]
    else:
        new, markdown = prefetch(entry["repo"], entry["path"], args.rev)
        if args.command != "add":
            if new["hash"] == entry["hash"]:
                print(f"{id}: skill directory unchanged")
                return
            old, previous = prefetch(entry["repo"], entry["path"], entry["rev"])
            if old["hash"] != entry["hash"]:
                raise ValueError(f"{id}: old directory does not match the lock")
            print(f"{id}: {entry['rev']} -> {new['rev']}", flush=True)
            sys.stdout.writelines(difflib.unified_diff(previous, markdown, "locked/SKILL.md", "candidate/SKILL.md"))
            sys.stdout.flush()
            stat = subprocess.run(["git", "--no-pager", "diff", "--no-index", "--stat", old["path"], new["path"]])
            if stat.returncode not in (0, 1):
                stat.check_returncode()
            if args.command == "diff":
                return
        entry.update(rev=new["rev"], hash=new["hash"])
    commit(args.lock, before, lock)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"agent-skills: {error}")
