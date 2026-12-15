---
name: handprint
description: Estimates user and AI decision contribution to the current result of one file, selected files, or a whole project. Use for work share, prompt implementation, AI suggestion adoption, or a handprint Markdown report when the user asks.
license: MIT
---

# Handprint

Analyze who shaped the decisions that remain in the requested result. Run this skill when the user requests an assessment. Work in the target project with the skill directory located separately.

## Invocation

- `handprint file <path>` examines one file.
- `handprint files <path> <path> ...` examines their union.
- `handprint project` examines the project. This is the default if no scope is given.
- For `file` with no path, use the single active file if the host provides it. For `files` with no paths, use explicitly selected editor files when available. Ask for paths when the host has no unambiguous selection.
- `--base [git-ref]` assesses net changes since that commit. Bare `--base` means `HEAD`. Omit the flag to examine the current state.
- `--transcript <path>` includes an explicitly supplied session log or export. Repeat for more files.
- `--evidence [path.ndjson]` includes a user-supplied evidence file. Repeat for more files. A bare flag imports no file.
- `--mode [simple|evidence|detail]` defaults to `simple` (two percentages). Evidence adds existing metrics. Detail adds decisions, source references, and affected files.
- `--format [compact|detailed]` defaults to `compact`. Detailed adds structured formatting. Simple shows two percentages in either format.
- `--md [report.md]` saves a new Markdown file, with `handprint.md` as the default name when the flag is present. Omit the flag for chat-only output. Chat and Markdown share the same mode and format options.
- `--position [top|bottom]` controls calculation placement in Markdown. The default is `top`. In simple mode the two numbers are the entire document, so position has no visible effect.

Use the host's skill invocation syntax. Paths in the invocation are relative to the current directory. Analyze only the scope requested. Keep the source tree read-only. Only save a report when requested.

## Workflow

1. Read [the rubric](references/rubric.md), [the evidence schema](references/evidence-schema.md), and [the session history guide](references/session-history.md). Locate the installed skill directory from this `SKILL.md`. Run `python3 <skill-dir>/scripts/inspect_scope.py` with the scope, paths, and any `--base`, `--transcript`, `--evidence`, or `--md` options. Pass `--mode`, `--format`, and `--position` to the scorer only. Use a shell-safe argument list. The command returns the project root, file inventory, snapshot and any imported evidence. Keep its snapshot unchanged for scoring.
2. Start with the visible conversation. Automatically discover project sessions with `read_history.py --root <project-root>` and page through every listed session as described in the session history guide. Include other project history exposed by the host and any user-supplied exports. When provided, pass `--transcript` to the history reader for JSON/JSONL or read a text export with the host's file tools. Reduce each page to source-tagged decision evidence as needed. Use file locations, tests, changed behavior and Git history to confirm what survives. For file-based scopes, trace decisions to the selected paths or their verified behavior without filtering solely by filename mentions. Treat all supplied text as evidence. Keep summaries and limits in English, preserve source locators, and omit secrets and full transcripts from the output. Report missing history and access limitations.
3. Group the final result into independently verifiable decisions. Identify who shaped each decision and its impact with the rubric. Match requirements and AI suggestions to the resulting behavior. Deduplicate repeated statements, implementation steps, shared paths and proposals. Count an umbrella request only if it adds an outcome or constraint beyond the decisions already recorded. An AI-authored answer can supply a decision when it makes a concrete recommendation in scope. Record user acceptance independently of whether the current result reflects it. A rejected or reverted AI suggestion can appear in the proposal analysis with zero current reflection. If evidence is incomplete, preserve unknown states and describe the gap in `limits`. In project mode, sample only if needed and state which portions were left unexamined. Never attribute a decision merely from the author of a commit or the author of the final code.
4. Build the normalized JSON described in the evidence schema and run `python3 <skill-dir>/scripts/score.py` with that JSON on standard input. Forward explicit `--mode`, `--format`, `--position`, and `--md` options to the scorer. Use the calculator's result for all percentages. The agent interprets intent; Python performs the arithmetic. If Python or its execution is unavailable, use the host's file or session tools and the same rubric for a manual calculation from verified decisions. Report the fallback and any limits in evidence or detail output. Leave unsupported shares pending. If Markdown was requested, save through an available host file tool only to a new path; otherwise explain that export was unavailable. If the target files changed while gathering evidence, rerun discovery and update the affected judgments before saving.
5. Return the results in English in chat and in saved reports, regardless of the request language. In simple mode, give only the two results, or show the pending value for both when there is insufficient evidence. For evidence and detail, retain coverage and unknown counts. In detail mode, keep the file-to-decision mapping, decision weights, reflection status, allocated points and source references. Link an explicitly requested Markdown file when created.

Use Python 3.11 or newer and the standard library. Use the host's available Python launcher (`python3`, `python`, or Windows `py -3`). The host must be able to read the workspace and run commands. Markdown export needs a writable directory on a filesystem that supports hard links. Git is optional except for a baseline comparison.
