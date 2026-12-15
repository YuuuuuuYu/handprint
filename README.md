# Handprint

[한국어](README.ko.md)

Handprint is an agent skill that estimates the user's and AI's share of the decisions reflected in a file or project. It also tracks how much of the user's request was implemented, which AI proposals made it into the result, and how much of the attribution is supported by evidence.

## Install

Copy [skills/handprint](skills/handprint) into the target project's skill directory. Handprint needs Python 3.11 or newer. Git is used when available and is required for `--base`.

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

## Use

The examples use Codex syntax. In Claude Code, replace `$handprint` with `/handprint`.

```text
$handprint
$handprint file src/PaymentService.java
$handprint files src/PaymentService.java docs/payment.md --mode evidence
$handprint project --mode detail --format detailed --md --position bottom
$handprint project --base v1.0.0 --evidence notes/decisions.ndjson --md review.md
```

The default prints only the user and AI shares for the current project. Quote file names that contain spaces. When `file` or `files` is used without paths, Handprint uses an unambiguous selection from the host when available and asks for paths otherwise.

| Argument | What it does | Default |
| --- | --- | --- |
| `project`, `file [path]`, `files [paths...]` | Choose the current project, one file, or multiple files | `project` |
| `--mode [simple\|evidence\|detail]` | Print two shares, the evidence summary, or decision-level evidence | `simple` |
| `--format [compact\|detailed]` | Use concise lines or a structured layout | `compact` |
| `--md [path]` | Save the result to a new Markdown report | Chat only. Bare `--md` writes `handprint.md`. |
| `--position [top\|bottom]` | Place the calculations before or after the supporting material in the Markdown report | `top` |
| `--base [git-ref]` | Analyze net changes from a Git commit or ref | Current project state. Bare `--base` uses `HEAD`. |
| `--evidence [path.ndjson]` | Import previous-session evidence. Repeat to import multiple files. | No imported evidence |

The output mode and format apply to chat and Markdown. Position applies to the Markdown report only. In simple mode, the report contains just the two shares, so both positions display the same content. An existing report is preserved.

## Scoring specification

Handprint assigns each decision a weight of 5, 3, or 1 for core, material, or minor impact. It multiplies that weight by the degree of implementation and assigns the resulting points according to the user/AI contribution to that decision. A shared decision linked to several files is counted once in the selected scope.

- **Simple** shows the two shares, or reports that they cannot be calculated when no attribution is supported.
- **Evidence** also shows attribution coverage, implementation of user requirements and AI proposals, disagreements, and raw points.
- **Detail** adds the inspected files, links between files and decisions, and each decision's weight, implementation status, allocated points, and evidence.

See the [scoring rubric](skills/handprint/references/rubric.md) for the full rules and the [evidence schema](skills/handprint/references/evidence-schema.md) for importing prior context. An agent interprets the available evidence. The scoring script takes that structured input and performs the calculation without a network call.

## Contribute

Issues and pull requests are welcome. Run the tests with `python3 -m unittest discover -s tests`.

## License

[MIT](LICENSE)
