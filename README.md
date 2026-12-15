# Handprint

[한국어](README.ko.md)

Handprint estimates how much of a file's or project's final behavior, design, and constraints reflect the user's intent and how much comes from the AI's independent judgment. The score counts meaningful decisions that are present in the result. Lines of code, time spent, prompt length, and commit counts carry no weight.

A user who specifies a payment limit owns that decision even if the AI writes all the implementation. An AI that independently chooses an observable retry policy contributes a separate decision when that policy is implemented.

## Install

Copy [skills/handprint](skills/handprint) into the target project's skill directory. Codex CLI, Claude Code, and Gemini CLI use the same [Agent Skills](https://agentskills.io/specification) package. The installation path and invocation syntax depend on the host.

| Agent | Project skill directory | Invoke |
| --- | --- | --- |
| Codex CLI | `.agents/skills/handprint/` | `$handprint` |
| Claude Code | `.claude/skills/handprint/` | `/handprint` |
| Gemini CLI | `.agents/skills/handprint/` | Ask Gemini to use the Handprint skill |
| Other Agent Skills clients | Follow the client's skill directory convention | Use the client's invocation syntax |

With GitHub CLI 2.90.0 or later, you can install directly from the target project. Replace `codex` with `claude-code` or `gemini-cli` as needed.

```sh
gh skill install YuuuuuuYu/handprint handprint --agent codex --scope project
```

## Runtime requirements

- **Python 3.11+** with the standard library. The agent needs permission to read the target workspace and launch Python. Use `python3`, `python`, or `py -3` according to the environment.
- **Git** is optional for scanning ordinary directories. A Git repository and executable are required for `--base`.
- **Markdown export** needs a writable output directory on a filesystem that supports hard links. Handprint uses these to publish the completed report while preserving an existing file.
- The scripts require no Python packages, Node.js, database, or API key.

## Use

The examples use Codex syntax. In Claude Code, replace `$handprint` with `/handprint`.

```text
$handprint
$handprint file src/PaymentService.java
$handprint files src/PaymentService.java docs/payment.md --mode evidence
$handprint project --mode detail --format detailed --md --position bottom
$handprint project --base v1.0.0 --evidence notes/decisions.ndjson --md review.md
```

The default prints only the user and AI shares for the current project. Chat results and Markdown reports are in English.

```text
User 62.5% · AI 37.5%
```

Quote file names that contain spaces. When `file` or `files` is used without paths, Handprint uses an unambiguous selection from the host when available and asks for paths otherwise.

| Argument | What it does | Default |
| --- | --- | --- |
| `project`, `file [path]`, `files [paths...]` | Choose the current project, one file, or multiple files | `project` |
| `--mode [simple\|evidence\|detail]` | Print two shares, the evidence summary, or decision-level evidence | `simple` |
| `--format [compact\|detailed]` | Use concise lines or a structured layout | `compact` |
| `--md [path]` | Save the result to a new Markdown report | Chat only. Bare `--md` writes `handprint.md`. |
| `--position [top\|bottom]` | Place the calculations before or after the supporting material in the Markdown report | `top` |
| `--base [git-ref]` | Analyze net changes from a Git commit or ref | Current project state. Bare `--base` uses `HEAD`. |
| `--transcript <path>` | Add an exported conversation or session log. Repeat for multiple files. | Local project history and the current conversation |
| `--evidence [path.ndjson]` | Import previous-session evidence. Repeat to import multiple files. | No imported evidence |

The output mode and format apply to chat and Markdown. Position applies to the Markdown report only. In simple mode, the report contains just the two shares, so both positions display the same content. An existing report is preserved.

## Session history and permissions

Every run checks the current conversation and discovers retained, readable sessions for the project. Handprint reads matching Codex CLI, Claude Code, and Gemini CLI sessions in batches. For a file or file list, it links decisions from those sessions to the selected files, even when an earlier conversation used a different filename or discussed the behavior without naming the file. The agent interprets the conversation and verifies the final artifacts. Python reads the supported logs, filters the selected scope, and computes the score from the agent's findings.

1. Run Handprint in the project workspace. On a local agent, allow read access to the relevant session directory if the host asks. No administrator or write access to the session store is needed. See the [session locations and lookup rules](skills/handprint/references/session-history.md).
2. If the agent cannot access session history directly, export the relevant sessions from their host or copy the applicable project logs into a location the agent can read. Give each file to Handprint with `--transcript`; for a curated record, use `--evidence`. For example:

   ```text
   $handprint file src/PaymentService.java --transcript history/session.jsonl --mode detail
   ```

3. Use `--mode evidence` or `--mode detail` to see the calculation or access limits reported. Cloud, remote, expired, and deleted records can be unavailable in a local workspace. If Python cannot run, the agent uses available history and the same rubric to calculate from verified evidence.

## Scoring specification

Handprint assigns each decision a weight of 5, 3, or 1 for core, material, or minor impact. It multiplies that weight by the degree of implementation and assigns the resulting points according to the user/AI contribution to that decision. A shared decision linked to several files is counted once in the selected scope.

- **Simple** shows the two shares, or reports that they cannot be calculated when no attribution is supported.
- **Evidence** also shows attribution coverage, implementation of user requirements and AI proposals, proposal acceptance, disagreements, and raw points.
- **Detail** adds the inspected files, links between files and decisions, and each decision's weight, implementation status, allocated points, and evidence.

See the [scoring rubric](skills/handprint/references/rubric.md) for the full rules and the [evidence schema](skills/handprint/references/evidence-schema.md) for supplying additional evidence. An agent interprets the available evidence. The scoring script takes that structured input and performs the calculation without a network call.

## Worked examples

**A request followed exactly is 100% user.** If the user specified the outcome and the AI wrote the result exactly as requested, with no independent decision that changed the outcome, the completed task is **User 100.0% · AI 0.0%**. For example, the user asks the AI to set the payment limit to 50, the AI implements it as specified, and the task ends there. This applies to both a single file and a project whose only scored decision came from that request.

In these examples the user specified a payment limit (weight 5). Retry-related decisions have weight 3 unless stated otherwise. Use `--mode evidence` to see acceptance and coverage, or `--mode detail` to trace decisions to the affected files.

| Case | User / AI share | How Handprint counts it |
| --- | --- | --- |
| AI implements the fully specified limit across service code, tests, and documentation | 100.0% / 0.0% | One reflected user decision |
| AI chooses a retry policy independently and the result uses it | 62.5% / 37.5% | User 5 points and AI 3 points. User response can be unknown. |
| User approves an AI recommendation and it is implemented | 62.5% / 37.5% | User acceptance and implementation are both confirmed. The approved retry design originated with the AI. |
| User approves that recommendation and it is still unimplemented | 100.0% / 0.0% | The known proposal is accepted but has zero implementation points. |
| User changes a material condition of the AI retry design and the revised version is accepted and implemented | 71.9% / 28.1% | The retry design is split 25% user and 75% AI, giving totals of 5.75 and 2.25 points. |
| User rejects the AI retry design and defines the implemented replacement | 100.0% / 0.0% | The replacement earns 3 user points and the rejected proposal records one disagreement. |
| The 62.5% / 37.5% case also contains a reflected decision of unknown origin (weight 3) and a decision of unverified implementation (weight 1) | 62.5% / 37.5% | Identified evidence coverage drops to 66.7% (8 of 12 possible points). |

Proposal acceptance uses explicit user responses. Proposal implementation uses the current files. Evidence coverage is conservative for identified decisions. Missing history can still limit the analysis, and the simple mode displays only the two share estimates.

## Contribute

Issues and pull requests are welcome. Run the tests with `python3 -m unittest discover -s tests`.

## License

[MIT](LICENSE)
