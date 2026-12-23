import copy
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_snapshot import assignments, plan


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
        pr = "https://github.com/o/r/pull/1"
        good, other, missing = (f"{pr}#discussion_r{i}" for i in (1, 2, 3))
        body = "  exact\ntext "
        sources = {
            good: {"html_url": good, "body": body, "user": {"login": "alice"}},
            other: {"html_url": other, "body": "untrusted", "user": {"login": "bob"}},
        }
        result = assignments({"a": [good], "b": [good, other], "c": [good, missing]},
                             sources, pr, {"alice": "write", "bob": "read"}, [])
        expected = [{"url": good, "body": body}]
        self.assertEqual(result, {"a": expected, "b": expected})

    def test_invalid_or_foreign_sources_exclude_entire_finding(self):
        pr = "https://github.com/o/r/pull/1"
        good = f"{pr}#discussion_r1"
        valid = {"html_url": good, "body": "", "user": {"login": "alice"}}
        foreign = "https://github.com/o/r/pull/2#discussion_r2"
        for url, bad in (
            (good, None), (good, "text"), (good, dict(valid, html_url="wrong")),
            (good, dict(valid, body=0)), (foreign, dict(valid, html_url=foreign)),
        ):
            with self.subTest(url=url, bad=bad):
                self.assertEqual(assignments({"a": [url]}, {url: bad}, pr, {"alice": "admin"}, []), {})

    def test_assignment_author_policy(self):
        pr = "https://github.com/o/r/pull/1"
        url = f"{pr}#pullrequestreview-2"
        for login, kind, permission, configured, expected in (
            ("alice", "User", "admin", False, True),
            ("alice", "User", "read", False, False),
            ("alice", "User", None, False, False),
            ("cipherstash-agent", "User", "write", False, True),
            ("cipherstash-agent", "User", "read", False, False),
            ("cipherstash-agent", "User", None, True, True),
            ("reviewer[bot]", "Bot", None, True, True),
            ("other-app", "Bot", "write", False, False),
            ("github-actions[bot]", "Bot", "admin", True, False),
        ):
            with self.subTest(login=login, permission=permission, configured=configured):
                sources = {url: {"html_url": url, "body": "finding", "user": {"login": login, "type": kind}}}
                result = assignments({"id": [url]}, sources, pr, {login: permission},
                                     [login] if configured else [])
                self.assertEqual("id" in result, expected)

    def test_cli_help_and_bad_json(self):
        script = Path(__file__).resolve().parents[1] / "scripts/audit_snapshot.py"
        for option, status in [("--help", 0), ("plan", 2)]:
            result = subprocess.run([sys.executable, script, option], input="bad",
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, status)
            self.assertNotIn("Traceback", result.stderr)
