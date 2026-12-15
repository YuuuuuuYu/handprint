# Evidence and scoring data

## Optional previous-session evidence

Supply UTF-8 NDJSON. Each nonempty line is an object with a `role` (`user`, `ai`, or `unknown`), a source `ref`, and a short `summary`. Optional context such as paths or chronology may accompany those fields. Attribute reflection only after checking current artifacts.

```json
{"role":"user","ref":"session-14/message-3","summary":"Require a 15-minute expiration","paths":["src/session.py"]}
{"role":"ai","ref":"session-14/message-5","summary":"Proposed expiring the sessions on read"}
```

## Scorer input

Send one JSON object on standard input with `snapshot` copied from the scope inspector and the following arrays. IDs must be unique within each array. Use `limits` for gaps in conversation access, partial inspection, known conflicts or other limits of the data. All evidence entries are short strings identifying and summarizing the source. Write summaries, evidence explanations, and analysis limits in English for the report. Preserve original identifiers, file paths, and source locators. Use portable project-relative paths with forward slashes.

| Key | Fields |
| --- | --- |
| `decisions` | `id`, `summary`, `paths`, `weight`, `reflection`, `user_fraction`, `evidence` |
| `requirements` | `id`, `summary`, `paths` or `decision_ids`, `weight`, `reflection`, `evidence`, optional `active` (defaults to true) |
| `proposals` | `id`, `summary`, `paths` or `decision_ids`, `weight`, `reflection`, `evidence`, optional `response` and `disagreement` |
| `limits` | Strings describing limits of the analysis |

Reflection uses `full`, `partial`, `none`, or `unknown`. Proposal response uses `approved`, `apply`, `revised`, `rejected`, or `unknown`. Use the latest explicit user response. Use `revised` only when the user accepted the revised proposal. Leave the response `unknown` for a revision request still awaiting a conclusion, and set `disagreement` to true for a substantive objection or revision request. Keep `response` independent of artifact reflection. For example, use `approved` with `none` when the user approved a proposal whose absence from the result is confirmed. A historic proposal can link to the scope through intended paths even if none of its changes survived. Give non-reflected requirements and proposals their intended paths when known. A project-wide requirement with no known path may be included in a full project analysis.

```json
{
  "snapshot": {
    "scope": "file", "paths": ["src/session.py"], "head": null, "base": null,
    "files": {"src/session.py": {"state": "file", "sha256": "example"}},
    "skipped": {}
  },
  "limits": [],
  "decisions": [
    {
      "id": "expiry", "summary": "15-minute session expiration",
      "paths": ["src/session.py"], "weight": 5, "reflection": "full",
      "user_fraction": 1, "evidence": ["user turn 3", "src/session.py:18"]
    }
  ],
  "requirements": [
    {
      "id": "r1", "summary": "15-minute expiration", "decision_ids": ["expiry"],
      "weight": 5, "reflection": "full", "evidence": ["user turn 3", "src/session.py:18"]
    }
  ],
  "proposals": []
}
```
