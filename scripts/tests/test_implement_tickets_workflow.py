"""Tests for the implement-tickets skill's workflows/implement-tickets.js.

The workflow is a Claude Code Workflow script. These tests run it under Node with a stub
agent() that returns canned results per agent label, and assert on the agents it starts and
what it returns. No model, git or GitHub call is made.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "plugins" / "company-skills" / "skills" / "implement-tickets"
SCRIPT = SKILL_DIR / "workflows" / "implement-tickets.js"
NODE = shutil.which("node")
FIX_LOOP = "/skills/review-fix-loop/workflows/review-fix-loop.js"

# The stub runtime. SCENARIO is a JSON object:
#   args       the workflow's args
#   plan       the Plan agent's result
#   overrides  {label: result}; a label mapped to null makes that agent fail, and a label mapped to
#              {"__throw": message} makes agent() throw, as the runtime does after 6 stalls, 5 schema
#              failures or a spent budget
HARNESS = r"""
const SCENARIO = JSON.parse(process.env.SCENARIO);
const calls = [];
let active = 0, peak = 0, loopsActive = 0, loopsPeak = 0;
const args = SCENARIO.args;
const log = () => {};
const phase = () => {};
const ticketOf = label => Number((label.match(/#(\d+)/) || [])[1]);

function canned(label, prompt) {
  if (label in SCENARIO.overrides) {
    const v = SCENARIO.overrides[label];
    if (v && v.__throw) throw new Error(v.__throw);
    return v;
  }
  const n = ticketOf(label);
  if (label === 'plan') return SCENARIO.plan;
  if (label.startsWith('build')) {
    // A resumed build checks out its own PR branch. The first explicit fetch ref is its base.
    const resumed = prompt.match(/git fetch origin \+refs\/heads\/([^:]+):refs\/remotes\/origin\//);
    const base = resumed ? resumed[1] : prompt.match(/from \`origin\/([^`]+)\`/)[1];
    return { status: 'done', branch: 'feat/' + n, base, headSha: 'b' + n,
             criteria: [{ criterion: 'c', met: true }], checks: [], worktree: '/wt/build-' + n, worktreeLeft: false,
             decisions: [], deviations: [] };
  }
  if (label.startsWith('pr')) {
    const base = prompt.match(/its base is \`([^`]+)\`/)[1];
    return { number: 100 + n, url: 'https://example.test/pr/' + n, headSha: 'b' + n, base,
             decisions: [], deviations: [] };
  }
  if (label.startsWith('review')) {
    return { reviewedSha: 'b' + n, handoffPath: '', skillsUsed: [], findings: [], limits: [], decisions: [], deviations: [] };
  }
  if (label.startsWith('post review')) return { posted: true, url: 'https://example.test/review/' + n, decisions: [], deviations: [] };
  if (label.startsWith('wait')) {
    return { headSha: 'b' + n, ci: 'passed', failingChecks: [], deviations: [] };
  }
  if (label === 'feature pr') {
    const branch = (SCENARIO.args.base) || SCENARIO.plan.existingStack.bottomBranch || 'feat/1-spec';
    return { branch, number: 50, url: 'https://example.test/pr/feature', headSha: 'fb', bumped: !SCENARIO.args.base, worktree: '/scratch/feature', worktreeLeft: false,
             decisions: [], deviations: [] };
  }
  if (label === 'sync stack') {
    const entries = JSON.parse(prompt.match(/\[\n[\s\S]*?\n\]/)[0]);
    const pullRequests = entries.map((e, i) => ({
      number: e.pr, branch: e.branch, base: e.stackBase, draft: true, stackNumber: 7,
      position: i + 1, size: entries.length,
    }));
    return { rebases: [], stack: { number: 7, action: 'created', message: '' }, pullRequests, worktree: '/wt/sync', worktreeLeft: false,
             decisions: [], deviations: [] };
  }
  if (label === 'run report') return { status: 'ok', report: 'report' };
  throw new Error('no canned result for ' + label);
}

// The fix loop (review-fix-loop) runs as a nested workflow. The stub records each call and returns the
// canned summary for 'fix loop #<ticket>'; a label mapped to null makes workflow() throw.
function fixLoopResult(n) {
  return { pr: 'https://example.test/pr/' + n, draft: true, stop: 'nothing open', head: 'f' + n, ci: 'passed',
           maxRounds: 3, rounds: [], open: [], reportOnly: [], untrusted: [], cameBack: [], needsDecision: [],
           notReviewed: [], ledger: [],
           report: { status: 'ok', reportUrl: 'https://example.test/report/' + n, report: 'loop report' },
           comment: { posted: true, url: 'https://example.test/comment/' + n, deviations: [] } };
}

async function workflow(ref, wargs) {
  const n = Number(String((wargs || {}).pr).match(/(\d+)$/)[1]);
  const label = 'fix loop #' + n;
  active++;
  peak = Math.max(peak, active);
  loopsActive++;
  loopsPeak = Math.max(loopsPeak, loopsActive);
  calls.push({ label, model: null, isolation: null, prompt: '', workflow: ref, args: wargs });
  await new Promise(r => setTimeout(r, 2));
  active--;
  loopsActive--;
  if (label in SCENARIO.overrides) {
    if (SCENARIO.overrides[label] === null) throw new Error('child workflow failed');
    return { ...fixLoopResult(n), ...SCENARIO.overrides[label] };
  }
  return fixLoopResult(n);
}

async function agent(prompt, opts) {
  active++;
  peak = Math.max(peak, active);
  calls.push({ label: opts.label, model: opts.model || null, isolation: opts.isolation || null, prompt });
  await new Promise(r => setTimeout(r, 2));
  active--;
  return canned(opts.label, prompt);
}

(async () => {
  let out = null, error = null;
  try {
    out = await (async () => {
/*SCRIPT*/
    })();
  } catch (e) {
    error = e.message;
  }
  process.stdout.write(JSON.stringify({ out, error, peak, loopsPeak, calls }));
})();
"""


def ticket(number, blocked_by=(), labels=("ready-for-agent",), state="open", open_pr=None):
    return {
        "number": number, "title": f"ticket {number}", "state": state,
        "labels": list(labels), "blockedBy": list(blocked_by), "openPr": open_pr,
    }


def plan(tickets, blocker_states=()):
    return {
        "repo": "o/r", "workingRoot": "/clone", "defaultBranch": "main", "existingStack": {"kind": "none"}, "spec": {"number": 1, "title": "spec"},
        "tickets": tickets, "blockerStates": list(blocker_states),
        "checks": ["make test"], "decisions": [], "deviations": [],
    }


def run(ticket_list, blocker_states=(), overrides=None, plan_extra=None, **extra_args):
    body = SCRIPT.read_text().replace("export const meta", "const meta", 1)
    source = HARNESS.replace("/*SCRIPT*/", body)
    scenario = {
        "args": {"spec": 1, "fixLoop": FIX_LOOP, **extra_args},
        "plan": {**plan(ticket_list, blocker_states), **(plan_extra or {})},
        "overrides": overrides or {},
    }
    result = subprocess.run(
        [NODE, "-"], input=source, capture_output=True, text=True, timeout=60,
        env={**os.environ, "SCENARIO": json.dumps(scenario)},
    )
    if result.returncode != 0:
        raise AssertionError(f"node failed:\n{result.stderr}")
    return json.loads(result.stdout)


FINDING = {"id": "F1", "severity": "major", "location": "a.go:1", "claim": "c", "evidence": "e", "source": "review"}


def review_with(finding, sha):
    return {"handoffPath": "/tmp/run/review.json", "reviewedSha": sha, "skillsUsed": [], "findings": [finding], "limits": [], "decisions": [], "deviations": []}


def labels(result, prefix):
    return [c["label"] for c in result["calls"] if c["label"].startswith(prefix)]


def prompt(result, label):
    return next(c["prompt"] for c in result["calls"] if c["label"] == label)


def by_ticket(result):
    return {t["ticket"]: t for t in result["out"]["tickets"]}


@unittest.skipUnless(NODE or os.environ.get("CI"), "node is not installed")
class ImplementTicketsWorkflowTest(unittest.TestCase):
    def setUp(self):
        if not NODE:
            self.fail("node is required in CI to test the implement-tickets workflow")

    def test_stacks_each_ticket_on_its_blocker(self):
        r = run([ticket(2), ticket(3, [2]), ticket(4, [3])])
        self.assertIsNone(r["error"])
        bases = {n: t["base"] for n, t in by_ticket(r).items()}
        self.assertEqual(bases, {2: "feat/1-spec", 3: "feat/2", 4: "feat/3"})
        order = labels(r, "build")
        self.assertEqual(order, ["build #2", "build #3", "build #4"])
        # A blocked ticket starts once its blocker's PR is open, not after its review.
        self.assertLess(r["calls"].index(next(c for c in r["calls"] if c["label"] == "pr #2")),
                        r["calls"].index(next(c for c in r["calls"] if c["label"] == "build #3")))
        self.assertIn("sync stack", labels(r, "sync"))

    def test_late_conflict_or_lease_refusal_preserves_every_remote_branch(self):
        r = run([ticket(2), ticket(3), ticket(4)])
        sync = prompt(r, "sync stack")
        self.assertIn("--atomic", sync)
        self.assertNotIn("up to the last one not skipped", sync)

    def test_rewritten_lower_branch_does_not_replay_superseded_commits(self):
        r = run([ticket(2), ticket(3, [2])])
        sync = prompt(r, "sync stack")
        self.assertIn("--onto", sync)
        self.assertNotIn("git rebase origin/<stackBase>", sync)

    def test_stack_worker_reports_its_retained_worktree(self):
        result = {"rebases": [], "stack": {"number": None, "action": "none"},
                  "pullRequests": [], "worktreeLeft": True, "worktree": "/tmp/held-stack",
                  "decisions": [], "deviations": []}
        r = run([ticket(2), ticket(3)], overrides={"sync stack": result})
        self.assertIn("/tmp/held-stack", prompt(r, "run report"))
        self.assertIn("git worktree list", prompt(r, "sync stack"))

    def test_missing_upper_ticket_has_no_merge_instruction(self):
        r = run([ticket(2), ticket(3)], overrides={"build #3": None})
        self.assertIsNone(r["error"])
        self.assertNotIn("press Merge on the top pull request", prompt(r, "run report"))

    def test_merge_is_held_until_github_confirms_the_complete_line(self):
        members = [
            {"number": 50, "branch": "feat/1-spec", "base": "main", "draft": True,
             "stackNumber": 7, "size": 3, "position": 1},
            {"number": 102, "branch": "feat/2", "base": "feat/1-spec", "draft": True,
             "stackNumber": 7, "size": 3, "position": 2},
            {"number": 103, "branch": "feat/3", "base": "feat/2", "draft": True,
             "stackNumber": 7, "size": 3, "position": 3},
        ]
        for action, readback in (("refused", members), ("created", members[:2]),
                                 ("created", [*members[:2], {**members[2], "base": "main"}])):
            with self.subTest(action=action, readback=readback):
                sync = {"rebases": [], "stack": {"number": 7, "action": action},
                        "pullRequests": readback, "decisions": [], "deviations": []}
                r = run([ticket(2), ticket(3)], overrides={"sync stack": sync})
                self.assertIn("hold the merge", prompt(r, "run report"))
                self.assertNotIn("press Merge", prompt(r, "run report"))

    def test_rerun_discovers_existing_members_before_assigning_new_positions(self):
        # The existing stack can include PRs for tickets outside this invocation.
        r = run([ticket(8)], base="feat/1-old")
        self.assertNotIn("place 2 of 2", prompt(r, "pr #8"))
        self.assertIn("repos/o/r/stacks/<stack number>", prompt(r, "sync stack"))

    def test_reused_bottom_pr_preserves_other_tickets_and_closing_lines(self):
        existing = {"number": 108, "url": "u", "branch": "feat/8", "merged": False, "headRepo": "o/r"}
        feature = run([ticket(8)], base="feat/1-old")
        bottom = run([ticket(8, open_pr=existing), ticket(9)], featureBranch=False)
        for result, label in ((feature, "feature pr"), (bottom, "pr #8")):
            with self.subTest(label=label):
                text = " ".join(prompt(result, label).split())
                self.assertIn("preserve every existing ticket and closing line", text)
                self.assertIn("append only missing", text)
        self.assertIn("verify the actual bottom PR", prompt(bottom, "pr #8"))
        self.assertIn("hold any claim about who closes this ticket", prompt(bottom, "pr #9"))

    def test_one_remaining_ticket_discovers_the_spec_stack_before_writing(self):
        discovery = {"kind": "feature", "bottomBranch": "feat/1-old", "bottomPr": 50}
        r = run([ticket(8)], plan_extra={"existingStack": discovery})
        self.assertIn("feat/1-old", prompt(r, "feature pr") if labels(r, "feature pr") else "")
        self.assertIn("sync stack", labels(r, "sync"))
        for missing in ({"kind": "unknown"}, {"kind": "ticket", "bottomBranch": "feat/4", "bottomPr": 104}):
            r = run([ticket(8)], plan_extra={"existingStack": missing})
            self.assertEqual([c["label"] for c in r["calls"]], ["plan"])
            self.assertTrue(r["error"])

    def test_ticket_bottom_outside_this_run_anchors_new_prs_and_keeps_the_bump(self):
        members = [
            {"number": 104, "branch": "feat/4", "base": "main"},
            {"number": 106, "branch": "feat/6", "base": "feat/4"},
        ]
        prior = {"kind": "ticket", "bottomPr": 104, "bottomBranch": "feat/4", "members": members}
        readback = [{**p, "stackNumber": 7, "draft": True, "size": 3, "position": i}
                    for i, p in enumerate([*members, {"number": 108, "branch": "feat/8", "base": "feat/6"}], 1)]
        sync = {"rebases": [], "stack": {"number": 7, "action": "added"},
                "pullRequests": readback, "bottomClosuresVerified": True, "decisions": [], "deviations": []}
        r = run([ticket(8)], plan_extra={"existingStack": prior}, overrides={"sync stack": sync})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "feature"), [])
        self.assertEqual(by_ticket(r)[8]["base"], "feat/6")
        self.assertIn("Never change the plugin manifests", prompt(r, "build #8"))
        self.assertEqual([e["pr"] for e in self.stack_entries(r)], [104, 106, 108])
        self.assertIn("Closes #8", prompt(r, "sync stack"))
        self.assertIn("bottom ticket PR #104", prompt(r, "sync stack"))
        self.assertIn("press Merge on the top pull request", prompt(r, "run report"))
        sync["bottomClosuresVerified"] = False
        r = run([ticket(8)], plan_extra={"existingStack": prior}, overrides={"sync stack": sync})
        self.assertIn("hold the merge", prompt(r, "run report"))

    def test_resume_uses_the_verified_member_base_when_siblings_share_a_blocker(self):
        members = [
            {"number": 102, "branch": "feat/2", "base": "main"},
            {"number": 103, "branch": "feat/3", "base": "feat/2"},
            {"number": 104, "branch": "feat/4", "base": "feat/3"},
        ]
        prior = {"kind": "ticket", "bottomPr": 102, "bottomBranch": "feat/2", "members": members}
        tickets = [
            ticket(number, blockers, open_pr={**member, "headRepo": "o/r", "merged": False})
            for number, blockers, member in zip((2, 3, 4), ([], [2], [2]), members)
        ]
        r = run(tickets, plan_extra={"existingStack": prior})
        self.assertIsNone(r["error"])
        self.assertIn("git fetch origin +refs/heads/feat/3:refs/remotes/origin/feat/3", prompt(r, "build #4"))
        self.assertIn("check out the existing PR branch `feat/4`", prompt(r, "build #4"))
        self.assertIn("its base is `feat/3`", prompt(r, "pr #4"))
        self.assertIn("PR #104 is already open for it: update that one", prompt(r, "pr #4"))

    def test_verified_rerun_keeps_an_older_member_outside_this_run(self):
        members = [
            {"number": 50, "branch": "feat/1-old", "base": "main", "draft": True,
             "stackNumber": 7, "size": 3, "position": 1},
            {"number": 104, "branch": "feat/4", "base": "feat/1-old", "draft": True,
             "stackNumber": 7, "size": 3, "position": 2},
            {"number": 108, "branch": "feat/8", "base": "feat/4", "draft": True,
             "stackNumber": 7, "size": 3, "position": 3},
        ]
        sync = {"rebases": [], "stack": {"number": 7, "action": "added"},
                "pullRequests": members, "decisions": [], "deviations": []}
        r = run([ticket(8)], base="feat/1-old", overrides={"sync stack": sync})
        self.assertEqual(r["out"]["stack"]["pullRequests"], members)
        self.assertIn("press Merge on the top pull request", prompt(r, "run report"))
        self.assertIn("Append new PRs after the actual current top", " ".join(prompt(r, "sync stack").split()))

    def test_stack_phase_rebases_and_stops_on_a_conflict(self):
        # ADR 0015, amended for #284: fixes move up by rebase and a leased push, and a conflict is never resolved.
        r = run([ticket(2), ticket(3, [2])])
        p = " ".join(prompt(r, "sync stack").split())
        self.assertIn("git rebase --onto <prepared tip below> <original fork>", p)
        self.assertIn("a merge would require replaying another blocker", p)
        self.assertNotIn("--rebase-merges", p)
        self.assertIn("pre-rewrite OIDs", p)
        self.assertIn("run `git rebase --abort`", p)
        self.assertIn("Never resolve a conflict", p)
        self.assertNotIn("merge, never rebase", p)
        self.assertNotIn("keep both sides", p)

    def test_without_the_agents_setting_runs_at_most_four_agents_at_once(self):
        r = run([ticket(n) for n in range(2, 12)])
        self.assertIsNone(r["error"])
        self.assertEqual(r["peak"], 4)
        self.assertEqual(len(labels(r, "build")), 10)

    def test_agents_setting_raises_how_many_agents_run_at_once(self):
        r = run([ticket(n) for n in range(2, 32)], agents=12)
        self.assertIsNone(r["error"])
        self.assertEqual(r["peak"], 12)
        self.assertEqual(len(labels(r, "build")), 30)

    def test_a_bad_agents_value_stops_before_any_agent(self):
        for bad in (0, -1, 1.5, "lots", "", "12", True, [4]):
            with self.subTest(agents=bad):
                r = run([ticket(2)], agents=bad)
                self.assertIsNotNone(r["error"])
                self.assertIn("args.agents", r["error"])
                self.assertIn(json.dumps(bad), r["error"])
                self.assertEqual(r["calls"], [])

    def test_the_pr_step_updates_a_pr_an_earlier_try_opened(self):
        r = run([ticket(2)])
        pr = " ".join(prompt(r, "pr #2").split())
        self.assertIn("gh api 'repos/o/r/pulls?state=open&head=o:feat/2'", pr)
        self.assertIn("update that one instead of opening a second", pr)

    def test_the_pr_step_never_updates_a_fork_pr_from_a_branch_of_the_same_name(self):
        # PR #281 review R1: the script drops a fork's open PR for the ticket. The PR step's search for one
        # an earlier try opened is limited to branches in this repository, so it cannot pick the fork's.
        r = run([ticket(2, open_pr={"number": 9, "url": "u", "branch": "feat/2", "merged": False,
                                    "headRepo": "stranger/r"})])
        self.assertIsNone(r["error"])
        pr = " ".join(prompt(r, "pr #2").split())
        self.assertNotIn("PR #9", pr)
        self.assertIn("head=o:feat/2", pr)
        self.assertNotIn("if a pull request is open from `feat/2`,", pr)
        self.assertIn("Never update a pull request whose branch is in a fork", pr)

    def test_uses_the_agreed_model_for_each_step(self):
        r = run([ticket(2)])
        models = {c["label"].split(" ")[0]: c["model"] for c in r["calls"]}
        self.assertEqual(models, {
            "plan": "sonnet", "build": "opus", "pr": "sonnet", "review": "opus", "post": "sonnet",
            "wait": "haiku", "fix": None, "run": "sonnet",
        })
        isolated = {c["label"] for c in r["calls"] if c["isolation"] == "worktree"}
        self.assertEqual(isolated, {"build #2"})

    def test_every_step_with_the_run_rules_is_told_to_follow_the_repository_rules(self):
        # A nested agent may not load CLAUDE.md on its own, so the rules each step gets name the repository's.
        r = run([ticket(2)])
        ruled = [c for c in r["calls"] if "Rules for every step of this run" in c["prompt"]]
        self.assertTrue(ruled)
        for c in ruled:
            with self.subTest(c["label"]):
                self.assertIn("Follow the repository's AGENTS.md, CONTRIBUTING.md and any CLAUDE.md", c["prompt"])

    def test_refuses_a_dependency_cycle_before_building(self):
        r = run([ticket(2, [3]), ticket(3, [2])])
        self.assertIn("cycle", r["error"])
        self.assertEqual(labels(r, "build"), [])

    def test_skips_tickets_that_are_closed_or_not_ready(self):
        r = run([ticket(2), ticket(3, labels=["needs-triage"]), ticket(4, state="closed")])
        self.assertEqual(labels(r, "build"), ["build #2"])
        self.assertEqual(r["out"]["skipped"], [3, 4])
        texts = [e["text"] for e in r["out"]["ledger"]]
        self.assertTrue(any("#3" in t and "ready-for-agent" in t for t in texts))

    def test_explicit_ticket_list_builds_unlabelled_tickets(self):
        r = run([ticket(2, labels=[])], tickets=[2])
        self.assertEqual(labels(r, "build"), ["build #2"])

    def test_a_ticket_with_two_blockers_builds_on_the_later_one_in_the_line(self):
        # #252: the line is 2, 3, 4, so 4 builds on 3 and no branch merges another in.
        r = run([ticket(2), ticket(3), ticket(4, [3, 2])])
        p = " ".join(prompt(r, "build #4").split())
        self.assertIn("`git fetch origin feat/3`", p)
        self.assertNotIn("merge `origin/", p)
        self.assertEqual(by_ticket(r)[4]["base"], "feat/3")

    def test_stacks_on_an_open_blocker_outside_the_run(self):
        r = run([ticket(2, [9])], [{"number": 9, "state": "open", "openPrBranch": "feat/9"}])
        self.assertEqual(by_ticket(r)[2]["base"], "feat/9")

    def test_does_not_build_on_an_open_outside_blocker_without_a_pr(self):
        r = run([ticket(2, [9])], [{"number": 9, "state": "open"}])
        self.assertEqual(labels(r, "build"), [])
        self.assertEqual(by_ticket(r)[2]["status"], "not built")

    def test_does_not_build_when_an_outside_blocker_has_no_state(self):
        r = run([ticket(2, [9])])
        self.assertEqual(labels(r, "build"), [])
        self.assertEqual(by_ticket(r)[2]["status"], "not built")
        texts = [e["text"] for e in r["out"]["ledger"]]
        self.assertTrue(any("no state for blocker #9" in t for t in texts))

    # --- A skipped blocker's state comes from the plan's ticket list (#313) -----------------------

    def test_a_closed_skipped_blocker_lets_its_dependant_build_from_the_base(self):
        r = run([ticket(9, state="closed"), ticket(2, [9])])
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "build"), ["build #2"])
        self.assertEqual(by_ticket(r)[2]["base"], "main")
        texts = [e["text"] for e in r["out"]["ledger"]]
        self.assertFalse(any("no state for blocker #9" in t for t in texts), texts)
        self.assertTrue(any("#9" in t and "ticket list" in t for t in texts), texts)

    def test_an_open_skipped_blocker_with_a_pr_becomes_its_dependants_base(self):
        open_pr = {"number": 19, "url": "u", "branch": "feat/9-x", "merged": False, "headRepo": "o/r"}
        r = run([ticket(9, labels=[], open_pr=open_pr), ticket(2, [9])])
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "build"), ["build #2"])
        self.assertEqual(by_ticket(r)[2]["base"], "feat/9-x")

    def test_an_open_skipped_blocker_without_a_pr_still_stops_its_dependant(self):
        for pr in (None,
                   {"number": 19, "url": "u", "branch": "feat/9-x", "merged": True, "headRepo": "o/r"},
                   {"number": 19, "url": "u", "branch": "feat/9-x", "merged": False, "headRepo": "x/r"}):
            with self.subTest(pr=pr):
                r = run([ticket(9, labels=[], open_pr=pr), ticket(2, [9])])
                self.assertEqual(labels(r, "build"), [])
                self.assertEqual(by_ticket(r)[2]["status"], "not built")
                texts = [e["text"] for e in r["out"]["ledger"]]
                self.assertTrue(any("blocker #9 is open, outside this run, and has no PR" in t for t in texts), texts)

    def test_blocker_states_win_over_the_ticket_list(self):
        r = run([ticket(9, labels=[]), ticket(2, [9])], [{"number": 9, "state": "open", "openPrBranch": "feat/9"}])
        self.assertEqual(by_ticket(r)[2]["base"], "feat/9")

    def test_does_not_build_after_a_blocker_fails(self):
        r = run([ticket(2), ticket(3, [2])], overrides={"build #2": None})
        self.assertEqual(labels(r, "build"), ["build #2"])
        self.assertEqual(by_ticket(r)[3]["status"], "not built")

    def test_plan_only_stops_before_building(self):
        r = run([ticket(2)], planOnly=True)
        self.assertEqual([c["label"] for c in r["calls"]], ["plan"])
        self.assertEqual(r["out"]["inScope"], [2])

    # --- Feature PR first, and a one-ticket spec gets one PR into main (#251) --------------------

    def test_a_multi_ticket_spec_opens_the_feature_pr_before_any_build(self):
        r = run([ticket(3, [2]), ticket(2), ticket(4)])
        self.assertIsNone(r["error"])
        order = [c["label"] for c in r["calls"]]
        self.assertEqual(order[:2], ["plan", "feature pr"])
        self.assertLess(order.index("feature pr"), min(order.index(l) for l in labels(r, "build")))
        f = " ".join(prompt(r, "feature pr").split())
        self.assertIn("from `origin/main`", f)
        self.assertIn("version bump", f)
        self.assertIn("as the branch's first commit", f)
        self.assertIn("as a draft", f)
        self.assertIn("into `main`", f)
        for line in ("Closes #1", "Closes #2", "Closes #3", "Closes #4"):
            self.assertIn(line, f)
        # The tickets are listed in line order: blockers first, then ticket number.
        self.assertLess(f.index("1. #2"), f.index("2. #3"))
        self.assertLess(f.index("2. #3"), f.index("3. #4"))
        self.assertEqual(r["out"]["featurePr"]["number"], 50)

    def test_an_unblocked_ticket_branches_from_the_feature_branch(self):
        r = run([ticket(2), ticket(3, [2])])
        bases = {n: t["base"] for n, t in by_ticket(r).items()}
        self.assertEqual(bases, {2: "feat/1-spec", 3: "feat/2"})

    def test_build_agents_never_change_the_manifests_under_a_feature_pr(self):
        r = run([ticket(2), ticket(3, [2])])
        for label in ("build #2", "build #3"):
            text = " ".join(prompt(r, label).split())
            self.assertIn("Never change the plugin manifests or the version", text, label)
            self.assertNotIn("as your branch's first commit", text, label)

    def test_ticket_prs_keep_closes_give_their_place_and_name_the_feature_pr(self):
        r = run([ticket(2), ticket(3, [2]), ticket(4, [3])])
        for n in (2, 3, 4):
            text = " ".join(prompt(r, f"pr #{n}").split())
            self.assertIn(f"Closes #{n}", text)
            self.assertIn("fills in each position from GitHub", text)
            self.assertIn("feature PR #50 closes ticket", text)
            self.assertNotIn("retarget", text)
            self.assertIn("Make no other linking call", text)
            self.assertIn("never say this PR is linked", text)

    def test_a_one_ticket_spec_gets_one_pr_into_main_that_carries_the_bump(self):
        r = run([ticket(2)])
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "feature"), [])
        self.assertEqual(by_ticket(r)[2]["base"], "main")
        build = " ".join(prompt(r, "build #2").split())
        self.assertIn("version bump", build)
        self.assertIn("as your branch's first commit", build)
        pr = " ".join(prompt(r, "pr #2").split())
        self.assertIn("Closes #1", pr)
        self.assertIn("Closes #2", pr)
        self.assertNotIn("place 1", pr)
        self.assertIsNone(r["out"]["featurePr"])

    def test_one_ticket_in_scope_of_many_is_a_one_ticket_run(self):
        r = run([ticket(2), ticket(3, labels=[])])
        self.assertEqual(labels(r, "feature"), [])
        self.assertEqual(by_ticket(r)[2]["base"], "main")

    def test_feature_branch_off_puts_the_bump_and_every_closes_line_on_the_bottom_ticket_pr(self):
        r = run([ticket(3, [2]), ticket(2)], featureBranch=False)
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "feature"), [])
        bases = {n: t["base"] for n, t in by_ticket(r).items()}
        self.assertEqual(bases, {2: "main", 3: "feat/2"})
        bottom_build = " ".join(prompt(r, "build #2").split())
        self.assertIn("as your branch's first commit", bottom_build)
        upper_build = " ".join(prompt(r, "build #3").split())
        self.assertIn("Never change the plugin manifests or the version", upper_build)
        bottom = " ".join(prompt(r, "pr #2").split())
        for line in ("Closes #1", "Closes #2", "Closes #3"):
            self.assertIn(line, bottom)
        self.assertIn("fills in each position from GitHub", bottom)
        upper = " ".join(prompt(r, "pr #3").split())
        self.assertIn("Closes #3", upper)
        self.assertNotIn("Closes #1", upper)
        self.assertIn("fills in each position from GitHub", upper)
        self.assertIn("the bottom pull request, for ticket #2, closes ticket #3", upper)

    def test_a_bad_feature_branch_value_stops_before_any_agent(self):
        for bad in ("off", 0, "false"):
            r = run([ticket(2)], featureBranch=bad)
            self.assertIn("args.featureBranch", r["error"] or "")
            self.assertEqual(r["calls"], [])

    def test_base_names_the_feature_branch_to_reuse(self):
        r = run([ticket(2), ticket(3, [2])], base="feat/1-old")
        self.assertIsNone(r["error"])
        f = " ".join(prompt(r, "feature pr").split())
        self.assertIn("`feat/1-old`", f)
        self.assertIn("reuse", f)
        self.assertIn("Bump the version again only if", f)
        self.assertEqual(by_ticket(r)[2]["base"], "feat/1-old")

    def test_base_with_one_ticket_still_reuses_the_feature_branch(self):
        r = run([ticket(2)], base="feat/1-old")
        self.assertEqual(labels(r, "feature"), ["feature pr"])
        self.assertEqual(by_ticket(r)[2]["base"], "feat/1-old")

    def test_base_with_feature_branch_off_stops_before_any_agent(self):
        r = run([ticket(2)], base="feat/1-old", featureBranch=False)
        self.assertIn("featureBranch", r["error"] or "")
        self.assertEqual(r["calls"], [])

    def test_feature_pr_from_the_plan_is_never_used_as_a_ticket_pr(self):
        feature = {"number": 50, "branch": "feat/1-old", "headRepo": "o/r", "merged": False}
        r = run([ticket(2, open_pr=feature)], base=feature["branch"])
        self.assertNotIn("PR #50 is already open for it", prompt(r, "pr #2"))
        self.assertNotIn("existing PR branch", prompt(r, "build #2"))

    def test_feature_branch_reuse_preserves_local_only_commits(self):
        f = prompt(run([ticket(2)], base="feat/1-old"), "feature pr")
        self.assertNotIn("git switch -C", f)
        self.assertIn("git merge-base --is-ancestor", f)

    def test_feature_worktree_left_after_failure_is_reported(self):
        failed = {"branch": "", "number": 0, "worktree": "/scratch/feature", "worktreeLeft": True,
                  "decisions": [], "deviations": ["feature push failed"]}
        r = run([ticket(2), ticket(3)], overrides={"feature pr": failed})
        self.assertFalse(labels(r, "build"))
        self.assertIn("/scratch/feature", r["error"] or str(r["out"]))
        self.assertIn("feature push failed", r["error"] or str(r["out"]))

    def test_a_failed_feature_pr_step_builds_nothing(self):
        r = run([ticket(2), ticket(3)], overrides={"feature pr": None})
        self.assertEqual(labels(r, "build"), [])
        self.assertIn("feature PR", r["error"] or "")

    def test_the_feature_pr_step_never_merges_marks_ready_or_rebases(self):
        f = prompt(run([ticket(2), ticket(3)]), "feature pr")
        self.assertIn("Never merge a pull request", f)
        self.assertIn("never mark a PR ready for review", f)
        self.assertIn("never rebase or force-push a pushed branch", f)

    # --- One GitHub stack, and how to merge it (#252) -------------------------------------------

    def stack_entries(self, r):
        p = prompt(r, "sync stack")
        start = p.index("[\n")
        return json.loads(p[start:p.index("\n]", start) + 2])

    def test_the_line_is_blockers_first_then_ticket_number(self):
        r = run([ticket(5, [3]), ticket(4, [3]), ticket(3), ticket(2)], planOnly=True)
        self.assertEqual(r["out"]["line"], [2, 3, 4, 5])
        r = run([ticket(2, [4]), ticket(3), ticket(4)], planOnly=True)
        self.assertEqual(r["out"]["line"], [3, 4, 2])

    def test_a_three_ticket_line_is_listed_bottom_first_from_the_feature_pr(self):
        r = run([ticket(2), ticket(3, [2]), ticket(4, [3])])
        self.assertIsNone(r["error"])
        entries = self.stack_entries(r)
        self.assertEqual([(e["place"], e["pr"], e["branch"], e["stackBase"]) for e in entries], [
            (1, 50, "feat/1-spec", "main"),
            (2, 102, "feat/2", "feat/1-spec"),
            (3, 103, "feat/3", "feat/2"),
            (4, 104, "feat/4", "feat/3"),
        ])

    def test_tickets_sharing_a_blocker_build_in_parallel_and_end_in_one_line(self):
        r = run([ticket(2), ticket(4, [2]), ticket(3, [2])])
        bases = {n: t["base"] for n, t in by_ticket(r).items()}
        # Both build from their real blocker, in parallel ...
        self.assertEqual(bases[3], "feat/2")
        self.assertEqual(bases[4], "feat/2")
        # ... and the Stack phase puts the higher number on the lower.
        entries = self.stack_entries(r)
        self.assertEqual([e["branch"] for e in entries], ["feat/1-spec", "feat/2", "feat/3", "feat/4"])
        self.assertEqual(entries[3]["stackBase"], "feat/3")

    def test_feature_branch_off_stacks_from_the_bottom_ticket_pr(self):
        r = run([ticket(2), ticket(3, [2])], featureBranch=False)
        entries = self.stack_entries(r)
        self.assertEqual([(e["place"], e["pr"], e["stackBase"]) for e in entries], [(1, 102, "main"), (2, 103, "feat/2")])

    def test_a_blocker_outside_the_run_sits_below_the_line(self):
        r = run([ticket(2, [9]), ticket(3)], [{"number": 9, "state": "open", "openPrBranch": "feat/9"}])
        self.assertIsNone(r["error"])
        self.assertEqual(by_ticket(r)[2]["base"], "feat/9")
        self.assertIn("sync stack", labels(r, "sync"))

    def test_a_one_ticket_spec_makes_no_stack(self):
        r = run([ticket(2)])
        self.assertEqual(labels(r, "sync"), [])
        self.assertIsNone(r["out"]["stack"])

    def test_the_stack_phase_rebases_sets_bases_then_creates_the_stack_over_rest(self):
        r = run([ticket(2), ticket(3, [2])])
        p = " ".join(prompt(r, "sync stack").split())
        self.assertIn("company-skills:stacking-pull-requests", p)
        self.assertIn("--force-with-lease", p)
        self.assertIn("Never publish a prefix on failure", p)
        self.assertIn("gh api --method PATCH repos/o/r/pulls/<number> -f base=<stackBase>", p)
        self.assertIn("gh api --method POST repos/o/r/stacks", p)
        self.assertIn("repos/o/r/stacks/<stack number>/add", p)
        self.assertIn("read back every pull request's `stack` field", p.lower())
        # Bases are set while no pull request is in a stack yet.
        self.assertLess(p.index("PATCH"), p.index("POST repos/o/r/stacks"))

    def test_a_rerun_adds_new_pull_requests_to_the_top_of_the_existing_stack(self):
        r = run([ticket(2), ticket(3, [2])], base="feat/1-old")
        p = " ".join(prompt(r, "sync stack").split())
        self.assertIn("already in a stack", p)
        self.assertIn("/add", p)
        self.assertIn("never open a second stack", p)

    def test_a_refused_stack_call_is_a_deviation_and_changes_nothing_else(self):
        sync = {"rebases": [], "stack": {"number": None, "action": "refused", "message": "422 cannot form a stack"},
                "pullRequests": [], "decisions": [], "deviations": []}
        r = run([ticket(2), ticket(3, [2])], overrides={"sync stack": sync})
        self.assertIsNone(r["error"])
        devs = [e["text"] for e in r["out"]["ledger"] if e["kind"] == "deviation" and e["step"] == "stack"]
        self.assertTrue(any("refused" in t and "422 cannot form a stack" in t for t in devs), devs)
        self.assertEqual(by_ticket(r)[2]["status"], "clean")
        self.assertEqual(by_ticket(r)[3]["status"], "clean")

    def test_the_stack_reaches_the_result_and_the_report(self):
        r = run([ticket(2), ticket(3, [2])])
        self.assertEqual(r["out"]["stack"]["number"], 7)
        report = " ".join(prompt(r, "run report").split())
        self.assertIn('"stackNumber": 7', prompt(r, "run report"))
        self.assertIn("the stack number", report)
        self.assertIn("each pull request from the bottom up, with its base, draft state and place as GitHub reports them", report)
        self.assertIn("the order to mark pull requests Ready: bottom up", report)
        self.assertIn("press Merge on the top pull request once every pull request is reviewed and green", report)
        self.assertIn("never merge feature PR #50 alone", report)
        self.assertNotIn("chain", report)

    def test_without_a_feature_pr_the_report_names_the_bottom_ticket_pr(self):
        r = run([ticket(2), ticket(3, [2])], featureBranch=False)
        report = " ".join(prompt(r, "run report").split())
        self.assertIn("press Merge on the top pull request", report)
        self.assertIn("never merge the bottom pull request, for ticket #2, alone", report)

    def test_no_prompt_forbids_gh_stack_and_every_prompt_keeps_the_rules(self):
        r = run([ticket(2), ticket(3, [2])])
        for c in r["calls"]:
            text = " ".join(c["prompt"].split())
            with self.subTest(c["label"]):
                self.assertNotRegex(text, r"(?i)(never|do not|don't) (use |run )?`?gh stack")
                if "Rules for every step of this run" in text:
                    self.assertIn("Never merge a pull request", text)
                    self.assertIn("never mark a PR ready for review", text)
                    self.assertIn("never rebase or force-push a pushed branch unless this prompt says to (only the Stack phase does)", text)

    # --- Review phase: no review requests and no waits for a review (#225) ----------------------

    def test_no_agent_is_asked_to_request_a_review_or_wait_for_one(self):
        # The Claude review routine ignores a request from the agent account itself, and GitHub refuses a
        # review request to a PR's own author, so the run never asks for one; ADR 0014's reviewer reviews a
        # push to a ready PR on its own.
        for scenario in ([ticket(2)], [ticket(2), ticket(3, [2])]):
            r = run(scenario)
            self.assertIsNone(r["error"])
            for c in r["calls"]:
                with self.subTest(c["label"]):
                    text = " ".join(c["prompt"].split())
                    self.assertNotIn("cipherstash-agent", text)
                    self.assertNotIn("claude-review.yml", text)
                    self.assertNotIn("review routine", text)
                    self.assertNotIn("request a review from", text)
                    self.assertNotIn("Wait up to 15 minutes for a submitted review", text)

    def test_the_pr_step_requests_no_review(self):
        pr = " ".join(prompt(run([ticket(2)]), "pr #2").split())
        self.assertIn("Keep it a draft. Request no review", pr)

    def test_the_review_phase_waits_for_ci_only(self):
        r = run([ticket(2)])
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "wait"), ["wait #2.1"])
        wait = next(c for c in r["calls"] if c["label"] == "wait #2.1")
        self.assertEqual(wait["model"], "haiku")
        text = " ".join(wait["prompt"].split())
        self.assertIn("Check CI on pull request #", text)
        self.assertIn("do not request a review", text)
        self.assertEqual(by_ticket(r)[2]["status"], "clean")

    def test_the_review_phase_waits_again_while_ci_is_pending(self):
        pending = {"headSha": "b2", "ci": "pending", "failingChecks": [], "deviations": []}
        r = run([ticket(2)], overrides={"wait #2.1": pending})
        self.assertEqual(labels(r, "wait"), ["wait #2.1", "wait #2.2"])

    def test_finished_ci_ends_the_wait(self):
        for ci in ("passed", "failed", "none"):
            done = {"headSha": "b2", "ci": ci, "failingChecks": [], "deviations": []}
            r = run([ticket(2)], overrides={"wait #2.1": done})
            self.assertEqual(labels(r, "wait"), ["wait #2.1"], ci)

    def test_the_routine_argument_is_gone(self):
        self.assertNotIn("routine", SCRIPT.read_text())
        text = (SKILL_DIR / "SKILL.md").read_text()
        self.assertNotIn("routine", text)
        r = run([ticket(2)])
        self.assertNotIn("reviewRoutine", json.dumps(r["out"]))
        self.assertFalse(any("routine" in e["text"].lower() for e in r["out"]["ledger"]))

    def test_ci_that_has_not_passed_is_not_clean(self):
        for ci in ("pending", "failed", "unknown"):
            r = run([ticket(2)], overrides={"fix loop #2": {"ci": ci}})
            t = by_ticket(r)[2]
            self.assertEqual(t["status"], f"ci {ci}", ci)
            self.assertEqual(t["ci"], ci)
        r = run([ticket(2)], overrides={"fix loop #2": {"ci": None}})
        self.assertEqual(by_ticket(r)[2]["status"], "ci unknown")
        for ci in ("passed", "none"):
            r = run([ticket(2)], overrides={"fix loop #2": {"ci": ci}})
            self.assertEqual(by_ticket(r)[2]["status"], "clean", ci)

    def test_build_and_review_name_a_fallback_without_mattpocock_skills(self):
        r = run([ticket(2)])
        build = " ".join(prompt(r, "build #2").split())
        self.assertIn("If `mattpocock-skills:tdd` cannot be loaded", build)
        self.assertIn("red, green, refactor", build[build.index("cannot be loaded"):])
        review = " ".join(prompt(r, "review #2").split())
        self.assertIn("If `mattpocock-skills:code-review` cannot be loaded", review)
        self.assertIn("review the diff against ticket #2", review)
        for text in (build, review):
            self.assertIn("record a deviation", text[text.index("cannot be loaded"):])

    def test_run_report_gets_every_ledger_entry(self):
        r = run([ticket(2), ticket(3, labels=[])])
        self.assertIn("Skipped #3", prompt(r, "run report"))
        self.assertEqual(labels(r, "run"), ["run report"])


    # --- Fix phase: the fix loop (#201) -------------------------------------------------------

    def loops(self, r):
        return [c for c in r["calls"] if c.get("workflow")]

    def test_fix_phase_calls_the_fix_loop_once_per_pull_request(self):
        r = run([ticket(2), ticket(3, [2])])
        self.assertIsNone(r["error"])
        loops = self.loops(r)
        self.assertEqual(sorted(c["label"] for c in loops), ["fix loop #2", "fix loop #3"])
        for c in loops:
            self.assertEqual(c["workflow"], {"scriptPath": FIX_LOOP})
        args = {c["label"]: c["args"] for c in loops}
        self.assertEqual(args["fix loop #2"]["pr"], "https://example.test/pr/2")
        self.assertEqual(args["fix loop #3"]["pr"], "https://example.test/pr/3")
        self.assertEqual(args["fix loop #2"]["rounds"], 3)

    def test_the_fix_loop_runs_after_the_independent_review(self):
        r = run([ticket(2)])
        order = [c["label"] for c in r["calls"]]
        self.assertLess(order.index("review #2"), order.index("fix loop #2"))
        self.assertLess(order.index("fix loop #2"), order.index("run report"))

    def test_the_round_cap_defaults_to_three_and_an_override_is_passed_through(self):
        r = run([ticket(2)])
        self.assertEqual(self.loops(r)[0]["args"]["rounds"], 3)
        r = run([ticket(2)], maxFixRounds=5)
        self.assertEqual(self.loops(r)[0]["args"]["rounds"], 5)

    def test_the_fix_loop_starts_no_workflow_of_its_own(self):
        # Workflows nest one level only: workflow() inside a child throws.
        child = (SKILL_DIR.parent / "review-fix-loop" / "workflows" / "review-fix-loop.js").read_text()
        self.assertNotIn("workflow(", child)

    def test_wait_rounds_reach_the_fix_loop_only_when_given(self):
        r = run([ticket(2)])
        self.assertNotIn("waitRounds", self.loops(r)[0]["args"])
        r = run([ticket(2)], waitRounds=1)
        self.assertEqual(self.loops(r)[0]["args"]["waitRounds"], 1)

    def test_a_round_cap_that_is_not_a_whole_number_stops_before_any_work(self):
        for bad in (0, -1, 1.5, "3"):
            r = run([ticket(2)], maxFixRounds=bad)
            self.assertIn("args.maxFixRounds", r["error"], bad)
            self.assertEqual(r["calls"], [])

    def test_a_wait_count_that_is_not_a_whole_number_stops_before_any_work(self):
        for bad in (0, -1, 1.5, "2"):
            r = run([ticket(2)], waitRounds=bad)
            self.assertIn("args.waitRounds", r["error"], bad)
            self.assertEqual(r["calls"], [])

    def test_fix_loops_run_one_at_a_time(self):
        # Each fix loop's steps fetch into the refs that every worktree of the clone shares.
        r = run([ticket(2), ticket(3), ticket(4)])
        self.assertIsNone(r["error"])
        self.assertEqual(len(self.loops(r)), 3)
        self.assertEqual(r["loopsPeak"], 1)

    def test_the_fix_loop_gets_a_url_of_the_run_repository_when_the_pr_has_none(self):
        r = run([ticket(2)], overrides={"pr #2": {"number": 102, "url": "", "headSha": "b2", "base": "main",
                                                  "decisions": [], "deviations": []}})
        self.assertIsNone(r["error"])
        self.assertRegex(self.loops(r)[0]["args"]["pr"], r"^https://github\.com/[^/]+/[^/]+/pull/102$")

    def test_agents_that_check_out_a_branch_release_it_whether_or_not_they_pushed(self):
        # Each worktree keeps its branch checked out, and git refuses a branch another worktree holds, so the
        # next agent's checkout of feat/<n> fails unless the agent before it detaches.
        r = run([ticket(2), ticket(3, [2])])
        for label in ("build #2", "sync stack"):
            with self.subTest(label=label):
                text = " ".join(prompt(r, label).split())
                self.assertIn("git switch --detach", text)
                self.assertRegex(text, r"pushed or not")

    def test_agents_put_their_worktree_back_and_never_remove_it(self):
        # A worktree left holding a ticket branch made stacking-pull-requests stop, and the agent re-cloned to get
        # past it. Each agent puts its worktree back where it started, so the runtime removes it, and detaches only
        # when it has uncommitted changes, which keeps them.
        r = run([ticket(2), ticket(3, [2])])
        for label in ("build #2", "sync stack"):
            with self.subTest(label=label):
                text = " ".join(prompt(r, label).split())
                self.assertIn("git branch --show-current", text)
                self.assertIn("switch back to the branch this worktree started on", text)
                self.assertIn("which keeps the uncommitted changes where they are and frees the branch", text)
                self.assertIn("Never remove, reset, clean or stash this worktree", text)
                self.assertIn('"worktreeLeft": false only when the worktree is back on the branch and commit it started on', text)
                self.assertLess(text.index("git branch --show-current"), text.index("git fetch origin"))

    def test_sync_allows_the_clean_worktree_to_return_to_its_starting_branch(self):
        r = run([ticket(2), ticket(3, [2])])
        text = " ".join(prompt(r, "sync stack").split())
        self.assertNotIn("Never check out a branch itself", text)
        self.assertIn("After the last entry, follow the release step", text)
        self.assertIn("switch back to the branch this worktree started on", text)

    def test_a_clean_run_names_no_worktree(self):
        r = run([ticket(2), ticket(3, [2])])
        self.assertIsNone(r["error"])
        self.assertEqual(r["out"]["worktreesLeft"], [])
        self.assertFalse(any("worktree may remain" in e["text"] for e in r["out"]["ledger"]))

    def test_each_worktree_left_is_named_with_its_path_in_the_report(self):
        left = {"status": "done", "branch": "feat/3", "base": "feat/2", "headSha": "b3", "criteria": [],
                "checks": [], "worktree": "/wt/build-3", "worktreeLeft": True, "decisions": [], "deviations": []}
        silent = {"rebases": [], "decisions": [], "deviations": []}
        r = run([ticket(2), ticket(3, [2])], overrides={"build #3": left, "sync stack": silent})
        self.assertIsNone(r["error"])
        self.assertEqual(r["out"]["worktreesLeft"], [
            {"ticket": 3, "step": "build", "path": "/wt/build-3"},
            {"ticket": None, "step": "stack", "path": None},
        ])
        texts = [e["text"] for e in r["out"]["ledger"] if e["kind"] == "deviation"]
        self.assertTrue(any("/wt/build-3" in x and "git worktree remove /wt/build-3" in x and "In this session" in x and "worker returned this path" in x
                            for x in texts), texts)
        self.assertTrue(any("returned no worktree path" in x for x in texts), texts)
        report = " ".join(prompt(r, "run report").split())
        self.assertIn("worktreesLeft", report)
        self.assertIn("/wt/build-3", report)

    def test_a_build_that_throws_names_its_worktree_as_unknown(self):
        r = run([ticket(2)], overrides={"build #2": {"__throw": "stalled"}})
        self.assertIsNone(r["error"])
        self.assertEqual(r["out"]["worktreesLeft"], [{"ticket": 2, "step": "build", "path": None}])

    def test_spent_budget_before_build_does_not_claim_its_worktree_exists(self):
        r = run([ticket(2)], overrides={"build #2": {"__throw": "spent budget"}})
        self.assertIsNone(r["error"])
        notes = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["step"] == "build"]
        self.assertTrue(any("may have stopped before creating one" in note for note in notes), notes)
        self.assertTrue(any("no recorded path does not establish ownership" in note for note in notes), notes)

    def test_review_post_gets_the_review_handoff_file(self):
        review = {"reviewedSha": "b2", "handoffPath": "/tmp/run/review.json", "skillsUsed": [],
                  "findings": [{"id": "F1", "severity": "major", "location": "a.go:1", "claim": "c"}],
                  "limits": [], "decisions": [], "deviations": []}
        r = run([ticket(2)], overrides={"review #2": review})
        text = prompt(r, "post review #2")
        self.assertIn("/tmp/run/review.json", text)
        self.assertNotIn('"F1"', text)

    def test_review_findings_file_goes_under_the_working_trees_scratch_folder(self):
        # #350: the findings file went to the host scratchpad or "outside the repository".
        r = run([ticket(2)])
        root = "<root>/.scratch/implement-tickets"
        review = prompt(r, "review #2")
        self.assertIn(f"`{root}/spec-1/review-2-b2.json`", review)
        self.assertIn("`git rev-parse --show-toplevel` prints in your working directory", review)
        self.assertIn(self.scratch_command("spec-1"), review)
        self.assertNotIn("outside the repository", review)
        # With no file from the review, the post agent writes the findings to the same place.
        post = prompt(r, "post review #2")
        self.assertIn(f"`{root}/spec-1/review-2-b2.json`", post)
        self.assertIn(self.scratch_command("spec-1"), post)
        for text in (review, post):
            self.assertNotIn("scratchpad", text)
            self.assertNotIn(".scratch/.gitignore", text)

    def test_tickets_only_run_names_its_scratch_folder_by_sorted_tickets(self):
        r = run([ticket(13), ticket(12)], spec=None, tickets=[13, 12])
        self.assertIn("/.scratch/implement-tickets/tickets-12-13/review-12-b12.json`", prompt(r, "review #12"))

    def test_review_findings_file_outside_the_scratch_folder_is_a_deviation(self):
        r = run([ticket(2)], overrides={"review #2": review_with(FINDING, "b2")})
        self.assertIn("/tmp/run/review.json", prompt(r, "post review #2"))
        notes = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["step"] == "review"]
        self.assertTrue(any("/tmp/run/review.json" in n and ".scratch/implement-tickets/" in n for n in notes), notes)
        inside = {**review_with(FINDING, "b2"), "handoffPath": "/clone/.scratch/implement-tickets/spec-1/review-2-b2.json"}
        r = run([ticket(2)], overrides={"review #2": inside})
        notes = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["step"] == "review"]
        self.assertFalse(any(".scratch/implement-tickets/" in n for n in notes), notes)

    def test_only_the_exact_findings_path_under_this_clone_counts_as_in_the_scratch_folder(self):
        # PR #358 F7: a substring test accepted any path holding /.scratch/implement-tickets/.
        def deviates(path):
            r = run([ticket(2)], overrides={"review #2": {**review_with(FINDING, "b2"), "handoffPath": path}})
            notes = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["step"] == "review"]
            return any(path in n and "not the path" in n for n in notes)

        self.assertFalse(deviates("/clone/.scratch/implement-tickets/spec-1/review-2-b2.json"))
        for path in ("/elsewhere/.scratch/implement-tickets/spec-1/review-2-b2.json",
                     "/clone/x/../.scratch/implement-tickets/spec-1/review-2-b2.json",
                     "/clone/.scratch/implement-tickets/./spec-1/review-2-b2.json",
                     "/clone/.scratch/implement-tickets/spec-9/review-2-b2.json",
                     "/clone/.scratch/implement-tickets/spec-1/review-2-old.json",
                     "/clone/sub/.scratch/implement-tickets/spec-1/review-2-b2.json"):
            with self.subTest(path):
                self.assertTrue(deviates(path))

    @staticmethod
    def scratch_command(run_name):
        contributing = (ROOT / "CONTRIBUTING.md").read_text()
        rule = contributing.split("## Where a skill writes its files", 1)[1].split("```sh\n", 1)[1].split("\n```", 1)[0]
        expected = rule.replace("<skill>", "implement-tickets").replace("<run>", run_name)
        return f'(cd "$(git rev-parse --show-toplevel)" && {expected})'

    def test_the_scratch_command_is_contributings_and_refuses_symlinks_and_tracked_files(self):
        # PR #358 F5: mkdir -p and printf followed a committed .scratch symlink and overwrote a tracked .gitignore.
        command = self.scratch_command("spec-1")
        self.assertIn(command, prompt(run([ticket(2)]), "review #2"))

        def attempt(setup):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp).resolve()
                root, outside = tmp / "repo", tmp / "outside"
                root.mkdir()
                outside.mkdir()
                (outside / ".gitignore").write_text("keep\n")
                env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp)}
                subprocess.run(["git", "init", "-q"], cwd=root, check=True, env=env)
                setup(root, outside, env)
                done = subprocess.run(["sh", "-c", command], cwd=root, capture_output=True, env=env)
                ignore = root / ".scratch/implement-tickets/.gitignore"
                return (done.returncode, (outside / ".gitignore").read_text(), sorted(p.name for p in outside.iterdir()),
                        ignore.read_text() if ignore.is_file() and not ignore.is_symlink() else None)

        def folder_link(root, outside, env):
            (root / ".scratch").mkdir()
            (root / ".scratch/implement-tickets").symlink_to(outside)

        def scratch_link(root, outside, env):
            (root / ".scratch").symlink_to(outside)

        def ignore_link(root, outside, env):
            (root / ".scratch/implement-tickets").mkdir(parents=True)
            (root / ".scratch/implement-tickets/.gitignore").symlink_to(outside / ".gitignore")

        def tracked(root, outside, env):
            (root / ".scratch/implement-tickets").mkdir(parents=True)
            (root / ".scratch/implement-tickets/.gitignore").write_text("tracked\n")
            subprocess.run(["git", "add", "-f", ".scratch/implement-tickets/.gitignore"], cwd=root, check=True, env=env)

        for setup in (folder_link, scratch_link, ignore_link, tracked):
            with self.subTest(setup.__name__):
                code, kept, names, ignore = attempt(setup)
                self.assertNotEqual(code, 0)
                self.assertEqual((kept, names), ("keep\n", [".gitignore"]))
                if setup is tracked:
                    self.assertEqual(ignore, "tracked\n")
        code, _, _, ignore = attempt(lambda root, outside, env: None)
        self.assertEqual((code, ignore), (0, "*\n"))

    def test_a_review_refused_its_scratch_folder_is_not_posted(self):
        refused = {**review_with(FINDING, "b2"), "handoffPath": "", "scratchRefused": ".scratch is a symbolic link"}
        r = run([ticket(2)], overrides={"review #2": refused})
        self.assertEqual(labels(r, "post review"), [])
        notes = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["step"] == "review"]
        self.assertTrue(any("not safe to write in: .scratch is a symbolic link" in n for n in notes), notes)
        text = prompt(r, "review #2")
        self.assertIn('return why as "scratchRefused"', text)
        # The post agent, writing the findings itself, stops the same way.
        post = prompt(run([ticket(2)]), "post review #2")
        self.assertIn("If that command fails, write nothing under <root>/.scratch/ and post nothing", post)

    def test_the_review_is_read_only_except_for_its_findings_file(self):
        # PR #358 F2: "Keep the repository read-only" contradicted the findings file it must write.
        text = " ".join(prompt(run([ticket(2)]), "review #2").split())
        self.assertNotIn("Keep the repository read-only.", text)
        self.assertIn("Change nothing in the repository except the findings file under "
                      "`<root>/.scratch/implement-tickets/spec-1/`", text)

    def test_the_post_step_names_its_findings_file_by_the_runs_head(self):
        # PR #358 F4: the fallback path used the review agent's unchecked reviewedSha.
        review = {**review_with(FINDING, "../../../elsewhere"), "handoffPath": ""}
        post = prompt(run([ticket(2)], overrides={"review #2": review}), "post review #2")
        self.assertIn("`<root>/.scratch/implement-tickets/spec-1/review-2-b2.json`", post)
        self.assertNotIn("review-2-../", post)

    def test_no_implement_tickets_text_writes_to_the_git_directory_scratchpad_or_tmp(self):
        texts = [SCRIPT, SKILL_DIR / "SKILL.md", SKILL_DIR / "references" / "in-session.md",
                 SKILL_DIR / "tests" / "prompts.md"]
        for path in texts:
            text = " ".join(path.read_text().split())
            for banned in ("git-common-dir", "git common dir", "scratchpad", "/tmp", "mktemp",
                           "outside the repository", ".company-workflows"):
                self.assertNotIn(banned, text, f"{path.name}: {banned}")

    def test_implement_tickets_has_no_audit_and_fix_rounds_of_its_own(self):
        finding = {"id": "F1", "severity": "major", "location": "a.go:1", "claim": "c",
                   "evidence": "e", "source": "review"}
        r = run([ticket(2)], overrides={
            "review #2": {"reviewedSha": "b2", "skillsUsed": [], "findings": [finding], "limits": [],
                          "decisions": [], "deviations": []},
        })
        self.assertIsNone(r["error"])
        agents = [c["label"] for c in r["calls"] if not c.get("workflow")]
        self.assertFalse([l for l in agents if l.startswith(("audit", "fix"))], agents)
        source = SCRIPT.read_text()
        self.assertNotIn("company-skills:review-audit", source)
        self.assertNotIn("company-skills:review-fix`", source)

    def test_the_independent_review_is_posted_for_the_fix_loop_to_audit(self):
        finding = {"id": "F1", "severity": "major", "location": "a.go:1", "claim": "c",
                   "evidence": "e", "source": "review"}
        r = run([ticket(2)], overrides={
            "review #2": {"reviewedSha": "b2", "skillsUsed": [], "findings": [finding], "limits": [],
                          "decisions": [], "deviations": []},
        })
        order = [c["label"] for c in r["calls"]]
        self.assertLess(order.index("review #2"), order.index("post review #2"))
        self.assertLess(order.index("post review #2"), order.index("fix loop #2"))
        post = " ".join(prompt(r, "post review #2").split())
        self.assertIn("`company-skills:review-post`", post)
        self.assertIn('"F1"', post)
        self.assertIn("b2", post)

    def test_fix_loop_open_findings_and_deviations_reach_the_run_report(self):
        open_finding = {"id": "A1", "key": "k1", "severity": "major", "preExisting": False,
                        "location": "a.go:1", "claim": "still broken", "source": "review"}
        back = {**open_finding, "id": "A2", "key": "k2", "claim": "came back", "fixedInRound": 1}
        r = run([ticket(2)], overrides={"fix loop #2": {
            "stop": "round cap", "open": [open_finding], "cameBack": [back],
            "needsDecision": [{"id": "D1", "question": "which way?"}],
            "ledger": [{"step": "fix r1", "kind": "deviation", "text": "The fix agent pushed nothing."},
                       {"step": "audit r2", "kind": "decision", "text": "Treated X as minor."}],
        }})
        self.assertIsNone(r["error"])
        t = by_ticket(r)[2]
        self.assertEqual(t["status"], "open findings")
        self.assertEqual([f["id"] for f in t["openFindings"]], ["A1", "A2"])
        report = prompt(r, "run report")
        self.assertIn("still broken", report)
        self.assertIn("came back", report)
        self.assertIn("which way?", report)
        self.assertIn("The fix agent pushed nothing.", report)
        self.assertIn("https://example.test/report/2", report)
        ledger = [e for e in r["out"]["ledger"] if e["ticket"] == 2]
        self.assertIn({"ticket": 2, "step": "fix loop: fix r1", "kind": "deviation",
                       "text": "The fix agent pushed nothing."}, ledger)

    def test_a_came_back_finding_that_is_still_open_is_listed_once(self):
        # review-fix-loop puts a came-back finding that still keeps the run going in both open and
        # cameBack; the ticket and the run report list it once.
        f = {"id": "A1", "key": "k1", "severity": "major", "preExisting": False,
             "location": "a.go:1", "claim": "back again", "source": "review"}
        r = run([ticket(2)], overrides={"fix loop #2": {
            "stop": "fixed finding came back", "open": [f], "cameBack": [{**f, "fixedInRound": 1}],
        }})
        self.assertIsNone(r["error"])
        t = by_ticket(r)[2]
        self.assertEqual([x["id"] for x in t["openFindings"]], ["A1"])
        self.assertEqual(t["fixLoop"]["cameBack"], ["A1"])

    def test_the_post_agent_returns_the_login_it_posted_as(self):
        r = run([ticket(2)])
        post = " ".join(prompt(r, "post review #2").split())
        self.assertIn("login", post)

    def test_an_untrusted_independent_review_is_a_deviation(self):
        # The fix loop acts only on trusted feedback (ADR 0014). When the account the run posted its
        # independent review as is not trusted, those findings were never fixed, and the run says so.
        untrusted = {"id": "U1", "key": "k1", "severity": "major", "preExisting": False,
                     "location": "a.go:1", "claim": "c", "source": "review", "authors": ["run-bot"]}
        posted = {"posted": True, "url": "https://example.test/review/2", "login": "@Run-Bot",
                  "decisions": [], "deviations": []}
        r = run([ticket(2)], overrides={"post review #2": posted,
                                        "fix loop #2": {"untrusted": [untrusted]}})
        self.assertIsNone(r["error"])
        texts = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["kind"] == "deviation"]
        hits = [x for x in texts if "@run-bot" in x and "not acted on" in x]
        self.assertEqual(len(hits), 1, texts)
        self.assertIn("U1", hits[0])
        self.assertIn("not acted on", prompt(r, "run report"))

    def test_an_untrusted_finding_from_someone_else_is_no_such_deviation(self):
        other = {"id": "U1", "key": "k1", "severity": "major", "preExisting": False,
                 "location": "a.go:1", "claim": "c", "source": "review", "authors": ["stranger"]}
        posted = {"posted": True, "url": "https://example.test/review/2", "login": "run-bot",
                  "decisions": [], "deviations": []}
        r = run([ticket(2)], overrides={"post review #2": posted,
                                        "fix loop #2": {"untrusted": [other]}})
        texts = [e["text"] for e in r["out"]["ledger"] if e["kind"] == "deviation"]
        self.assertFalse([x for x in texts if "not acted on" in x], texts)

    def test_a_clean_fix_loop_leaves_the_ticket_clean_at_the_loops_head(self):
        r = run([ticket(2)])
        t = by_ticket(r)[2]
        self.assertEqual(t["status"], "clean")
        self.assertEqual(t["head"], "f2")
        self.assertEqual(t["openFindings"], [])

    def test_a_fix_loop_that_stops_early_is_not_clean(self):
        r = run([ticket(2)], overrides={"fix loop #2": {"stop": "audit failed", "rounds": []}})
        self.assertEqual(by_ticket(r)[2]["status"], "stopped: audit failed")
        r = run([ticket(2)], overrides={"fix loop #2": {"ci": "pending"}})
        self.assertEqual(by_ticket(r)[2]["status"], "ci pending")

    def test_a_fix_loop_that_throws_is_a_deviation_and_not_fixed(self):
        r = run([ticket(2)], overrides={"fix loop #2": None})
        self.assertIsNone(r["error"])
        self.assertEqual(by_ticket(r)[2]["status"], "not fixed")
        texts = [e["text"] for e in r["out"]["ledger"] if e["kind"] == "deviation"]
        self.assertTrue(any("fix loop" in t and "child workflow failed" in t for t in texts), texts)

    def test_the_fix_loop_counts_toward_the_four_agent_cap(self):
        r = run([ticket(n) for n in range(2, 12)])
        self.assertIsNone(r["error"])
        self.assertEqual(r["peak"], 4)
        self.assertEqual(len(self.loops(r)), 10)

    def test_a_run_without_the_fix_loop_path_stops_before_any_work(self):
        r = run([ticket(2)], fixLoop=None)
        self.assertIn("args.fixLoop", r["error"])
        self.assertEqual(r["calls"], [])
        r = run([ticket(2)], fixLoop=None, planOnly=True)
        self.assertIsNone(r["error"])


    # --- Review-fix ledger: implement-tickets audit (IT-F2 ... IT-F13) ---------------------------

    def test_a_chain_agent_that_throws_fails_only_its_own_ticket(self):
        # IT-F2: a directly awaited agent() throws after 6 stalls, 5 schema failures or a spent budget.
        # The tickets above it are not built, and do not fail with it.
        boom = {"__throw": "agent stalled on all 6 attempts"}
        r = run([ticket(2), ticket(3, [2]), ticket(4, [3]), ticket(5)], overrides={"build #2": boom})
        self.assertIsNone(r["error"])
        t = by_ticket(r)
        self.assertEqual(t[3]["status"], "not built")
        self.assertEqual(t[4]["status"], "not built")
        self.assertEqual(t[5]["status"], "clean")
        texts = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["kind"] == "deviation"]
        self.assertTrue(any("agent stalled on all 6 attempts" in x for x in texts), texts)

    def test_a_review_agent_that_throws_keeps_the_open_pr_in_the_result(self):
        # IT-F2: the PR is already open when the review agent throws; the result still names it and the
        # fix loop still works it, as when the review agent returns null.
        r = run([ticket(2)], overrides={"review #2": {"__throw": "schema failed 5 times"}})
        self.assertIsNone(r["error"])
        t = by_ticket(r)[2]
        self.assertEqual(t.get("pr"), "https://example.test/pr/2", t)
        self.assertEqual(t.get("branch"), "feat/2", t)
        self.assertIn("fix loop #2", [c["label"] for c in self.loops(r)])

    def test_a_wait_agent_that_throws_is_retried_like_one_that_returns_nothing(self):
        # IT-F2: `if (!got) continue` never sees a throw.
        r = run([ticket(2)], overrides={"wait #2.1": {"__throw": "agent stalled on all 6 attempts"}})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "wait"), ["wait #2.1", "wait #2.2"])
        self.assertEqual(by_ticket(r)[2]["status"], "clean")

    def test_rerun_side_effect_agents_look_for_their_earlier_output(self):
        # IT-F4: after a stall restart or a resume, an agent reruns from its prompt. The build agent must
        # not start a second branch for the ticket, and the post agent must not post a second review.
        r = run([ticket(2)])
        build = " ".join(prompt(r, "build #2").split())
        self.assertRegex(build, r"(?i)already (exists|on origin)")
        post = " ".join(prompt(r, "post review #2").split())
        self.assertRegex(post, r"(?i)already posted")

    def test_an_open_pr_from_another_repository_is_not_continued(self):
        # IT-F5: a fork PR that mentions the ticket is not this run's to build on and push to.
        for pr_ in ({"number": 9, "url": "u", "branch": "fork-branch", "merged": False, "headRepo": "stranger/r"},
                    {"number": 9, "url": "u", "branch": "fork-branch", "merged": False}):
            with self.subTest(pr=pr_):
                r = run([ticket(2, open_pr=pr_)])
                self.assertIsNone(r["error"])
                self.assertNotIn("fork-branch", prompt(r, "build #2"))
                self.assertNotIn("PR #9 is already open", prompt(r, "pr #2"))
        r = run([ticket(2, open_pr={"number": 9, "url": "u", "branch": "feat/2-x", "merged": False, "headRepo": "o/r"})])
        self.assertIn("feat/2-x", prompt(r, "build #2"))

    def test_a_build_that_did_not_push_opens_no_pr(self):
        # IT-F6: a build that could not push (a refused or prompted push) can still say done. With no pushed
        # head, no PR agent runs, and the ledger says the push did not happen, not that the PR agent failed.
        build = {"status": "done", "branch": "feat/2", "base": "main", "criteria": [], "checks": [],
                 "decisions": [], "deviations": []}
        r = run([ticket(2)], overrides={"build #2": build})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "pr"), [])
        texts = [e["text"] for e in r["out"]["ledger"] if e["ticket"] == 2 and e["kind"] == "deviation"]
        self.assertTrue(any("push" in x.lower() for x in texts), texts)

    def test_the_sync_agent_checks_worktrees_even_when_head_is_detached(self):
        r = run([ticket(2), ticket(3, [2])])
        text = " ".join(prompt(r, "sync stack").split())
        self.assertIn("rebase or bisect", text)
        self.assertIn("another person's worktree", text)
        self.assertIn("whose worker returned", text)

    def test_a_stack_rebase_moves_the_tickets_head_and_it_is_no_longer_clean(self):
        # IT-F8: the Stack phase pushes a rebased commit after the fix loop ended; nothing reviewed it and CI on
        # it is unknown.
        sync = {"rebases": [{"branch": "feat/3", "onto": "feat/2", "result": "rebased", "headSha": "m3"}],
                "decisions": [], "deviations": []}
        r = run([ticket(2), ticket(3, [2])], overrides={"sync stack": sync})
        self.assertIsNone(r["error"])
        t = by_ticket(r)
        self.assertEqual(t[3]["head"], "m3")
        self.assertNotEqual(t[3]["status"], "clean")
        self.assertEqual(t[2]["status"], "clean")
        self.assertEqual(t[2]["head"], "f2")

    # --- Continuing an open PR fetches its branch first (#312) ------------------------------------

    def fetch_line(self, r, label):
        return next(line for line in prompt(r, label).splitlines() if "git fetch origin" in line)

    def test_the_build_fetches_the_open_prs_branch_before_continuing_it(self):
        open_pr = {"number": 9, "url": "u", "branch": "feat/2-old", "merged": False, "headRepo": "o/r"}
        r = run([ticket(2, open_pr=open_pr)])
        self.assertIsNone(r["error"])
        self.assertIn("`git fetch origin +refs/heads/main:refs/remotes/origin/main "
                      "+refs/heads/feat/2-old:refs/remotes/origin/feat/2-old`", self.fetch_line(r, "build #2"))
        build = " ".join(prompt(r, "build #2").split())
        self.assertIn("check out the existing PR branch `feat/2-old` from `origin/feat/2-old`", build)
        self.assertNotIn("git switch -C", build)
        self.assertIn("git merge --ff-only origin/feat/2-old", build)
        self.assertIn("git merge-base --is-ancestor HEAD origin/feat/2-old", build)

    def test_the_build_fetch_is_unchanged_without_an_open_pr(self):
        r = run([ticket(2), ticket(3, [2])])
        self.assertIn("`git fetch origin feat/1-spec`,", self.fetch_line(r, "build #2"))
        self.assertIn("`git fetch origin feat/2`,", self.fetch_line(r, "build #3"))
        # A merged PR or a fork's PR is not continued, so its branch is not fetched.
        for pr in ({"number": 9, "url": "u", "branch": "feat/2-old", "merged": True, "headRepo": "o/r"},
                   {"number": 9, "url": "u", "branch": "feat/2-old", "merged": False, "headRepo": "x/r"}):
            r = run([ticket(2, open_pr=pr)])
            self.assertNotIn("feat/2-old", self.fetch_line(r, "build #2"))

    def test_bad_argument_types_stop_before_any_work_with_a_clear_error(self):
        # IT-F10: a direct caller's string tickets or relative fixLoop.
        for extra, name in (({"tickets": "57,58"}, "args.tickets"), ({"tickets": [57, "x"]}, "args.tickets"),
                            ({"fixLoop": "review-fix-loop.js"}, "args.fixLoop")):
            with self.subTest(extra=extra):
                r = run([ticket(2)], **extra)
                self.assertIn(name, r["error"] or "")
                self.assertEqual(r["calls"], [])

    def test_the_plan_reads_github_over_rest(self):
        # IT-F12: cloud sessions retired the GitHub MCP tools and refuse GraphQL, so `gh issue` fails.
        text = " ".join(prompt(run([ticket(2)]), "plan").split())
        self.assertIn("gh api", text)
        self.assertIn("dependencies/blocked_by", text)
        self.assertIn("sub_issues", text)

    def test_a_repo_that_is_not_the_working_directorys_stops_before_building(self):
        # IT-F13: builds fetch and push to origin of the session's checkout, PRs open on args.repo.
        r = run([ticket(2)], repo="x/y", plan_extra={"repo": "x/y", "workingRepo": "o/r"})
        self.assertEqual(labels(r, "build"), [])
        self.assertIn("x/y", r["error"] or "")
        self.assertIn("o/r", r["error"] or "")
        r = run([ticket(2)], plan_extra={"workingRepo": "o/r"})
        self.assertIsNone(r["error"])
        self.assertEqual(labels(r, "build"), ["build #2"])


class ImplementTicketsSkillTest(unittest.TestCase):
    SKILL = SKILL_DIR / "SKILL.md"

    def test_claude_can_select_the_skill_for_approved_tickets(self):
        text = self.SKILL.read_text()
        front = text.split("---")[1]
        self.assertIn("name: implement-tickets", front)
        self.assertNotIn("disable-model-invocation: true", front)
        self.assertIn("Use when asked to implement the approved tickets", front)

    def test_skill_passes_the_agents_setting_as_a_number(self):
        text = self.SKILL.read_text()
        hint = next(line for line in text.split("---")[1].splitlines() if line.startswith("argument-hint:"))
        self.assertIn("[agents <n>]", hint)
        body = " ".join(text.split("---", 2)[2].split())
        self.assertIn("`agents <n>` sets `agents` as a number", body)
        self.assertIn("default of 4", body)
        self.assertIn("runtime's own cap still applies", body)
        self.assertIn("When nothing follows `agents`, or another setting's keyword does, pass `\"\"`", body)

    def test_skill_says_what_a_resume_does(self):
        body = " ".join(self.SKILL.read_text().split("---", 2)[2].split())
        self.assertIn("A resume reruns most of the run", body)
        self.assertIn("a fresh run with `base <branch>` picks up the open pull requests", body)

    def test_skill_resolves_the_script_from_its_own_directory(self):
        text = self.SKILL.read_text()
        self.assertIn("${CLAUDE_SKILL_DIR}/workflows/implement-tickets.js", text)
        self.assertNotIn("git rev-parse", text)
        self.assertNotIn(".claude/workflows", text)
        self.assertTrue(SCRIPT.is_file())

    def test_skill_passes_the_fix_loop_script_from_the_installed_plugin(self):
        # The Fix phase runs review-fix-loop as a nested workflow; the script cannot read the filesystem,
        # so the skill resolves the sibling skill's script and passes its absolute path as fixLoop.
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("`fixLoop`", text)
        self.assertIn("${CLAUDE_SKILL_DIR}/../review-fix-loop/workflows/review-fix-loop.js", text)
        self.assertTrue((SKILL_DIR.parent / "review-fix-loop" / "workflows" / "review-fix-loop.js").is_file())
        self.assertIn("`rounds <n>` sets `maxFixRounds`", text)
        self.assertIn("default of 3", text[text.index("`rounds <n>` sets `maxFixRounds`"):])

    def test_stops_without_a_spec_or_tickets(self):
        # With nobody present, a question is never answered: the missing input is a stop (ADR 0013).
        text = " ".join(self.SKILL.read_text().split())
        self.assertIn("With no spec and no tickets, stop and say the run needs the spec issue number", text)
        self.assertNotIn("ask for the spec issue number", text)

    def test_codex_allows_implicit_selection(self):
        metadata = SKILL_DIR / "agents" / "openai.yaml"
        if metadata.exists():
            import yaml
            policy = yaml.safe_load(metadata.read_text()).get("policy", {})
            self.assertTrue(policy.get("allow_implicit_invocation", True))


class ImplementTicketsInSessionTest(unittest.TestCase):
    """Without the Workflow tool, the session runs the same phases (#323)."""

    SKILL = SKILL_DIR / "SKILL.md"
    REF = SKILL_DIR / "references" / "in-session.md"

    def flat(self, path):
        return " ".join(path.read_text().split())

    def test_skill_runs_in_session_without_the_workflow_tool(self):
        body = self.flat(self.SKILL)
        self.assertIn("Without the Workflow tool", body)
        self.assertIn("[references/in-session.md](references/in-session.md)", body)
        self.assertNotIn("workflows need Claude Code", body)
        self.assertIn("When the model selects this skill from a request", body)

    def test_in_session_settings_match_the_typed_command(self):
        hint = next(line for line in self.SKILL.read_text().splitlines() if line.startswith("argument-hint:"))
        command_settings = {"spec", *(group.split()[0] for group in re.findall(r"\[([^]]+)\]", hint))}
        settings = self.REF.read_text().split("## Settings", 1)[1].split("## ", 1)[0]
        listed = re.findall(r"`([^`]+)`", settings.split("There is no", 1)[0])
        self.assertEqual({name.split()[0] for name in listed}, command_settings)

    @unittest.skipUnless(NODE or os.environ.get("CI"), "node is not installed")
    def test_in_session_limits_match_the_default_workflow_run(self):
        ref = self.flat(self.REF)
        limits = re.search(r"up to (\d+) waits of (\d+) minutes", ref)
        self.assertIsNotNone(limits, "the CI step must give the wait count and duration")
        wait_count, minutes = map(int, limits.groups())
        pending = {"headSha": "b2", "ci": "pending", "failingChecks": [], "deviations": []}
        result = run([ticket(n) for n in range(2, 12)],
                     overrides={f"wait #2.{n}": pending for n in range(1, wait_count + 2)})
        self.assertIsNone(result["error"])
        self.assertIn(f"up to `agents` at once ({result['peak']} by default)", ref)
        self.assertEqual(len(labels(result, "wait #2.")), wait_count)
        self.assertIn(f"Wait up to {minutes} minutes", prompt(result, "wait #2.1"))
        self.assertEqual(result["loopsPeak"], 1)
        self.assertIn("Run one fix loop at a time", ref)

    def test_in_session_path_keeps_the_workflow_output(self):
        ref = self.flat(self.REF)
        for phrase in ("Feature PR", "company-skills:review-post", "company-skills:review-fix-loop",
                       "company-skills:run-report", "one atomic leased push", "Request no review"):
            self.assertIn(phrase, ref)

    def test_the_progress_file_is_written_only_after_contributings_command(self):
        # PR #358 F5: mkdir -p and printf followed a committed .scratch symlink.
        ref = self.flat(self.REF)
        contributing = (ROOT / "CONTRIBUTING.md").read_text()
        rule = contributing.split("## Where a skill writes its files", 1)[1].split("```sh\n", 1)[1].split("\n```", 1)[0]
        self.assertIn(rule.replace("<skill>", "implement-tickets"), ref)
        self.assertIn("If the command fails, write nothing in `.scratch/`, stop", ref)
        self.assertNotIn('mkdir -p "<root>', ref)

    def test_the_notes_folder_is_kept_and_emptied_by_a_later_exploration(self):
        # PR #358 F3: nothing said whether notes/ stays or what a rerun does with old notes.
        for text in (self.flat(self.REF), self.flat(SKILL_DIR / "SKILL.md")):
            self.assertIn("notes/", text)
            self.assertIn("keeps the notes", text)
            self.assertIn("empties `notes/` first", text)

    def test_frontier_comes_from_the_progress_file(self):
        ref = self.flat(self.REF)
        self.assertIn("never from GitHub's blocked-by counts", ref)
        self.assertIn("`<root>/.scratch/implement-tickets/spec-<number>/progress.json`", ref)
        self.assertIn("It never outranks GitHub", ref)

    def test_resume_selects_the_verified_member_base_before_the_blocker_base(self):
        ref = self.flat(self.REF)
        self.assertIn("Choose the base for both Build and PR", ref)
        self.assertLess(ref.index("existingMemberFor(t)"), ref.index("baseFor(t, blockerPrs).base"))

    def test_resume_ties_evidence_to_the_current_head(self):
        ref = self.flat(self.REF)
        self.assertIn("counts only when its recorded head is the PR's head now", ref)
        self.assertIn("continued, never rebuilt or opened again", ref)

    def test_resume_recovers_an_unposted_review_with_missing_findings(self):
        ref = self.flat(self.REF)
        self.assertIn("record the reviewed head and the absolute findings file path together", ref)
        self.assertIn("check GitHub for this run's posted review of the current head first", ref)
        self.assertIn("If the file is missing or unreadable, repeat Review on the current head", ref)

    def test_no_subagents_runs_in_line_order_and_says_the_review_is_not_independent(self):
        ref = self.flat(self.REF)
        self.assertIn("one ticket at a time in line order", ref)
        self.assertIn("The review is then not independent", ref)


class ImplementTicketsReadmeTest(unittest.TestCase):
    def test_readme_dependency_list_matches_the_script(self):
        text = (ROOT / "README.md").read_text()
        start = text.index("`implement-tickets` runs a Claude Code workflow script")
        section = " ".join(text[start:text.index("`run-report` publishes", start)].split())
        # Neither dependency is required: each has a fallback the script names.
        self.assertIn("`mattpocock-skills`", section)
        self.assertIn("follow its steps themselves", section)
        self.assertNotIn("routine", section)
        self.assertNotIn(".github/workflows/claude-review.yml", section)
        self.assertNotIn("45 minutes", section)


if __name__ == "__main__":
    unittest.main()
