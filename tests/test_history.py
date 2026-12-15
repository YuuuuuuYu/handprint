import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "skills/handprint/scripts/read_history.py"
SPEC = importlib.util.spec_from_file_location("read_history", SCRIPT)
history = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(history)


class SessionHistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.scratch = Path(directory.name)
        self.root = self.scratch / "project"
        self.root.mkdir()
        self.other = self.scratch / "project-unrelated"
        self.other.mkdir()
        self.homes = {provider: self.scratch / provider for provider in ("codex", "claude", "gemini")}

    def write(self, provider, filename, rows):
        path = self.homes[provider] / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        content = "\n".join(map(json.dumps, rows)) if path.suffix == ".jsonl" else json.dumps(rows)
        path.write_text(content, encoding="utf-8")
        return path

    def run_history(self, *args):
        command = [str(SCRIPT), "--root", str(self.root), *map(str, args)]
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch.object(history, "homes", return_value=self.homes), patch.object(sys, "argv", command):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = history.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def history_json(self, *args):
        code, stdout, stderr = self.run_history(*args)
        self.assertEqual(code, 0, stderr)
        return json.loads(stdout)

    @staticmethod
    def codex(event, **payload):
        return {"type": event, "payload": payload}

    def test_codex_discovery_archives_and_paging_do_not_leak_other_projects(self):
        codex = self.codex
        meta = codex("session_meta", id="active", cwd=str(self.root))
        turn = codex("response_item", type="message", id="u1", role="user",
                     content=[{"type": "input_text", "text": "Set the limit to 50."}])
        active = self.write("codex", "sessions/2026/12/15/rollout-a.jsonl", [
            meta, codex("event_msg", type="user_message", message="Set the limit to 50."),
            turn, codex("response_item", type="message", id="a1", role="assistant",
                        content=[{"type": "output_text", "text": "Implemented the requested limit."}]),
            codex("response_item", type="message", role="developer", content="Hidden context"),
            codex("turn_context", cwd=str(self.other)),
            codex("response_item", type="message", role="user", content="Other project turn."),
        ])
        older = self.write("codex", "archived_sessions/rollout-b.jsonl", [
            dict(meta, payload={"id": "old", "cwd": str(self.root / "src")}),
            codex("event_msg", type="user_message", message="Earlier requested decision."),
        ])
        unrelated = self.write("codex", "sessions/rollout-c.jsonl", [
            dict(meta, payload={"id": "foreign", "cwd": str(self.other)}),
            codex("response_item", type="message", role="user", content="Unrelated decision."),
        ])
        result = self.history_json()
        self.assertEqual({item["path"] for item in result["sessions"]}, {str(active), str(older)})
        first = self.history_json("--session", active, "--limit", 1)
        self.assertEqual(first["messages"], [{"ref": "codex/active/u1", "role": "user",
                                               "part": 1, "text": "Set the limit to 50."}])
        second = self.history_json("--session", active, "--offset", first["next_offset"])
        self.assertIsNone(second["next_offset"])
        self.assertEqual([item["ref"] for item in second["messages"]], ["codex/active/a1"])
        earlier = self.history_json("--session", older)
        self.assertEqual(earlier["messages"][0]["text"], "Earlier requested decision.")
        self.assertEqual(self.history_json("--session", unrelated)["messages"], [])

    def test_claude_reads_unfiltered_project_turns_and_omits_tool_results(self):
        cwd = str(self.root)
        path = self.write("claude", "projects/project/a.jsonl", [
            {"type": "queue-operation"},
            {"type": "user", "cwd": cwd, "sessionId": "a", "uuid": "question",
             "message": {"content": "Keep the existing rules."}},
            {"type": "user", "cwd": cwd, "sessionId": "a",
             "message": {"content": [{"type": "tool_result", "content": "Tool result"}]}},
            {"type": "assistant", "cwd": cwd, "sessionId": "a", "uuid": "reply",
             "message": {"content": [{"type": "text", "text": "Done."}]}},
        ])
        self.assertEqual(self.history_json()["sessions"][0]["path"], str(path))
        result = self.history_json("--session", path)
        self.assertEqual([item["ref"] for item in result["messages"]],
                         ["claude/a/question", "claude/a/reply"])
        self.assertEqual(self.history_json("--transcript", path)["messages"], result["messages"])

    def test_gemini_matches_registry_and_replays_session_edits(self):
        self.write("gemini", "projects.json", {"projects": {str(self.root): "local",
                                                             str(self.other): "foreign"}})
        legacy = self.write("gemini", "tmp/local/chats/session-old.json", {
            "sessionId": "old", "messages": [{"id": "p", "type": "user", "content": "Earlier rule."}],
        })
        current = self.write("gemini", "tmp/local/chats/session-now.jsonl", [
            {"sessionId": "current", "projectHash": "hash"},
            {"id": "p", "type": "user", "content": [{"text": "Requested limit."}]},
            {"id": "discard", "type": "gemini", "content": "Discarded answer."},
            {"$rewindTo": "discard"},
            {"id": "reply", "type": "gemini", "content": "Earlier draft."},
            {"$patch": {"updates": [{"id": "reply", "content": "Current answer."}]}},
        ])
        unrelated = self.write("gemini", "tmp/foreign/chats/session-other.json", {
            "sessionId": "other", "messages": [],
        })
        self.assertEqual({item["path"] for item in self.history_json()["sessions"]},
                         {str(legacy), str(current)})
        self.assertEqual([item["text"] for item in self.history_json("--session", current)["messages"]],
                         ["Requested limit.", "Current answer."])
        code, _, stderr = self.run_history("--session", unrelated)
        self.assertEqual(code, 2)
        self.assertIn("outside the recognized", stderr)

    def test_explicit_export_can_map_to_current_checkout_and_split_long_turn(self):
        path = self.write("gemini", "export.json", {"messages": [
            {"id": "one", "role": "user", "content": "x" * (history.PART_LENGTH + 3)},
        ]})
        first = self.history_json("--transcript", path, "--limit", 1)
        second = self.history_json("--transcript", path, "--offset", first["next_offset"])
        self.assertEqual(first["messages"][0]["ref"], second["messages"][0]["ref"])
        self.assertEqual(second["messages"][0]["text"], "xxx")
        self.assertIsNone(second["next_offset"])


if __name__ == "__main__":
    unittest.main()
