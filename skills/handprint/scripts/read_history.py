"""List project-local agent sessions and page through their conversation turns."""

import argparse
from collections import Counter
from contextlib import closing, nullcontext
from functools import lru_cache
import hashlib
from itertools import chain, islice
import json
import os
from pathlib import Path
import sys

TEXT_PART_TYPES = {None, "text", "input_text", "output_text"}
ROLES = {"user": "user", "assistant": "ai", "gemini": "ai", "model": "ai", "ai": "ai"}
INJECTED_PREFIXES = ("<environment_context>", "<user_instructions>", "# AGENTS.md instructions",
                     "<local-command-", "<command-name>")
PART_LENGTH = 4000


def text_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(filter(None, (text_content(part) for part in content)))
    if isinstance(content, dict) and content.get("type") in TEXT_PART_TYPES:
        return text_content(content.get("text"))
    return ""


def json_lines(path, warnings):
    with path.open(encoding="utf-8-sig") as stream:
        for index, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                warnings.add("A session contains malformed or incomplete JSONL lines.")
                continue
            if isinstance(entry, dict):
                yield index, entry


def project_match(cwd, root):
    return isinstance(cwd, str) and Path(cwd).is_absolute() and within_project(cwd, root)


@lru_cache(maxsize=1024)
def within_project(cwd, root):
    path = Path(cwd).resolve()
    if not path.is_relative_to(root):
        return False
    # A checkout nested under this project can have its own independent history.
    while path != root:
        if (path / ".git").exists():
            return False
        path = path.parent
    return True


def homes():
    home = Path.home()
    return {
        "codex": Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser(),
        "claude": Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude").expanduser(),
        "gemini": Path(os.environ.get("GEMINI_CLI_HOME") or home).expanduser() / ".gemini",
    }


def gemini_folders(home, root, warnings):
    tmp = home / "tmp"
    names = {hashlib.sha256(str(root).encode("utf-8")).hexdigest()}
    try:
        with (home / "projects.json").open(encoding="utf-8-sig") as stream:
            registry = json.load(stream).get("projects", {})
        for project, name in registry.items():
            if isinstance(name, str) and Path(name).name == name and project_match(project, root):
                names.add(name)
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError) as error:
        warnings.add(f"Gemini project registry unavailable ({type(error).__name__}).")

    if tmp.is_dir():
        for folder in tmp.iterdir():
            if not folder.is_dir() or folder.is_symlink():
                continue
            try:
                declared = (folder / ".project_root").read_text(encoding="utf-8").strip()
            except FileNotFoundError:
                continue
            except (OSError, UnicodeError):
                warnings.add("A Gemini project directory marker could not be read.")
                continue
            if project_match(declared, root):
                names.add(folder.name)
    return [tmp / name / "chats" for name in sorted(names)]


def store_folders(root, warnings):
    home = homes()
    try:
        gemini = gemini_folders(home["gemini"], root, warnings)
    except OSError:
        warnings.add("Gemini session folders could not be listed.")
        gemini = []
    return {
        "codex": [home["codex"] / "sessions", home["codex"] / "archived_sessions"],
        "claude": [home["claude"] / "projects"],
        "gemini": gemini,
    }


def store_logs(folder, provider, warnings):
    def unreadable(error):
        if not isinstance(error, FileNotFoundError):
            warnings.add(f"Some {provider} session directories could not be read.")

    for directory, children, filenames in os.walk(folder, onerror=unreadable):
        if provider == "claude":
            children[:] = [name for name in children if name != "subagents"]
        for name in sorted(filenames):
            path = Path(directory) / name
            if path.is_symlink():
                continue
            if provider == "gemini" and name.startswith("session-") and path.suffix in {".jsonl", ".json"}:
                yield path
            elif provider != "gemini" and path.suffix == ".jsonl":
                yield path


def codex_cwd(entry):
    if entry.get("type") in {"session_meta", "turn_context"}:
        return entry.get("payload", {}).get("cwd")
    return None


def catalog(root, folders, warnings):
    sessions = []
    for provider, sources in folders.items():
        for folder in sources:
            for path in store_logs(folder, provider, warnings):
                try:
                    if provider != "gemini":
                        rows = json_lines(path, warnings)
                        with closing(rows):
                            scoped = any(project_match(codex_cwd(entry) if provider == "codex"
                                                       else entry.get("cwd"), root)
                                         for _, entry in rows)
                        if not scoped:
                            continue
                    sessions.append({"provider": provider, "path": str(path.absolute()),
                                     "modified": path.stat().st_mtime})
                except (OSError, UnicodeError):
                    warnings.add(f"Some {provider} sessions could not be read.")
    return sorted(sessions, key=lambda row: (row["modified"], row["path"]))


def codex_messages(rows, root):
    session = None
    cwd = None
    primary = []
    fallback = []
    for line, entry in rows:
        payload = entry.get("payload", {})
        if entry.get("type") == "session_meta":
            session = payload.get("session_id") or payload.get("id")
        cwd = codex_cwd(entry) or cwd
        if root is not None and not project_match(cwd, root):
            continue
        if entry.get("type") == "response_item" and payload.get("type") == "message":
            primary.append((line, payload.get("id"), payload.get("role"), payload.get("content")))
        if entry.get("type") == "event_msg" and payload.get("type") in {"user_message", "agent_message"}:
            role = "user" if payload["type"] == "user_message" else "assistant"
            fallback.append((line, None, role, payload.get("message")))
    # A rollout may contain both representations of the same turn.
    canonical = Counter((role, text_content(content).strip()) for _, _, role, content in primary)
    for item in fallback:
        _, _, role, content = item
        key = (role, text_content(content).strip())
        if canonical[key]:
            canonical[key] -= 1
        else:
            primary.append(item)
    return session, sorted(primary)


def claude_messages(rows, root):
    session = None
    cwd = None
    messages = []
    for line, entry in rows:
        session = entry.get("sessionId") or session
        cwd = entry.get("cwd") or cwd
        if root is not None and not project_match(cwd, root):
            continue
        if entry.get("isSidechain") or entry.get("isMeta") or entry.get("isCompactSummary"):
            continue
        if entry.get("type") in {"user", "assistant"}:
            messages.append((line, entry.get("uuid"), entry["type"],
                             entry.get("message", {}).get("content")))
    return session, messages


def gemini_messages(rows):
    messages = {}
    session = None
    for line, entry in rows:
        session = entry.get("sessionId") or session
        if "$rewindTo" in entry:
            ids = list(messages)
            cut = ids.index(entry["$rewindTo"]) if entry["$rewindTo"] in messages else 0
            for key in ids[cut:]:
                del messages[key]
        elif "$patch" in entry:
            patch = entry["$patch"]
            for update in [patch, *patch.get("updates", [])]:
                key = update.get("id")
                if key in messages and "content" in update:
                    origin, _, role, _ = messages[key]
                    messages[key] = (origin, key, role, update["content"])
            for key in patch.get("removeIds", []):
                messages.pop(key, None)
            if "orderIds" in patch:
                order = patch["orderIds"]
                messages = {key: messages[key] for key in dict.fromkeys([*order, *messages])
                            if key in messages}
        else:
            for message in entry.get("messages", [entry]):
                role = message.get("role") or message.get("type")
                if role in ROLES:
                    key = message.get("id")
                    messages[key or len(messages)] = (line, key, role, message.get("content"))
    return session, list(messages.values())


def transcript_rows(path, warnings):
    if path.suffix == ".json":
        with path.open(encoding="utf-8-sig") as stream:
            document = json.load(stream)
        if isinstance(document, dict) and isinstance(document.get("messages"), list):
            return iter([(1, document)])
        if isinstance(document, list) and all(isinstance(entry, dict) for entry in document):
            return iter(enumerate(document, 1))
        raise ValueError("unsupported JSON transcript structure")
    if path.suffix == ".jsonl":
        return json_lines(path, warnings)
    raise ValueError("use JSON/JSONL, or have the agent read the text export as evidence")


def read_session(path, provider, root, warnings):
    transcript = transcript_rows(path, warnings)
    context = closing(transcript) if hasattr(transcript, "close") else nullcontext(transcript)
    with context as rows:
        if provider is None:
            probe = list(islice(rows, 32))
            if not probe:
                return
            if any(entry.get("type") in {"session_meta", "response_item", "event_msg"}
                   for _, entry in probe):
                provider = "codex"
            elif any(("sessionId" in entry and "cwd" in entry)
                     or isinstance(entry.get("message"), dict) for _, entry in probe):
                provider = "claude"
            else:
                provider = "gemini"
            rows = chain(probe, rows)
        if provider == "codex":
            session, messages = codex_messages(rows, root)
        elif provider == "claude":
            session, messages = claude_messages(rows, root)
        else:
            session, messages = gemini_messages(rows)
    session = session or path.stem
    for line, key, role, content in messages:
        text = text_content(content).strip()
        if role not in ROLES or not text or text.startswith(INJECTED_PREFIXES):
            continue
        ref = f"{provider}/{session}/{key or f'line-{line}'}"
        for start in range(0, len(text), PART_LENGTH):
            yield {"ref": ref, "role": ROLES[role], "part": start // PART_LENGTH + 1,
                   "text": text[start:start + PART_LENGTH]}


def page(messages, offset, limit):
    batch = list(islice(messages, offset, offset + limit + 1))
    return {"messages": batch[:limit],
            "next_offset": offset + limit if len(batch) > limit else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--session", type=Path, help="read a session returned by discovery")
    sources.add_argument("--transcript", type=Path, help="read an explicitly supplied export")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    if args.offset < 0 or not 1 <= args.limit <= 40:
        parser.error("offset must be nonnegative and limit must be between 1 and 40")
    root = args.root.resolve()
    warnings = set()
    if not root.is_dir():
        parser.error("root must be an existing project directory")
    try:
        if args.transcript:
            result = page(read_session(args.transcript, None, None, warnings),
                          args.offset, args.limit)
        else:
            folders = store_folders(root, warnings)
            if args.session:
                path = args.session.resolve()
                provider = next((name for name, dirs in folders.items()
                                 if any(path.is_relative_to(folder.resolve()) for folder in dirs)), None)
                if provider is None:
                    raise ValueError("session is outside the recognized history directories")
                result = page(read_session(path, provider, root, warnings), args.offset, args.limit)
            else:
                result = {"sessions": catalog(root, folders, warnings)}
        if args.offset == 0 and "messages" in result and not result["messages"]:
            warnings.add("No conversation messages could be read from this source for the selected project.")
        print(json.dumps({**result, "warnings": sorted(warnings)}, ensure_ascii=True))
    except (OSError, ValueError, TypeError, AttributeError) as error:
        print(f"handprint history: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
