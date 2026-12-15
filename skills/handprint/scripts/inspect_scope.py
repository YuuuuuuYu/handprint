"""Discover the working-tree files and evidence for a Handprint run."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

EXCLUDED = {".git", ".venv", "node_modules", "vendor", "dist", "build", "target",
            "coverage", "__pycache__", ".next"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".pdf",
                   ".zip", ".gz", ".jar", ".woff", ".woff2", ".mp3", ".mp4"}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          check=True).stdout


def optional_git(root, *args):
    try:
        return git(root, *args)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


def decode_paths(data):
    return [os.fsdecode(item) for item in data.split(b"\0") if item]


def repo_path(arg, root):
    path = Path(os.path.abspath(Path.cwd() / arg))
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f"path must name a file inside the project: {arg}")
    if not path.parent.resolve().is_relative_to(root):
        raise ValueError(f"path points outside the project: {arg}")
    return path.relative_to(root).as_posix()


def changes(root, base):
    old_paths = {}
    changed = set()
    fields = iter(decode_paths(git(root, "diff", "--name-status", "-z", "-M", base, "--")))
    for status in fields:
        path = next(fields)
        if status.startswith(("R", "C")):
            new_path = next(fields)
            old_paths[new_path] = path
            changed.add(new_path)
        else:
            changed.add(path)
    return changed, old_paths


def project_paths(root, has_git):
    if has_git:
        return set(decode_paths(git(root, "ls-files", "--cached", "--others",
                                    "--exclude-standard", "-z")))
    result = set()
    for directory, folders, files in os.walk(root):
        folders[:] = sorted(set(folders) - EXCLUDED)
        result.update((Path(directory) / file).relative_to(root).as_posix()
                      for file in files)
    return result


def file_state(path):
    if path.is_symlink():
        return "symlink", hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    if not path.exists():
        return "deleted", None
    if not path.is_file():
        return "unsupported", None
    with path.open("rb") as stream:
        prefix = stream.read(8192)
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    kind = "binary" if b"\0" in prefix or path.suffix.lower() in BINARY_SUFFIXES else "file"
    return kind, digest


def load_evidence(paths):
    records = []
    for path in paths:
        with Path(path).open(encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                    if (not isinstance(item, dict)
                            or item.get("role") not in {"user", "ai", "unknown"}
                            or any(not isinstance(item.get(key), str) or not item[key].strip()
                                   for key in ("ref", "summary"))):
                        raise ValueError("expected role, ref and summary")
                except ValueError as error:
                    raise ValueError(f"{path}:{number}: {error}") from error
                records.append(item)
    return records


def inspect(args):
    cwd = Path.cwd()
    top = optional_git(cwd, "rev-parse", "--show-toplevel")
    root = Path(os.fsdecode(top.rstrip(b"\n"))).resolve() if top else cwd
    head = optional_git(root, "rev-parse", "--verify", "HEAD") if top else None
    base = None
    if args.base:
        if not top:
            raise ValueError("--base requires a Git project")
        base = optional_git(root, "rev-parse", "--verify", "--end-of-options",
                            f"{args.base}^{{commit}}")
        if not base:
            raise ValueError(f"unknown Git commit or ref: {args.base}")
        base = base.decode().strip()
    if args.scope == "project" and args.paths:
        raise ValueError("project does not take paths")
    if args.scope == "file" and len(args.paths) != 1:
        raise ValueError("file takes exactly one path")
    if args.scope == "files" and not args.paths:
        raise ValueError("files requires at least one path")
    explicit = {repo_path(path, root) for path in args.paths}
    paths = project_paths(root, bool(top)) if args.scope == "project" else explicit
    aliases = {}
    changed = set()
    if top and (base or head):
        comparison = base or head.decode().strip()
        changed, aliases = changes(root, comparison)
        changed.update(decode_paths(git(root, "ls-files", "--others",
                                        "--exclude-standard", "-z")))
        if args.scope == "project":
            paths = changed if base else paths | changed
        elif base:
            paths &= changed
    for path in explicit:
        if not (root / path).exists() and not (root / path).is_symlink():
            tracked = optional_git(root, "ls-files", "--", path) if top else None
            if not tracked and path not in changed and path not in aliases.values():
                raise ValueError(f"file does not exist and no deletion was found: {path}")
        if (root / path).is_dir() and not (root / path).is_symlink():
            raise ValueError(f"expected a file: {path}")

    excluded = set()
    if args.md:
        output = Path(os.path.abspath(cwd / args.md))
        if output.is_relative_to(root):
            excluded.add(output.relative_to(root).as_posix())
    evidence_paths = [filename for filename in args.evidence if filename is not None]
    for filename in evidence_paths + args.transcript:
        path = Path(os.path.abspath(cwd / filename))
        if path.is_relative_to(root):
            excluded.add(path.relative_to(root).as_posix())

    files, skipped = {}, {}
    for name in sorted(paths):
        path = root / name
        if name in excluded or (not explicit and EXCLUDED.intersection(Path(name).parts)):
            skipped[name] = "excluded"
            continue
        if not path.parent.resolve().is_relative_to(root):
            skipped[name] = "outside project"
            continue
        try:
            kind, digest = file_state(path)
        except OSError:
            skipped[name] = "unreadable"
            continue
        if not explicit and kind in {"binary", "symlink", "unsupported"}:
            skipped[name] = kind
            continue
        files[name] = {"state": kind, "sha256": digest}
        if name in aliases:
            files[name]["previous_path"] = aliases[name]

    return {"snapshot": {"scope": args.scope, "paths": sorted(explicit), "base": base,
                         "head": head.decode().strip() if head else None,
                         "files": files, "skipped": skipped},
            "root": str(root), "evidence": load_evidence(evidence_paths)}


def main():
    # argparse's intermixed parser accepts flags before or after the path list.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", nargs="?", default="project", choices=("file", "files", "project"))
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--base", nargs="?", const="HEAD")
    parser.add_argument("--evidence", nargs="?", action="append", default=[])
    parser.add_argument("--transcript", action="append", default=[])
    parser.add_argument("--md", nargs="?", const="handprint.md")
    try:
        result = inspect(parser.parse_intermixed_args())
        print(json.dumps(result, ensure_ascii=True))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"handprint: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
