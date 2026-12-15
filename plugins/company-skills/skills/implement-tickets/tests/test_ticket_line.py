"""Tests for scripts/ticket_line.py: the line, each ticket's base, the stack's entries, and when a merge is held.

Every case runs the script as the session does, on a progress file, and reads its JSON.
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/ticket_line.py"
MEMBERS = [
    {"number": 104, "branch": "feat/4", "base": "main"},
    {"number": 106, "branch": "feat/6", "base": "feat/4"},
]
STANDALONE = {"kind": "feature", "bottomBranch": "feat/1-old", "bottomPr": 50, "standalone": True}
TICKET_STACK = {"kind": "ticket", "bottomPr": 104, "bottomBranch": "feat/4", "members": MEMBERS}


def ticket(number, blocked_by=(), labels=("ready-for-agent",), state="open", open_pr=None):
    return {"number": number, "title": f"ticket {number}", "state": state, "labels": list(labels),
            "blockedBy": list(blocked_by), "openPr": open_pr}


def open_pr(number, branch, repo="o/r", merged=False):
    return {"number": number, "branch": branch, "headRepo": repo, "merged": merged}


def progress(listed, blocker_states=(), stack=None, plan_extra=None):
    return {
        "plan": {"repo": "o/r", "workingRepo": "o/r", "defaultBranch": "main", "specs": [{"number": 1}],
                 "existingStack": stack or {"kind": "none"}, "tickets": listed,
                 "blockerStates": list(blocker_states), **(plan_extra or {})},
    }


def call(command, data):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "progress.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        before = path.read_bytes()
        result = subprocess.run([sys.executable, str(SCRIPT), command, str(path)], capture_output=True, text=True)
        assert path.read_bytes() == before, "the script never writes the progress file"
    return result


class Case(unittest.TestCase):
    def ok(self, command, data):
        result = call(command, data)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def stops(self, command, data, *words):
        result = call(command, data)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        for word in words:
            self.assertIn(word, result.stderr)

    def planned(self, *args, feature=None, done=None, **kwargs):
        """A progress file after Plan, with the feature PR and the tickets whose pull requests are open."""
        data = progress(*args, **kwargs)
        data["layout"] = self.ok("layout", data)
        if data["layout"]["featurePr"]:
            data["feature"] = feature or {"number": 50, "branch": data["layout"]["reuseBranch"]}
        data["tickets"] = {str(n): {"branch": f"feat/{n}", "pr": 100 + n, "base": base, "status": "open"}
                           for n, base in (done or {}).items()}
        return data

    def build_all(self, data):
        """Build every ticket the frontier gives, round by round, and return each one's base."""
        bases = {}
        while True:
            ready = self.ok("frontier", data)["ready"]
            if not ready:
                return bases
            for entry in ready:
                n = entry["ticket"]
                bases[n] = entry["base"]
                data["tickets"][str(n)] = {"branch": f"feat/{n}", "pr": 100 + n, "base": entry["base"], "status": "open"}


class FeatureFirstTest(Case):
    feature = {"number": 50, "branch": "feat/spec", "base": "main"}

    def separate(self, listed):
        stack = {"kind": "feature-first", "bottomBranch": "feat/2", "bottomPr": 102,
                 "feature": self.feature, "members": [{"number": 102, "branch": "feat/2", "base": "feat/spec"}]}
        listed[0]["openPr"] = open_pr(102, "feat/2")
        data = self.planned(listed, feature=self.feature, stack=stack)
        self.build_all(data)
        return data

    def test_nothing_to_merge_with_no_eligible_tickets(self):
        data = self.planned([ticket(2, state="closed")])
        self.assertEqual(self.ok("merge", data)["merge"], "hold")

    def test_separate_feature_is_the_trunk_and_never_a_stack_member(self):
        data = self.separate([ticket(2), ticket(3)])
        self.assertEqual(data["layout"]["stackSize"], 2)
        entries = self.ok("entries", data)
        self.assertTrue(entries["complete"])
        self.assertEqual([(e["pr"], e["stackBase"]) for e in entries["entries"]],
                         [(102, "feat/spec"), (103, "feat/2")])
        data["stack"] = {"number": 9, "action": "created", "separateFeature": self.feature,
                         "bottomClosuresVerified": True, "members": [
                             {"number": e["pr"], "branch": e["branch"], "base": e["stackBase"],
                              "position": e["place"], "size": 2, "stackNumber": 9} for e in entries["entries"]]}
        self.assertEqual(self.ok("merge", data)["merge"], "feature-first")
        data["stack"]["members"][0]["base"] = "main"
        self.assertEqual(self.ok("merge", data)["merge"], "hold")

    def test_single_ticket_needs_a_live_readback_of_its_destination(self):
        data = self.separate([ticket(2)])
        ticket_pr = {"number": 102, "branch": "feat/2", "base": "feat/spec"}
        for actual in (None, {**ticket_pr, "number": 999}, {**ticket_pr, "branch": "other"},
                       {**ticket_pr, "base": "main"}, ticket_pr):
            with self.subTest(actual=actual):
                data["stack"] = {"bottomClosuresVerified": True, "separateFeature": self.feature,
                                 "singleTicket": actual}
                self.assertEqual(self.ok("merge", data)["merge"], "feature-first" if actual == ticket_pr else "hold")

    def test_a_single_ticket_requires_both_destinations_and_closing_lines_verified(self):
        data = self.separate([ticket(2)])
        data["stack"] = {"bottomClosuresVerified": True}
        self.assertEqual(self.ok("merge", data)["merge"], "hold")
        data["stack"]["singleTicket"] = {"number": 102, "branch": "feat/2", "base": "feat/spec"}
        data["stack"]["separateFeature"] = self.feature
        self.assertEqual(self.ok("merge", data)["merge"], "feature-first")
        data["stack"]["bottomClosuresVerified"] = False
        self.assertEqual(self.ok("merge", data)["merge"], "hold")

    def test_existing_feature_trunk_is_preserved(self):
        stack = {"kind": "feature-first", "bottomBranch": "feat/2", "bottomPr": 102,
                 "feature": self.feature, "members": [{"number": 102, "branch": "feat/2", "base": "feat/spec"}]}
        data = self.planned([ticket(3)], feature=self.feature, stack=stack)
        self.assertTrue(data["layout"]["featureFirst"])
        self.assertEqual(data["layout"]["reuseBranch"], "feat/spec")
        self.assertEqual(self.build_all(data), {3: "feat/2"})
        self.assertEqual([e["pr"] for e in self.ok("entries", data)["entries"]], [102, 103])


class LayoutTest(Case):
    def test_the_line_is_blockers_first_then_ticket_number(self):
        self.assertEqual(self.ok("layout", progress([ticket(5, [3]), ticket(4, [3]), ticket(3), ticket(2)]))["line"],
                         [2, 3, 4, 5])
        self.assertEqual(self.ok("layout", progress([ticket(2, [4]), ticket(3), ticket(4)]))["line"], [3, 4, 2])

    def test_a_cycle_is_refused(self):
        self.stops("layout", progress([ticket(2, [3]), ticket(3, [2])]), "cycle", "#2", "#3")
        self.stops("layout", progress([ticket(2, [2])]), "cycle")

    def test_closed_and_unlabelled_tickets_are_skipped_with_the_reason(self):
        out = self.ok("layout", progress([ticket(2), ticket(3, labels=["needs-triage"]), ticket(4, state="closed")]))
        self.assertEqual(out["line"], [2])
        self.assertEqual([s["ticket"] for s in out["skipped"]], [3, 4])
        self.assertIn("ready-for-agent", out["skipped"][0]["why"])
        self.assertIn("closed", out["skipped"][1]["why"])

    def test_a_named_leaf_needs_no_label_but_other_children_still_do(self):
        out = self.ok("layout", progress([{**ticket(2, labels=[]), "direct": True},
                                           {**ticket(3, state="closed"), "direct": True},
                                           ticket(4, labels=[]), ticket(5)]))
        self.assertEqual(out["line"], [2, 5])
        self.assertEqual([item["ticket"] for item in out["skipped"]], [3, 4])

    def test_a_new_stack_has_one_pr_per_ticket_across_parent_issues(self):
        parents = [{"number": 1}, {"number": 9}]
        out = self.ok("layout", progress([ticket(3, [2]), ticket(2)], plan_extra={"specs": parents}))
        self.assertFalse(out["featurePr"])
        self.assertEqual((out["bottomTicket"], out["stackSize"]), (2, 2))
        self.assertEqual(out["issueNumbers"], [1, 9, 2, 3])

    def test_one_ticket_gets_one_pr_that_carries_every_closes_line(self):
        for tickets in ([ticket(2)], [ticket(2), ticket(3, labels=[])]):
            out = self.ok("layout", progress(tickets))
            self.assertFalse(out["featurePr"])
            self.assertEqual((out["bottomTicket"], out["stackSize"]), (2, 1))
            self.assertEqual(out["issueNumbers"], [1, 2])

    def test_an_issue_that_is_its_own_ticket_is_closed_once(self):
        # A target with no sub-issues is the ticket, so Plan returns no spec for it.
        data = self.ok("layout", progress([ticket(424)], plan_extra={"specs": []}))
        self.assertEqual((data["line"], data["featurePr"], data["issueNumbers"]), ([424], False, [424]))

    def test_one_remaining_ticket_joins_the_feature_pr_already_there(self):
        feature = {"kind": "feature", "bottomBranch": "feat/1-old", "bottomPr": 50}
        self.stops("layout", progress([ticket(8)], stack=feature), "does not match")
        feature["standalone"] = True
        out = self.ok("layout", progress([ticket(8)], stack=feature))
        self.assertTrue(out["featurePr"])
        self.assertEqual(out["reuseBranch"], "feat/1-old")

    def test_an_unverified_stack_stops(self):
        for stack in ({"kind": "unknown"}, {"kind": "feature"}, {"kind": "ticket", "bottomBranch": "b", "bottomPr": 4}):
            with self.subTest(stack=stack):
                self.stops("layout", progress([ticket(8)], stack=stack), "Nothing was built")
        missing = progress([ticket(8)])
        del missing["plan"]["existingStack"]
        self.stops("layout", missing, "could not be verified")

    def test_a_ticket_at_the_bottom_stays_there_and_new_work_starts_at_the_top(self):
        out = self.ok("layout", progress([ticket(8)], stack=TICKET_STACK))
        self.assertFalse(out["featurePr"])
        self.assertIsNone(out["bottomTicket"])
        self.assertEqual((out["base"], out["stackSize"], out["bottomPr"]), ("feat/6", 3, 104))

    def test_a_ticket_stack_out_of_order_or_with_another_layout_stops(self):
        broken = [
            {**TICKET_STACK, "bottomPr": 999},
            {**TICKET_STACK, "members": list(reversed(MEMBERS))},
            {**TICKET_STACK, "members": [MEMBERS[0], MEMBERS[0]]},
            {**TICKET_STACK, "members": [MEMBERS[0], {**MEMBERS[1], "base": "main"}]},
        ]
        for stack in broken:
            with self.subTest(stack=stack):
                self.stops("layout", progress([ticket(8)], stack=stack), "does not match")

    def test_a_clone_of_another_repository_stops(self):
        other = {"workingRepo": "x/y"}
        self.stops("layout", progress([ticket(2)], plan_extra=other), "o/r", "x/y")
        self.assertEqual(self.ok("layout", progress([ticket(2)], plan_extra={"workingRepo": "O/R"}))["line"], [2])

    def test_no_ticket_to_build_is_not_an_error(self):
        out = self.ok("layout", progress([ticket(2, state="closed")]))
        self.assertEqual((out["line"], out["featurePr"], out["stackSize"]), ([], False, 0))


class FrontierTest(Case):
    def test_with_or_without_saved_tickets_the_verified_line_is_reused(self):
        feature = {"number": 50, "branch": "feat/spec", "base": "main"}
        separate = {**TICKET_STACK, "kind": "feature-first", "feature": feature,
                    "members": [{**MEMBERS[0], "base": "feat/spec"}, MEMBERS[1]]}
        for stack in (TICKET_STACK, separate):
            for resume in (True, False):
                with self.subTest(stack=stack["kind"], resume=resume):
                    trunk = stack["members"][0]["base"]
                    data = self.planned([ticket(n, open_pr=open_pr(n + 100, f"feat/{n}")) for n in (4, 6)],
                                        stack=stack, feature=stack.get("feature"), done={4: trunk} if resume else {})
                    ready = self.ok("frontier", data)["ready"]
                    self.assertEqual([item["continue"]["pr"] for item in ready], [106] if resume else [104, 106])
                    self.build_all(data)
                    out = self.ok("entries", data)
                    self.assertTrue(out["complete"])
                    self.assertEqual([(e["pr"], e["stackBase"]) for e in out["entries"]], [(104, trunk), (106, "feat/4")])

    def test_a_stale_feature_record_cannot_change_a_rediscovered_stack(self):
        for stack in (TICKET_STACK, STANDALONE):
            data = self.planned([ticket(8)], stack=stack)
            data["feature"] = {"number": 77, "branch": "feat/stale"}
            self.stops("frontier", data, "feature PR")

    def test_each_ticket_builds_on_its_blocker(self):
        data = self.planned([ticket(2), ticket(3, [2]), ticket(4, [3])])
        self.assertEqual(self.build_all(data), {2: "main", 3: "feat/2", 4: "feat/3"})

    def test_siblings_are_ready_together_as_soon_as_their_blocker_has_a_pr(self):
        data = self.planned([ticket(2), ticket(4, [2]), ticket(3, [2])])
        first = self.ok("frontier", data)
        self.assertEqual([e["ticket"] for e in first["ready"]], [2])
        self.assertEqual(first["waiting"], [3, 4])
        data["tickets"]["2"] = {"branch": "feat/2", "pr": 102, "status": "open"}
        self.assertEqual([(e["ticket"], e["base"]) for e in self.ok("frontier", data)["ready"]],
                         [(3, "feat/2"), (4, "feat/2")])

    def test_a_ticket_being_built_is_not_given_twice(self):
        data = self.planned([ticket(2), ticket(3)])
        data["tickets"]["2"] = {"status": "building"}
        self.assertEqual([e["ticket"] for e in self.ok("frontier", data)["ready"]], [3])

    def test_two_blockers_build_on_the_later_one_in_the_line(self):
        self.assertEqual(self.build_all(self.planned([ticket(2), ticket(3), ticket(4, [3, 2])]))[4], "feat/3")

    def test_a_failed_blocker_stops_only_the_tickets_above_it(self):
        data = self.planned([ticket(2), ticket(3, [2]), ticket(4, [3]), ticket(5)])
        data["tickets"]["2"] = {"status": "not built"}
        out = self.ok("frontier", data)
        self.assertEqual([e["ticket"] for e in out["ready"]], [5])
        self.assertEqual([e["ticket"] for e in out["notBuilt"]], [3, 4])
        self.assertIn("#2", out["notBuilt"][0]["why"])
        self.assertIn("#3", out["notBuilt"][1]["why"])

    def test_an_open_blocker_outside_the_run_needs_a_pr(self):
        with_pr = [{"number": 9, "state": "open", "openPrBranch": "feat/9"}]
        self.assertEqual(self.build_all(self.planned([ticket(2, [9])], with_pr)), {2: "feat/9"})
        for states, why in (([{"number": 9, "state": "open"}], "has no PR"), ([], "no state for blocker #9")):
            out = self.ok("frontier", self.planned([ticket(2, [9])], states))
            self.assertEqual(out["ready"], [])
            self.assertIn(why, out["notBuilt"][0]["why"])

    def test_a_skipped_blocker_takes_its_state_from_its_own_entry(self):
        closed = self.planned([ticket(9, state="closed"), ticket(2, [9])])
        self.assertTrue(any("#9" in d and "ticket list" in d for d in closed["layout"]["decisions"]))
        self.assertEqual(self.build_all(closed), {2: "main"})
        mine = ticket(9, labels=[], open_pr=open_pr(19, "feat/9-x"))
        self.assertEqual(self.build_all(self.planned([mine, ticket(2, [9])])), {2: "feat/9-x"})
        for pr in (None, open_pr(19, "feat/9-x", merged=True), open_pr(19, "feat/9-x", repo="x/r")):
            data = self.planned([ticket(9, labels=[], open_pr=pr), ticket(2, [9])])
            self.assertIn("has no PR", self.ok("frontier", data)["notBuilt"][0]["why"])

    def test_a_blocker_state_wins_over_the_ticket_list(self):
        data = self.planned([ticket(9, labels=[]), ticket(2, [9])],
                            [{"number": 9, "state": "open", "openPrBranch": "feat/9"}])
        self.assertEqual(self.build_all(data), {2: "feat/9"})

    def test_a_resumed_member_keeps_its_verified_base(self):
        members = [{"number": 102, "branch": "feat/2", "base": "main"}, {"number": 103, "branch": "feat/3", "base": "feat/2"},
                   {"number": 104, "branch": "feat/4", "base": "feat/3"}]
        stack = {"kind": "ticket", "bottomPr": 102, "bottomBranch": "feat/2", "members": members}
        tickets = [ticket(n, b, open_pr=open_pr(m["number"], m["branch"]))
                   for n, b, m in zip((2, 3, 4), ([], [2], [2]), members)]
        data = self.planned([*tickets, ticket(5, [2])], stack=stack)
        self.assertEqual(data["layout"]["stackSize"], 4)
        self.assertEqual(self.build_all(data), {2: "main", 3: "feat/2", 4: "feat/3", 5: "feat/2"})

    def test_only_this_repositorys_open_pr_is_continued(self):
        def continued(pr, stack=None):
            return self.ok("frontier", self.planned([ticket(2, open_pr=pr)], stack=stack))["ready"][0]

        self.assertEqual(continued(open_pr(9, "feat/2-x"))["continue"], {"pr": 9, "branch": "feat/2-x"})
        self.assertIsNone(continued(open_pr(9, "feat/2-x", merged=True))["continue"])
        for pr in (open_pr(9, "f", repo="stranger/r"), {"number": 9, "branch": "f", "merged": False}):
            entry = continued(pr)
            self.assertIsNone(entry["continue"])
            self.assertIn("#9", entry["decision"])
        entry = continued(open_pr(50, "feat/1-old"), stack=STANDALONE)
        self.assertIsNone(entry["continue"])
        self.assertIn("feature PR", entry["decision"])

    def test_a_layout_with_a_feature_pr_needs_one_before_any_build(self):
        data = self.planned([ticket(2), ticket(3)], stack=STANDALONE)
        del data["feature"]
        self.stops("frontier", data, "feature")


class EntriesTest(Case):
    def test_external_blocker_is_the_build_base_but_not_a_new_stacks_trunk(self):
        data = self.planned([ticket(2, [9]), ticket(3)], [{"number": 9, "state": "open", "openPrBranch": "feat/9"}])
        self.build_all(data)
        bottom = self.ok("entries", data)["entries"][0]
        self.assertEqual((bottom["base"], bottom["stackBase"]), ("feat/9", "main"))

    def test_stack_and_merge_wait_for_outside_blockers_at_any_position(self):
        for later in (False, True):
            with self.subTest(later=later):
                tickets = [ticket(2), ticket(3, [9])] if later else [ticket(2, [9]), ticket(3)]
                data = self.planned(tickets, [{"number": 9, "state": "open", "openPrBranch": "feat/9"}])
                self.build_all(data)
                data["stack"] = {"number": 7, "bottomClosuresVerified": True, "members": [
                    {"number": 102, "branch": "feat/2", "base": "main", "stackNumber": 7, "size": 2, "position": 1},
                    {"number": 103, "branch": "feat/3", "base": "feat/2", "stackNumber": 7, "size": 2, "position": 2},
                ]}
                with self.subTest(step="stack"):
                    self.assertFalse(self.ok("entries", data)["complete"])
                with self.subTest(step="merge"):
                    self.assertEqual(self.ok("merge", data)["merge"], "hold")

    def test_entries_run_from_an_existing_standalone_feature_pr_up(self):
        data = self.planned([ticket(2), ticket(4, [2]), ticket(3, [2])], stack=STANDALONE)
        self.build_all(data)
        out = self.ok("entries", data)
        self.assertTrue(out["complete"])
        self.assertEqual([(e["place"], e["pr"], e["branch"], e["stackBase"]) for e in out["entries"]], [
            (1, 50, "feat/1-old", "main"), (2, 102, "feat/2", "feat/1-old"),
            (3, 103, "feat/3", "feat/2"), (4, 104, "feat/4", "feat/3")])
        self.assertEqual(out["entries"][3]["base"], "feat/2")

    def test_entries_start_at_the_bottom_ticket_without_a_feature_pr(self):
        data = self.planned([ticket(2), ticket(3, [2])])
        self.build_all(data)
        self.assertEqual([(e["pr"], e["stackBase"]) for e in self.ok("entries", data)["entries"]],
                         [(102, "main"), (103, "feat/2")])

    def test_feature_stack_keeps_its_ticket_members_below_new_work(self):
        stack = {"kind": "feature", "bottomBranch": "feat/1-old", "bottomPr": 50, "members": [
            {"number": 50, "branch": "feat/1-old", "base": "main"},
            {"number": 104, "branch": "feat/4", "base": "feat/1-old"}]}
        data = self.planned([ticket(8)], stack=stack)
        self.assertEqual(self.build_all(data), {8: "feat/4"})
        self.assertEqual(data["layout"]["stackSize"], 3)
        out = self.ok("entries", data)
        self.assertTrue(out["complete"])
        self.assertEqual([(e["pr"], e["stackBase"]) for e in out["entries"]],
                         [(50, "main"), (104, "feat/1-old"), (108, "feat/4")])
        stack["members"][1]["base"] = "main"
        self.stops("layout", progress([ticket(8)], stack=stack), "does not match")

    def test_existing_members_keep_their_places_below_new_ones(self):
        data = self.planned([ticket(8)], stack=TICKET_STACK)
        self.build_all(data)
        self.assertEqual([e["pr"] for e in self.ok("entries", data)["entries"]], [104, 106, 108])

    def test_a_missing_pull_request_leaves_the_line_incomplete(self):
        data = self.planned([ticket(2), ticket(3)])
        data["tickets"] = {"2": {"branch": "feat/2", "pr": 102, "status": "open"}, "3": {"status": "not built"}}
        out = self.ok("entries", data)
        self.assertFalse(out["complete"])
        self.assertEqual(out["missing"], [3])


class StackTest(Case):
    def stacked(self, rebases=(), action="created", change=lambda members: members, **stack):
        data = self.planned([ticket(2), ticket(3, [2])], stack=STANDALONE)
        self.build_all(data)
        data["tickets"]["2"]["fixed"], data["tickets"]["3"]["fixed"] = "a" * 40, "b" * 40
        lined = [(50, "feat/1-old", "main"), (102, "feat/2", "feat/1-old"), (103, "feat/3", "feat/2")]
        members = [{"number": n, "branch": branch, "base": base, "draft": True, "stackNumber": 7, "size": 3, "position": i}
                   for i, (n, branch, base) in enumerate(lined, 1)]
        data["stack"] = {"number": 7, "action": action, "rebases": list(rebases), "bottomClosuresVerified": True, "members": change(members), **stack}
        return data

    def test_a_complete_read_back_allows_the_merge_instruction(self):
        self.assertEqual(self.ok("merge", self.stacked()), {"merge": "stack", "why": []})

    def test_anything_less_holds_the_merge(self):
        conflict = {"branch": "feat/3", "onto": "feat/2", "result": "conflict"}
        cases = {
            "refused": self.stacked(action="refused"),
            "issue lines unverified": self.stacked(bottomClosuresVerified=False),
            "short": self.stacked(change=lambda m: m[:2]),
            "base": self.stacked(change=lambda m: [*m[:2], {**m[2], "base": "main"}]),
            "order": self.stacked(change=lambda m: [m[0], m[2], m[1]]),
            "stack number": self.stacked(change=lambda m: [*m[:2], {**m[2], "stackNumber": 8}]),
            "position": self.stacked(change=lambda m: [*m[:2], {**m[2], "position": 4}]),
            "other pull request": self.stacked(change=lambda m: [*m[:2], {**m[2], "number": 999}]),
            "conflict": self.stacked(rebases=[conflict]),
            "no stack": {**self.stacked(), "stack": None},
        }
        missing = self.stacked()
        missing["tickets"]["3"] = {"status": "not built"}
        cases["missing ticket"] = missing
        for name, data in cases.items():
            with self.subTest(name):
                out = self.ok("merge", data)
                self.assertEqual(out["merge"], "hold")
                self.assertTrue(out["why"])

    def test_members_outside_the_run_are_allowed_when_the_whole_stack_reads_back(self):
        lined = [(50, "feat/1-old", "main"), (104, "feat/4", "feat/1-old"), (108, "feat/8", "feat/4")]
        stack = {"kind": "feature", "bottomPr": 50, "bottomBranch": "feat/1-old",
                 "members": [{"number": n, "branch": branch, "base": base} for n, branch, base in lined[:2]]}
        data = self.planned([ticket(8)], stack=stack)
        self.build_all(data)
        data["stack"] = {"number": 7, "action": "added", "rebases": [], "bottomClosuresVerified": True, "members": [
            {"number": n, "branch": branch, "base": base, "stackNumber": 7, "size": 3, "position": i}
            for i, (n, branch, base) in enumerate(lined, 1)]}
        self.assertEqual(self.ok("merge", data)["merge"], "stack")

        members = data["stack"]["members"]
        members.append({"number": 109, "branch": "feat/9", "base": "feat/8", "stackNumber": 7, "position": 4})
        for member in members:
            member["size"] = 4
        self.assertEqual(self.ok("merge", data)["merge"], "hold")

    def test_a_ticket_bottom_needs_its_closing_lines_verified(self):
        data = self.planned([ticket(8)], stack=TICKET_STACK)
        self.build_all(data)
        members = [*MEMBERS, {"number": 108, "branch": "feat/8", "base": "feat/6"}]
        data["stack"] = {"number": 7, "action": "added", "rebases": [], "bottomClosuresVerified": True,
                         "members": [{**m, "stackNumber": 7, "size": 3, "position": i} for i, m in enumerate(members, 1)]}
        self.assertEqual(self.ok("merge", data)["merge"], "stack")
        data["stack"]["bottomClosuresVerified"] = False
        self.assertEqual(self.ok("merge", data)["merge"], "hold")

    def test_one_pull_request_into_the_default_branch_merges_alone(self):
        data = self.planned([ticket(2)])
        self.build_all(data)
        self.assertEqual(self.ok("merge", data)["merge"], "hold")
        data["stack"] = {"bottomClosuresVerified": True}
        self.assertEqual(self.ok("merge", data)["merge"], "single")
        outside = self.planned([ticket(2, [9])], [{"number": 9, "state": "open", "openPrBranch": "feat/9"}])
        self.build_all(outside)
        outside["stack"] = {"bottomClosuresVerified": True}
        self.assertEqual(self.ok("merge", outside)["merge"], "hold")

    def test_merge_holds_each_moved_head_until_verified(self):
        data = self.stacked(rebases=[{"branch": f"feat/{n}", "result": "rebased", "headSha": "c" * 40}
                                     for n in (2, 3)])
        result = self.ok("merge", data)
        self.assertEqual(result["merge"], "hold")
        for n in (2, 3):
            self.assertTrue(any(f"#{100 + n}" in reason for reason in result["why"]))
            data["tickets"][str(n)]["verified"] = "c" * 40
        self.assertEqual(self.ok("merge", data)["merge"], "stack")

    def test_a_head_the_stack_changed_is_listed_until_it_is_verified(self):
        moved = {"branch": "feat/3", "onto": "feat/2", "result": "rebased", "headSha": "c" * 40}
        data = self.stacked(rebases=[{"branch": "feat/2", "onto": "feat/1-old", "result": "up to date"}, moved])
        expected = [{"ticket": 3, "pr": 103, "branch": "feat/3", "from": "b" * 40, "to": "c" * 40}]
        self.assertEqual(self.ok("changed", data), {"changed": expected})
        data["tickets"]["3"]["verified"] = "c" * 40
        self.assertEqual(self.ok("changed", data), {"changed": []})
        # A second rebase moves the head again, so the earlier verification no longer counts.
        data["stack"]["rebases"][1]["headSha"] = "d" * 40
        self.assertEqual([e["to"] for e in self.ok("changed", data)["changed"]], ["d" * 40])

    def test_a_head_the_fix_loop_already_finished_on_is_not_changed(self):
        same = {"branch": "feat/3", "onto": "feat/2", "result": "rebased", "headSha": "b" * 40}
        self.assertEqual(self.ok("changed", self.stacked(rebases=[same])), {"changed": []})

    def test_a_resumed_stack_step_still_lists_a_head_nobody_verified(self):
        # The run stopped after the push. Stack runs again and finds the branch up to date at the rebased head.
        again = {"branch": "feat/3", "onto": "feat/2", "result": "up to date", "headSha": "c" * 40}
        data = self.stacked(rebases=[again])
        self.assertEqual([c["pr"] for c in self.ok("changed", data)["changed"]], [103])
        data["tickets"]["3"]["verified"] = "c" * 40
        self.assertEqual(self.ok("changed", data), {"changed": []})

    def test_one_existing_ticket_pull_request_needs_its_closing_lines_verified(self):
        stack = {"kind": "ticket", "bottomPr": 102, "bottomBranch": "feat/2",
                 "members": [{"number": 102, "branch": "feat/2", "base": "main"}]}
        data = self.planned([ticket(2, open_pr=open_pr(102, "feat/2"))], stack=stack)
        self.build_all(data)
        self.assertEqual(self.ok("merge", data)["merge"], "hold")
        data["stack"] = {"bottomClosuresVerified": True}
        self.assertEqual(self.ok("merge", data)["merge"], "single")


class InputTest(unittest.TestCase):
    def test_bad_input_exits_2_with_a_message(self):
        with tempfile.TemporaryDirectory() as directory:
            broken = Path(directory) / "broken.json"
            broken.write_text("{")
            for args in ([], ["layout"], ["other", str(broken)], ["layout", str(broken)],
                         ["layout", str(Path(directory) / "none.json")]):
                with self.subTest(args=args):
                    result = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertTrue(result.stderr)

    def test_a_step_run_before_the_one_it_needs_exits_2_and_names_it(self):
        result = call("frontier", progress([ticket(2)]))
        self.assertEqual(result.returncode, 2)
        self.assertIn("layout", result.stderr)


if __name__ == "__main__":
    unittest.main()
