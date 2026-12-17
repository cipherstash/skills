import copy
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
        for field, value in [(None, None), ("base", "c"), ("head", "indirect-change"),
                             ("feedback", {"replies": ["fixed"]})]:
            current = copy.deepcopy(record)
            if field:
                current[field] = value
            full = plan({}, current, [])
            incremental = plan(prior, current, [])
            self.assertEqual(full, ["comment/claim"])
            self.assertEqual(incremental, full if field else [])
            def investigate(key):
                if current["head"] == "indirect-change":
                    return "addressed"
                if current["base"] == "c":
                    return "pre-existing"
                return "unresolved"

            cached = {"comment/claim": "unresolved"}
            cached.update({key: investigate(key) for key in incremental})
            self.assertEqual(cached, {key: investigate(key) for key in full})
        self.assertEqual(plan(prior, record, ["comment/claim"]), ["comment/claim"])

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
