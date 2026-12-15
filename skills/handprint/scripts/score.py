"""Validate and score a normalized Handprint analysis from standard input."""

import argparse
from fractions import Fraction
import hashlib
import html
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tempfile

VERSION = "0.2"
REFLECTION = {"full": Fraction(1), "partial": Fraction(1, 2), "none": Fraction(0),
              "unknown": None}
ACCEPTED = {"approved", "apply", "revised"}
RESPONSE = ACCEPTED | {"rejected", "unknown"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def relative_path(value):
    if not string(value) or "\\" in value:
        return False
    path = PurePosixPath(value)
    return bool(path.parts) and not path.is_absolute() and ".." not in path.parts and str(path) == value


def unique_records(value, field):
    need(isinstance(value, list), f"{field} must be an array")
    records = {}
    for record in value:
        need(isinstance(record, dict) and string(record.get("id")), f"{field} requires ids")
        key = record["id"]
        need(key not in records, f"duplicate {field} id: {key}")
        records[key] = record
    return records


def read_analysis(data):
    need(isinstance(data, dict), "expected an analysis object")
    snapshot = data.get("snapshot")
    need(isinstance(snapshot, dict) and snapshot.get("scope") in ("project", "file", "files"),
         "snapshot.scope must be project, file or files")
    files = snapshot.get("files")
    need(isinstance(files, dict) and all(relative_path(path) for path in files),
         "snapshot.files must map project-relative paths")
    aliases = set()
    for path, entry in files.items():
        need(isinstance(entry, dict) and entry.get("state") in
             ("file", "deleted", "binary", "symlink", "unsupported"), f"bad file state: {path}")
        old = entry.get("previous_path")
        if old is not None:
            need(relative_path(old), f"bad previous path: {path}")
            aliases.add(old)
    skipped = snapshot.get("skipped", {})
    need(isinstance(skipped, dict) and all(relative_path(path) and string(reason)
                                         for path, reason in skipped.items()), "invalid skipped files")
    limits = data.get("limits", [])
    need(isinstance(limits, list) and all(string(item) for item in limits),
         "limits must be an array of explanations")

    groups = {name: unique_records(data.get(name, []), name)
              for name in ("decisions", "requirements", "proposals")}
    evidence_files = set(files) | aliases
    for group, records in groups.items():
        for key, record in records.items():
            where = f"{group}.{key}"
            need(string(record.get("summary")), f"{where}: missing summary")
            weight = record.get("weight")
            need(type(weight) is int and weight in (1, 3, 5), f"{where}: invalid weight")
            state = record.get("reflection")
            need(isinstance(state, str) and state in REFLECTION, f"{where}: invalid reflection")
            links = record.get("decision_ids", [])
            need(isinstance(links, list) and all(string(link) and link in groups["decisions"]
                                                for link in links), f"{where}: unknown decision id")
            paths = record.get("paths", [])
            need(isinstance(paths, list) and all(relative_path(path) for path in paths),
                 f"{where}: expected project-relative paths")
            evidence = record.get("evidence")
            need(isinstance(evidence, list) and evidence and all(string(ref) for ref in evidence),
                 f"{where}: add at least one evidence reference")
            if group == "decisions":
                share = record.get("user_fraction")
                need("user_fraction" in record and (share is None or
                     type(share) in (int, float) and share in (0, .25, .5, .75, 1)),
                     f"{where}: invalid user_fraction")
                need(bool(paths), f"{where}: a decision needs affected paths")
            elif group == "requirements":
                need(type(record.get("active", True)) is bool, f"{where}: active must be boolean")
            else:
                response = record.get("response", "unknown")
                need(isinstance(response, str) and response in RESPONSE, f"{where}: invalid response")
                need(type(record.get("disagreement", False)) is bool,
                     f"{where}: disagreement must be boolean")

    whole_project = snapshot["scope"] == "project" and not snapshot.get("base")
    explicit_paths = set(snapshot.get("paths", [])) if not snapshot.get("base") else set()

    def selected(group, record):
        if whole_project and group != "decisions":
            return True
        paths = set(record.get("paths", []))
        for link in record.get("decision_ids", []):
            paths.update(groups["decisions"][link]["paths"])
        return bool(paths & (evidence_files | explicit_paths))

    scoped = {group: [record for record in records.values() if selected(group, record)]
              for group, records in groups.items()}
    for record in scoped["decisions"]:
        if record["reflection"] in ("full", "partial"):
            need(bool(set(record["paths"]) & evidence_files),
                 f"{record['id']}: reflected decision needs a file in the inspected snapshot")
    return snapshot, limits, scoped


def ratio(numerator, denominator):
    if not denominator:
        return None
    value = Fraction(numerator, denominator) * 1000
    return int(value + Fraction(1, 2))


def percentage(tenths):
    if tenths is None:
        return "N/A"
    return f"{tenths // 10}.{tenths % 10}%"


def metric(records):
    checked = [item for item in records if item["reflection"] != "unknown"]
    points = sum(item["weight"] * REFLECTION[item["reflection"]] for item in checked)
    return ratio(points, sum(item["weight"] for item in checked)), len(records) - len(checked)


def decision_points(decision):
    reflection = REFLECTION[decision["reflection"]]
    share = decision["user_fraction"]
    if reflection is None:
        return None
    points = decision["weight"] * reflection
    if share is None:
        return (0, 0, points)
    user = points * Fraction(share)
    return (user, points - user, 0)


def tally(snapshot, limits, groups):
    user = ai = unresolved = Fraction(0)
    unknown_reflection = 0
    possible_points = 0
    for decision in groups["decisions"]:
        points = decision_points(decision)
        if points is None:
            unknown_reflection += 1
            possible_points += decision["weight"]
            continue
        user += points[0]
        ai += points[1]
        unresolved += points[2]

    user_pct = ratio(user, user + ai)
    coverage = ratio(user + ai, user + ai + unresolved + possible_points)
    partial = bool(limits or unresolved or unknown_reflection or
                   any(reason in {"unreadable", "outside project"}
                       for reason in snapshot.get("skipped", {}).values()) or
                   any(value["state"] in {"binary", "symlink", "unsupported"}
                       for value in snapshot["files"].values()))
    status = ("Insufficient evidence" if user_pct is None else
              "Limited evidence" if partial else "Calculated")
    requirements = [item for item in groups["requirements"] if item.get("active", True)]
    proposals = groups["proposals"]
    req_pct, req_unknown = metric(requirements)
    ai_pct, ai_unknown = metric(proposals)
    responses = [item.get("response", "unknown") for item in proposals]
    response_unknown = responses.count("unknown")
    answered = len(responses) - response_unknown
    accepted = sum(response in ACCEPTED for response in responses)

    lines = [status]
    if user_pct is not None:
        lines[0] += f" · User {percentage(user_pct)} · AI {percentage(1000 - user_pct)}"
    lines[0] += f" · Evidence coverage {percentage(coverage)}"
    lines.extend([
        f"Requirements implemented {percentage(req_pct)} · Implementation unknown {req_unknown}",
        f"AI proposals implemented {percentage(ai_pct)} · Implementation unknown {ai_unknown}",
        f"AI proposals accepted {percentage(ratio(accepted, answered))}"
        f" ({accepted}/{answered}) · Response unknown {response_unknown}",
        f"Disagreements {sum(item.get('disagreement', False) or item.get('response') == 'rejected' for item in proposals)}",
        f"User {float(user):g} pts · AI {float(ai):g} pts · Attribution unknown {float(unresolved):g} pts"
        f" · Decisions with unknown implementation {unknown_reflection}",
    ])
    return user_pct, lines


def cell(value):
    escaped = html.escape(" ".join(str(value).split()))
    return escaped.replace("|", "&#124;").replace("`", "&#96;").replace("[", "&#91;")


def section(title, headers, rows, expanded):
    result = ["", f"## {title}", ""]
    if not rows:
        return result + ["N/A"]
    if expanded:
        result.extend(["| " + " | ".join(headers) + " |",
                       "| " + " | ".join("---" for _ in headers) + " |"])
        result.extend("| " + " | ".join(map(cell, row)) + " |" for row in rows)
    else:
        result.extend("- " + " · ".join(cell(value) for value in row if value != "")
                      for row in rows)
    return result


def decision_rows(items, group):
    rows = []
    for item in sorted(items, key=lambda row: row["id"]):
        if group == "decisions":
            share = item["user_fraction"]
            origin = "Attribution unknown" if share is None else f"User {share:.0%} / AI {1-share:.0%}"
            points = decision_points(item)
            state = origin
            if points is not None:
                user, ai, unknown = points
                state += f" (User {float(user):g} pts / AI {float(ai):g} pts / Unknown {float(unknown):g} pts)"
        elif group == "requirements":
            state = "Active" if item.get("active", True) else "Canceled or superseded"
        else:
            state = {"approved": "Approved", "apply": "Requested implementation", "revised": "Accepted after revision",
                     "rejected": "Rejected", "unknown": "Response unknown"}[item.get("response", "unknown")]
            if item.get("disagreement") or item.get("response") == "rejected":
                state += " · Disagreement"
        related = item.get("paths", []) + item.get("decision_ids", [])
        reflected = {"full": "Full", "partial": "Partial", "none": "Not implemented",
                     "unknown": "Unknown"}[item["reflection"]]
        rows.append([item["id"], item["summary"], f"Weight {item['weight']}",
                     reflected, state, ", ".join(related), ", ".join(item["evidence"])])
    return rows


def detail_sections(snapshot, limits, groups, expanded):
    snapshot_bytes = json.dumps(snapshot, sort_keys=True, ensure_ascii=True).encode()
    digest = hashlib.sha256(snapshot_bytes).hexdigest()
    sections = ["", "## Analysis scope", "",
                f"- Formula version `{VERSION}`",
                f"- Scope `{snapshot['scope']}`",
                f"- Snapshot `{digest}`",
                f"- Baseline {cell(snapshot.get('base') or 'Current project state')}",
                f"- Current commit {cell(snapshot.get('head') or 'None')}",
                f"- Files inspected {len(snapshot['files'])} · Files excluded {len(snapshot.get('skipped', {}))}",
                *[f"- {cell(item)}" for item in limits]]
    files = snapshot["files"]
    by_path = {}
    for item in groups["decisions"]:
        for path in item["paths"]:
            by_path.setdefault(path, set()).add(item["id"])
    rows = []
    for path, info in sorted(files.items()):
        previous = info.get("previous_path", "")
        ids = by_path.get(path, set()) | by_path.get(previous, set())
        rows.append([path, info["state"], ", ".join(sorted(ids)), previous,
                     info.get("sha256") or ""])
    for path, reason in sorted(snapshot.get("skipped", {}).items()):
        rows.append([path, reason, "", "", ""])
    sections += section("Decisions by file", ("File", "Status", "Decision IDs", "Previous path", "SHA-256"),
                        rows, expanded)
    if snapshot["scope"] != "file" and groups["decisions"]:
        sections += ["", "A decision linked to several files is counted once in the total."]
    for title, name in (("Decisions", "decisions"), ("User requirements", "requirements"),
                        ("AI proposals", "proposals")):
        headers = ("ID", "Summary", "Weight", "Implementation", "Attribution or status",
                   "Related files or decisions", "Evidence")
        sections += section(title, headers, decision_rows(groups[name], name), expanded)
    return sections


def render(snapshot, limits, groups, user_pct, lines, mode, output_format, position="top"):
    expanded = output_format == "detailed"
    if mode == "simple":
        user = percentage(user_pct) if user_pct is not None else "N/A"
        ai = percentage(1000 - user_pct) if user_pct is not None else "N/A"
        separator = "\n" if expanded else " · "
        return f"User {user}{separator}AI {ai}\n"

    title = ["# Handprint contribution share", ""] if expanded else []
    summary = [f"- {line}" for line in lines] if expanded else list(lines)
    if mode == "detail":
        details = detail_sections(snapshot, limits, groups, expanded)
        if position == "bottom":
            summary = details[1:] + ["", "## Results", ""] + summary
        else:
            summary += details
    elif position == "bottom":
        summary = summary[1:] + [summary[0]]
    return "\n".join(title + summary) + "\n"


def save_report(path, content):
    # Link the completed temporary file so concurrent runs cannot overwrite a report.
    output = Path(path)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        temporary = Path(directory) / "report.md"
        temporary.write_text(content, encoding="utf-8")
        os.link(temporary, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--md", nargs="?", const="handprint.md",
                        help="create a new Markdown report (default path: handprint.md)")
    parser.add_argument("--mode", nargs="?", const="simple", default="simple",
                        choices=("simple", "evidence", "detail"),
                        help="content to include in the output (default: simple)")
    parser.add_argument("--format", nargs="?", const="compact", default="compact",
                        choices=("compact", "detailed"),
                        help="presentation layout (default: compact)")
    parser.add_argument("--position", nargs="?", const="top", default="top",
                        choices=("top", "bottom"),
                        help="position of the calculation in Markdown only (default: top)")
    args = parser.parse_args()
    try:
        snapshot, limits, groups = read_analysis(json.load(sys.stdin))
        user_pct, lines = tally(snapshot, limits, groups)
        if args.md:
            markdown = render(snapshot, limits, groups, user_pct, lines,
                              args.mode, args.format, args.position)
            save_report(args.md, markdown)
        summary = render(snapshot, limits, groups, user_pct, lines,
                         args.mode, args.format)
        print(summary, end="")
    except (ValueError, OSError) as error:
        print(f"handprint: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
