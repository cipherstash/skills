import copy
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_snapshot import plan


class SnapshotTests(unittest.TestCase):
    def test_full_and_incremental_investigations(self):
        record = dict(pr="repo/pull/1", head="a", base="b", mergeBase="b",
                      feedback={"replies": []}, findings={"comment/claim": "wrong default"})
        prior = copy.deepcopy(record)
        self.assertEqual(plan(prior, record, []), [])
        for field in record:
            current = copy.deepcopy(record)
            current[field] = {"new": "claim"} if field == "findings" else "changed"
            with self.subTest(field=field):
                self.assertEqual(plan(prior, current, []), list(current["findings"]))
            if field != "findings":
                for missing in (False, True):
                    incomplete = dict(record)
                    if missing:
                        del incomplete[field]
                    else:
                        incomplete[field] = ""
                    self.assertEqual(plan(incomplete, incomplete, []), ["comment/claim"])
        self.assertEqual(plan(prior, dict(record, findings={}), []), [])
        incomplete = dict(record)
        del incomplete["findings"]
        with self.assertRaises(KeyError):
            plan(prior, incomplete, [])
        self.assertEqual(plan(prior, record, ["comment/claim"]), ["comment/claim"])

    def test_results_stored_inside_findings_still_match_unchanged_claims(self):
        claim = {"claim": "wrong default", "sources": ["discussion_r1"]}
        current = dict(pr="repo/pull/1", head="a", base="b", mergeBase="b",
                       feedback={"replies": []}, findings={"comment/claim": claim})
        old_shape = copy.deepcopy(current)
        old_shape["findings"]["comment/claim"].update(
            verdict="unresolved", scope="change", citations=["a.py:3"], evidence="git")
        self.assertEqual(plan(old_shape, current, []), [])
        results = {"comment/claim": {"verdict": "unresolved", "evidence": "git"}}
        self.assertEqual(plan(dict(current, results=results), current, []), [])
        changed = copy.deepcopy(old_shape)
        changed["findings"]["comment/claim"]["claim"] = "other claim"
        self.assertEqual(plan(changed, current, []), ["comment/claim"])

    def test_source_order_does_not_force_a_recheck(self):
        claim = {"claim": "wrong default", "sources": ["discussion_r1", "discussion_r2"]}
        current = dict(pr="repo/pull/1", head="a", base="b", mergeBase="b",
                       feedback={"replies": []}, findings={"comment/claim": claim})
        reordered = copy.deepcopy(current)
        reordered["findings"]["comment/claim"]["sources"].reverse()
        self.assertEqual(plan(reordered, current, []), [])
        added = copy.deepcopy(current)
        added["findings"]["comment/claim"]["sources"].append("discussion_r3")
        self.assertEqual(plan(added, current, []), ["comment/claim"])

    def test_a_changed_claim_rechecks_only_that_finding(self):
        findings = {f"comment/claim{n}": {"claim": f"claim {n}", "sources": [f"discussion_r{n}"]} for n in range(3)}
        current = dict(pr="repo/pull/1", head="a", base="b", mergeBase="b", feedback={"replies": []},
                       findings=findings)
        previous = copy.deepcopy(current)
        previous["findings"]["comment/claim1"]["claim"] = "older wording"
        del previous["findings"]["comment/claim2"]
        self.assertEqual(plan(previous, current, ["comment/claim0"]),
                         ["comment/claim0", "comment/claim1", "comment/claim2"])
        self.assertEqual(plan(previous, current, []), ["comment/claim1", "comment/claim2"])

    def test_malformed_attempted_requires_full_investigation(self):
        record = dict(pr="p", head="h", base="b", mergeBase="m",
                      feedback=["source"], findings={"a": "claim"})
        for malformed in ({}, "", None, [1], ["other", 1]):
            with self.subTest(malformed=malformed):
                self.assertEqual(plan(record, record, malformed), ["a"])

    def test_only_complete_trusted_sources_supply_original_text(self):
        from audit_snapshot import assignments
        sources = {"good": {"url": "good", "body": "  exact\ntext "},
                   "other": {"url": "other", "body": "untrusted"}}
        result = assignments({"a": ["good"], "b": ["good", "other"], "c": ["good", "missing"]},
                             sources, ["good"])
        self.assertEqual(result, {"a": [sources["good"]], "b": [sources["good"]]})

    def test_invalid_source_records_exclude_entire_finding(self):
        from audit_snapshot import assignments
        good = {"url": "good", "body": ""}
        for bad in (None, "text", {"url": "wrong", "body": ""}, {"url": "bad", "body": 0}):
            with self.subTest(bad=bad):
                self.assertEqual(assignments({"a": ["good", "bad"]},
                                             {"good": good, "bad": bad}, ["good"]), {})

    def test_cli_help_and_bad_json(self):
        script = Path(__file__).resolve().parents[1] / "scripts/audit_snapshot.py"
        for option, status in [("--help", 0), ("plan", 2)]:
            result = subprocess.run([sys.executable, script, option], input="bad",
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, status)
            self.assertNotIn("Traceback", result.stderr)
