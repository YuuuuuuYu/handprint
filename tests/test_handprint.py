import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/handprint/scripts"


def run(script, *args, cwd=None, data=None):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], cwd=cwd,
                          input=json.dumps(data) if data is not None else None,
                          capture_output=True, text=True)


def decision(key, weight, share, *paths, reflection="full"):
    return {"id": key, "summary": key, "weight": weight, "user_fraction": share,
            "paths": list(paths), "reflection": reflection, "evidence": ["fixture message 1"]}


class HandprintTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in ("implementation.py", "test_implementation.py", "elsewhere.py"):
            (self.root / name).write_text("pass\n", encoding="utf-8")

    def snapshot(self, *args):
        result = run("inspect_scope.py", *args, cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["snapshot"]

    def test_aggregation_and_report_share_a_single_calculation(self):
        snapshot = self.snapshot("files", "implementation.py", "test_implementation.py")
        data = {"snapshot": snapshot, "decisions": [
            decision("limit", 5, 1, "implementation.py"),
            decision("retry", 3, 0, "implementation.py", "test_implementation.py"),
            decision("error", 1, .25, "implementation.py"),
            decision("threshold", 1, None, "implementation.py"),
            decision("removed", 5, 0, "implementation.py", reflection="none"),
            decision("outside", 5, 0, "elsewhere.py"),
        ]}
        report = self.root / "report.md"
        summary = run("score.py", "--mode", "evidence", data=data)
        with_report = run("score.py", "--mode", "detail", "--format", "detailed",
                          "--md", str(report), data=data)
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertEqual(with_report.returncode, 0, with_report.stderr)
        self.assertIn(summary.stdout.splitlines()[0], with_report.stdout)
        self.assertIn("User 58.3% · AI 41.7% · Evidence coverage 90.0%", summary.stdout)
        original = report.read_text(encoding="utf-8")
        self.assertIn(summary.stdout.splitlines()[0], original)
        self.assertEqual(original.count("\n| retry | retry |"), 1)
        self.assertNotIn("| outside |", original)
        refused = run("score.py", "--md", str(report), data=data)
        self.assertEqual(refused.returncode, 2)
        self.assertEqual(original, report.read_text(encoding="utf-8"))

    def test_simple_output_only_contains_shares_in_each_format(self):
        snapshot = self.snapshot("file", "implementation.py")
        data = {"snapshot": snapshot, "decisions": [
            decision("one", 3, .25, "implementation.py"),
        ]}
        compact = run("score.py", "--mode", "simple", data=data)
        self.assertEqual(compact.stdout, "User 25.0% · AI 75.0%\n")
        path = self.root / "simple.md"
        detailed = run("score.py", "--mode", "simple", "--format", "detailed",
                       "--md", str(path), data=data)
        self.assertEqual(detailed.returncode, 0, detailed.stderr)
        self.assertEqual(detailed.stdout, "User 25.0%\nAI 75.0%\n")
        self.assertEqual(path.read_text(encoding="utf-8"), detailed.stdout)
        data["decisions"] = []
        pending = run("score.py", "--mode", "simple", data=data)
        self.assertEqual(pending.stdout, "User N/A · AI N/A\n")

    def test_detail_links_shared_decision_and_shows_allocated_points(self):
        for selection in (("project",), ("file", "implementation.py")):
            with self.subTest(selection=selection):
                snapshot = self.snapshot(*selection)
                data = {"snapshot": snapshot, "decisions": [
                    decision("shared", 3, .25, "implementation.py", "test_implementation.py",
                             reflection="partial"),
                ]}
                detail = run("score.py", "--mode", "detail", "--format", "detailed", data=data)
                self.assertEqual(detail.returncode, 0, detail.stderr)
                self.assertIn("| implementation.py | file | shared |", detail.stdout)
                self.assertEqual(detail.stdout.count("| shared | shared |"), 1)
                self.assertIn("User 0.375 pts / AI 1.125 pts", detail.stdout)
                self.assertIn("fixture message 1", detail.stdout)
                self.assertEqual("| test_implementation.py | file | shared |" in detail.stdout,
                                 selection[0] == "project")

                compact = run("score.py", "--mode", "detail", data=data)
                self.assertIn("- implementation.py · file · shared", compact.stdout)
                self.assertIn("fixture message 1", compact.stdout)
                self.assertNotIn("| File | Status |", compact.stdout)
                evidence = run("score.py", "--mode", "evidence", "--format", "detailed", data=data)
                self.assertIn("Evidence coverage 100.0%", evidence.stdout)
                self.assertNotIn("fixture message 1", evidence.stdout)

    def test_omitted_and_bare_options_use_simple_defaults(self):
        snap = self.snapshot()
        self.assertEqual(snap["scope"], "project")
        source = {"snapshot": snap, "decisions": [decision("one", 3, 1, "implementation.py")]}
        expected = "User 100.0% · AI 0.0%\n"
        result = run("score.py", cwd=self.root, data=source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)
        self.assertFalse((self.root / "handprint.md").exists())

        report = run("score.py", "--mode", "--format", "--position", "--md",
                     cwd=self.root, data=source)
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(report.stdout, expected)
        self.assertEqual((self.root / "handprint.md").read_text(encoding="utf-8"), expected)
        inspection = run("inspect_scope.py", "--md", "--evidence", cwd=self.root)
        self.assertEqual(inspection.returncode, 0, inspection.stderr)
        data = json.loads(inspection.stdout)
        self.assertEqual(data["snapshot"]["skipped"], {"handprint.md": "excluded"})
        self.assertEqual(data["evidence"], [])

    def test_position_reorders_only_markdown(self):
        data = {"snapshot": self.snapshot("file", "implementation.py"),
                "decisions": [decision("one", 3, 1, "implementation.py")]}
        results = {}
        reports = {}
        for mode in ("evidence", "detail"):
            for position in ("top", "bottom"):
                path = self.root / f"{mode}-{position}.md"
                result = run("score.py", "--mode", mode, "--position", position,
                             "--md", str(path), data=data)
                self.assertEqual(result.returncode, 0, result.stderr)
                results[position] = result.stdout
                reports[position] = path.read_text(encoding="utf-8")
            anchor = "Requirements implemented" if mode == "evidence" else "## Decisions"
            share = "User 100.0%"
            self.assertLess(reports["top"].index(share), reports["top"].index(anchor))
            self.assertGreater(reports["bottom"].index(share), reports["bottom"].index(anchor))
            self.assertEqual(results["top"], results["bottom"])
        self.assertEqual((self.root / "implementation.py").read_text(encoding="utf-8"), "pass\n")

    def test_unknown_does_not_create_a_share_and_duplicate_is_rejected(self):
        snapshot = self.snapshot("file", "implementation.py")
        record = decision("unknown", 5, None, "implementation.py")
        data = {"snapshot": snapshot, "decisions": [record]}
        result = run("score.py", "--mode", "evidence", data=data)
        self.assertIn("Insufficient evidence · Evidence coverage 0.0%", result.stdout)
        self.assertNotIn("User 0.0%", result.stdout)
        data["decisions"].append(record)
        duplicate = run("score.py", data=data)
        self.assertEqual(duplicate.returncode, 2)
        self.assertIn("duplicate decisions id", duplicate.stderr)

    def test_requirement_and_proposal_subtotals(self):
        snapshot = self.snapshot("project")
        evidence = ["user turn 2"]
        source = {"paths": ["implementation.py"], "evidence": evidence, "summary": "x"}
        result = run("score.py", "--mode", "evidence", data={"snapshot": snapshot,
            "requirements": [
                dict(source, id="r1", weight=5, reflection="partial"),
                dict(source, id="r2", weight=5, reflection="none", active=False),
                dict(source, id="r3", weight=5, reflection="none", paths=["missing.py"]),
            ],
            "proposals": [
                dict(source, id="p1", weight=3, reflection="full", response="approved"),
                dict(source, id="p2", weight=1, reflection="none", response="rejected"),
                dict(source, id="p3", weight=5, reflection="unknown"),
            ],
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Requirements implemented 25.0%", result.stdout)
        self.assertIn("AI proposals implemented 75.0% · Implementation unknown 1", result.stdout)
        self.assertIn("AI proposals accepted 50.0% (1/2) · Response unknown 1", result.stdout)
        self.assertIn("Disagreements 1", result.stdout)

    def test_acceptance_and_disagreement_are_independent_of_reflection(self):
        snapshot = self.snapshot("project")
        limit = decision("limit", 5, 1, "implementation.py")
        source = {"paths": ["implementation.py"], "weight": 3, "summary": "retry",
                  "evidence": ["fixture message 2"]}
        cases = [
            ("unknown", "full", 0, "62.5%", "100.0%", "N/A (0/0)", 0),
            ("approved", "full", 0, "62.5%", "100.0%", "100.0% (1/1)", 0),
            ("apply", "none", None, "100.0%", "0.0%", "100.0% (1/1)", 0),
            ("revised", "partial", .25, "71.9%", "50.0%", "100.0% (1/1)", 1),
            ("rejected", "none", 1, "100.0%", "0.0%", "0.0% (0/1)", 1),
        ]
        for response, reflection, share, percent, proposal_rate, adoption, disagreement in cases:
            with self.subTest(response=response):
                decisions = [limit]
                if share is not None:
                    decisions.append(decision("retry", 3, share, "implementation.py",
                                              "test_implementation.py"))
                proposal = dict(source, id="p1", reflection=reflection, response=response,
                                disagreement=response == "revised")
                result = run("score.py", "--mode", "evidence", data={
                    "snapshot": snapshot, "decisions": decisions, "proposals": [proposal],
                })
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"User {percent} · AI", result.stdout)
                self.assertIn(f"AI proposals implemented {proposal_rate}", result.stdout)
                self.assertIn(f"AI proposals accepted {adoption}", result.stdout)
                self.assertIn(f"Disagreements {disagreement}", result.stdout)

    def test_coverage_includes_possible_points_for_unknown_reflection(self):
        snapshot = self.snapshot("project")
        decisions = [
            decision("limit", 5, 1, "implementation.py"),
            decision("retry", 3, 0, "implementation.py"),
            decision("legacy", 3, None, "implementation.py"),
            decision("timeout", 1, None, "implementation.py", reflection="unknown"),
            decision("removed", 5, 0, "implementation.py", reflection="none"),
        ]
        result = run("score.py", "--mode", "evidence",
                     data={"snapshot": snapshot, "decisions": decisions})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Limited evidence · User 62.5% · AI 37.5% · Evidence coverage 66.7%", result.stdout)
        self.assertIn("Attribution unknown 3 pts · Decisions with unknown implementation 1", result.stdout)

    def test_baseline_tracks_renames_deletions_and_untracked_changes(self):
        def git(*args):
            return subprocess.run(["git", *args], cwd=self.root, check=True,
                                  capture_output=True, text=True).stdout.strip()

        git("init", "-q")
        git("add", ".")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
            "commit", "-qm", "base")
        git("mv", "implementation.py", "renamed file.py")
        git("rm", "test_implementation.py")
        (self.root / "untracked.py").write_text("pass\n", encoding="utf-8")
        snap = self.snapshot("project", "--base", "HEAD")
        self.assertEqual(set(snap["files"]), {"renamed file.py", "test_implementation.py",
                                             "untracked.py"})
        self.assertEqual(snap["files"]["renamed file.py"]["previous_path"], "implementation.py")
        self.assertEqual(snap["files"]["test_implementation.py"]["state"], "deleted")
        self.assertEqual(snap["base"], git("rev-parse", "HEAD"))
        self.assertEqual(self.snapshot("--base"), snap)
        self.assertIn("test_implementation.py", self.snapshot("project")["files"])

    def test_evidence_file_and_markdown_output_excluded(self):
        (self.root / "prior.ndjson").write_text(
            '{"role":"user","ref":"old:2","summary":"Set limit"}\n', encoding="utf-8")
        (self.root / "report.md").write_text("old report\n", encoding="utf-8")
        (self.root / "export.jsonl").write_text("raw session\n", encoding="utf-8")
        result = run("inspect_scope.py", "project", "--evidence", "prior.ndjson",
                     "--md", "report.md", "--transcript", "export.jsonl", cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["evidence"][0]["ref"], "old:2")
        self.assertEqual(data["snapshot"]["skipped"], {"prior.ndjson": "excluded",
                                                      "report.md": "excluded",
                                                      "export.jsonl": "excluded"})


if __name__ == "__main__":
    unittest.main()
