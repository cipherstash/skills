"""Run wait_ci.py against a fake gh whose checks change at set times after its first call."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "wait_ci.py"
URL = "https://github.com/org/repo/pull/7"
HEAD = "a" * 40
OTHER = "b" * 40

FAKE_GH = textwrap.dedent('''\
    #!{python}
    """Serve the stage of the scenario whose `after` has passed since the first call."""
    import json, os, sys, time
    from pathlib import Path

    state = Path(os.environ["FAKE_GH_DIR"])
    scenario = json.loads((state / "scenario.json").read_text())
    start_file = state / "start"
    if not start_file.exists():
        start_file.write_text(repr(time.time()))
    elapsed = time.time() - float(start_file.read_text())
    with open(state / "calls", "a") as calls:
        calls.write(json.dumps(sys.argv[1:]) + "\\n")
    (state / "pid").write_text(str(os.getpid()))
    time.sleep(scenario.get("delay", 0))
    count_file = state / "count"
    count = int(count_file.read_text()) + 1 if count_file.exists() else 1
    count_file.write_text(str(count))
    if count <= scenario.get("errors", 0):
        sys.stderr.write("HTTP 502: Bad Gateway\\n")
        sys.exit(1)
    stage = [s for s in scenario["stages"] if s["after"] <= elapsed][-1]
    path = next(arg for arg in sys.argv[1:] if arg.startswith("repos/"))
    if "/check-runs" in path:
        out = [{{"total_count": len(stage.get("runs", [])), "check_runs": stage.get("runs", [])}}]
    elif "/check-suites" in path:
        out = [{{"total_count": len(stage.get("suites", [])), "check_suites": stage.get("suites", [])}}]
    elif "/statuses" in path:
        out = [stage.get("statuses", [])]
    else:
        out = {{"head": {{"sha": stage.get("head", "{head}")}}}}
    print(json.dumps(out))
''').format(python=sys.executable, head=HEAD)


def run(name, status="completed", conclusion="success", id=1, suite=1):
    return {"id": id, "name": name, "status": status, "conclusion": None if status != "completed" else conclusion,
            "check_suite": {"id": suite}}


def status(context, state, id=1):
    return {"id": id, "context": context, "state": state}


def suite(id, status="completed", runs=1, app="github-actions"):
    return {"id": id, "status": status, "latest_check_runs_count": runs, "app": {"slug": app}}


def deadline(seconds):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


class WaitCI(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "gh").write_text(FAKE_GH)
        (self.dir / "gh").chmod(0o755)
        self.env = {**os.environ, "PATH": f"{self.dir}{os.pathsep}{os.environ['PATH']}", "FAKE_GH_DIR": str(self.dir)}

    def scenario(self, stages, delay=0, errors=0):
        (self.dir / "scenario.json").write_text(json.dumps({"stages": stages, "delay": delay, "errors": errors}))

    def wait(self, *args, seconds=5, interval="0.2"):
        started = time.monotonic()
        result = subprocess.run(
            [sys.executable, str(SCRIPT), URL, "--head", HEAD, "--interval", interval, *args,
             *([] if "--once" in args else ["--deadline", deadline(seconds)])],
            env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout), time.monotonic() - started

    def assertNoChild(self):
        pid = int((self.dir / "pid").read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_returns_within_one_interval_of_the_last_check_finishing(self):
        self.scenario([
            {"after": 0, "runs": [run("lint"), run("test", status="in_progress", id=2)]},
            {"after": 1.0, "runs": [run("lint"), run("test", id=2)]},
        ])
        result, took = self.wait(seconds=10, interval="0.5")
        self.assertEqual(result["result"], "passed")
        self.assertFalse(result["deadlineReached"])
        self.assertGreaterEqual(took, 1.0)
        # Process start and the fake gh's own start-up add a little to one interval.
        self.assertLess(took, 1.0 + 0.5 + 1.0)
        self.assertEqual({c["name"]: c["state"] for c in result["checks"]}, {"lint": "passed", "test": "passed"})
        self.assertGreaterEqual(result["waitedSeconds"], 1.0)

    def test_passing_checks_and_statuses_return_on_the_first_poll(self):
        self.scenario([{"after": 0, "runs": [run("lint"), run("docs", conclusion="skipped", id=2)],
                        "statuses": [status("ci/external", "success")]}])
        result, took = self.wait()
        self.assertEqual(result["result"], "passed")
        self.assertEqual(result["polls"], 1)
        self.assertEqual(len(result["checks"]), 3)

    def test_a_failure_returns_at_once_while_other_checks_run(self):
        self.scenario([{"after": 0, "runs": [run("lint", conclusion="failure"),
                                             run("test", status="queued", id=2)]}])
        result, took = self.wait(seconds=10)
        self.assertEqual(result["result"], "failed")
        self.assertEqual(result["failed"], ["lint"])
        self.assertEqual(result["pending"], ["test"])
        self.assertLess(took, 5)

    def test_a_failing_status_returns_at_once(self):
        self.scenario([{"after": 0, "runs": [run("lint")],
                        "statuses": [status("ci/external", "error", id=2), status("ci/external", "pending", id=1)]}])
        result, _ = self.wait()
        self.assertEqual(result["result"], "failed")
        self.assertEqual(result["failed"], ["ci/external"])

    def test_a_cancelled_check_returns_as_failed(self):
        self.scenario([{"after": 0, "runs": [run("test", conclusion="cancelled")]}])
        result, _ = self.wait()
        self.assertEqual(result["result"], "failed")
        self.assertEqual(result["checks"][0]["conclusion"], "cancelled")

    def test_a_rerun_replaces_the_cancelled_attempt_in_the_same_suite(self):
        self.scenario([{"after": 0, "runs": [run("test", conclusion="cancelled", id=1),
                                             run("test", status="in_progress", id=5)]},
                       {"after": 0.5, "runs": [run("test", conclusion="cancelled", id=1), run("test", id=5)]}])
        result, _ = self.wait()
        self.assertEqual(result["result"], "passed")
        self.assertEqual(len(result["checks"]), 1)

    def test_pending_at_the_deadline_ends_at_the_deadline(self):
        self.scenario([{"after": 0, "runs": [run("lint"), run("test", status="in_progress", id=2)]}])
        result, took = self.wait(seconds=1.5)
        self.assertEqual(result["result"], "deadline")
        self.assertTrue(result["deadlineReached"])
        self.assertEqual(result["pending"], ["test"])
        self.assertLess(took, 1.5 + 1.0)

    def test_a_named_check_that_never_appears_is_missing_at_the_deadline(self):
        self.scenario([{"after": 0, "runs": [run("lint")]}])
        result, _ = self.wait("--check", "lint", "--check", "test", seconds=1.5)
        self.assertEqual(result["result"], "deadline")
        self.assertEqual(result["missing"], ["test"])
        self.assertEqual(result["pending"], [])

    def test_named_checks_limit_what_the_wait_waits_for(self):
        self.scenario([{"after": 0, "runs": [run("lint"), run("deploy-preview", status="queued", id=2)]}])
        result, _ = self.wait("--check", "lint")
        self.assertEqual(result["result"], "passed")
        self.assertEqual([c["name"] for c in result["checks"]], ["lint"])

    def test_no_checks_yet_keeps_waiting(self):
        self.scenario([{"after": 0, "runs": []}, {"after": 0.6, "runs": [run("lint")]}])
        result, _ = self.wait()
        self.assertEqual(result["result"], "passed")
        self.assertGreater(result["polls"], 1)

    def test_a_head_that_moves_during_the_wait_stops_it(self):
        self.scenario([{"after": 0, "runs": [run("test", status="in_progress")]},
                       {"after": 0.5, "head": OTHER, "runs": [run("test", status="in_progress")]}])
        result, took = self.wait(seconds=10)
        self.assertEqual(result["result"], "head moved")
        self.assertEqual(result["currentHead"], OTHER)
        self.assertLess(took, 5)

    def test_once_reads_one_snapshot_and_reports_what_is_pending(self):
        self.scenario([{"after": 0, "runs": [run("lint"), run("test", status="queued", id=2)]}])
        result, _ = self.wait("--once", "--check", "lint", "--check", "test", "--check", "e2e")
        self.assertEqual(result["result"], "pending")
        self.assertEqual(result["pending"], ["test"])
        self.assertEqual(result["missing"], ["e2e"])
        self.assertEqual(result["polls"], 1)
        calls = (self.dir / "calls").read_text().splitlines()
        self.assertEqual(len(calls), 3)

    def test_a_host_limit_ends_the_wait_before_the_deadline(self):
        self.scenario([{"after": 0, "runs": [run("test", status="in_progress")]}])
        result, took = self.wait("--limit", "1", seconds=60)
        self.assertEqual(result["result"], "limit")
        self.assertFalse(result["deadlineReached"])
        self.assertLess(took, 3)

    def test_a_slow_read_never_outlives_the_deadline_or_leaves_gh_running(self):
        self.scenario([{"after": 0, "runs": [run("test")]}], delay=30)
        result, took = self.wait(seconds=1.5)
        self.assertEqual(result["result"], "deadline")
        self.assertLess(took, 1.5 + 1.5)
        time.sleep(0.2)
        self.assertNoChild()

    def test_an_interrupt_stops_the_wait_and_its_gh_call(self):
        for sig in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(sig=sig):
                (self.dir / "pid").unlink(missing_ok=True)
                self.scenario([{"after": 0, "runs": [run("test")]}], delay=30)
                proc = subprocess.Popen(
                    [sys.executable, str(SCRIPT), URL, "--head", HEAD, "--deadline", deadline(60)],
                    env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for _ in range(100):
                    if (self.dir / "pid").exists():
                        break
                    time.sleep(0.05)
                proc.send_signal(sig)
                out, _ = proc.communicate(timeout=10)
                self.assertNotEqual(proc.returncode, 0)
                self.assertEqual(json.loads(out)["result"], "interrupted")
                time.sleep(0.2)
                self.assertNoChild()

    def test_a_deadline_beyond_fifteen_minutes_is_refused(self):
        self.scenario([{"after": 0, "runs": []}])
        result = subprocess.run([sys.executable, str(SCRIPT), URL, "--head", HEAD, "--deadline", deadline(16 * 60)],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("15 minutes", result.stderr)
        self.assertFalse((self.dir / "calls").exists())

    def test_bad_arguments_are_refused_before_any_read(self):
        self.scenario([{"after": 0, "runs": []}])
        for args in (["7", "--head", HEAD, "--once"], [URL, "--head", "abc", "--once"], [URL, "--head", HEAD]):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(SCRIPT), *args], env=self.env,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
        self.assertFalse((self.dir / "calls").exists())

    def test_an_unfinished_check_suite_holds_the_wait_for_checks_not_created_yet(self):
        self.scenario([
            {"after": 0, "runs": [run("build")], "suites": [suite(1, status="in_progress")]},
            {"after": 1.0, "runs": [run("build"), run("test", id=2)], "suites": [suite(1)]},
        ])
        result, took = self.wait(seconds=10, interval="0.3")
        self.assertEqual(result["result"], "passed")
        self.assertGreaterEqual(took, 1.0)
        self.assertEqual([c["name"] for c in result["checks"]], ["build", "test"])

    def test_an_empty_suite_from_another_app_is_not_waited_for(self):
        # Apps such as claude or linear-code leave a queued suite with no runs on every commit, and never finish it.
        self.scenario([{"after": 0, "runs": [run("lint")],
                        "suites": [suite(1), suite(2, status="queued", runs=0, app="claude")]}])
        result, _ = self.wait()
        self.assertEqual(result["result"], "passed")
        self.assertEqual(result["polls"], 1)

    def test_a_queued_actions_workflow_with_no_runs_yet_holds_the_wait(self):
        # A workflow waiting on a concurrency group or an approval has a GitHub Actions suite but no runs yet.
        self.scenario([
            {"after": 0, "runs": [run("lint")], "suites": [suite(1), suite(2, status="queued", runs=0)]},
            {"after": 1.0, "runs": [run("lint"), run("test", id=2, suite=2)], "suites": [suite(1), suite(2)]},
        ])
        result, took = self.wait(seconds=10, interval="0.3")
        self.assertEqual(result["result"], "passed")
        self.assertGreaterEqual(took, 1.0)
        self.assertEqual([c["name"] for c in result["checks"]], ["lint", "test"])

    def test_a_queued_actions_workflow_that_never_starts_is_pending_at_the_deadline(self):
        self.scenario([{"after": 0, "runs": [run("lint")], "suites": [suite(1), suite(2, status="queued", runs=0)]}])
        result, _ = self.wait(seconds=1.5)
        self.assertEqual(result["result"], "deadline")
        self.assertEqual(result["pending"], ["github-actions #2"])

    def test_an_ignored_failure_does_not_end_the_wait(self):
        self.scenario([{"after": 0, "runs": [run("preview", conclusion="failure"), run("test", status="queued", id=2)]},
                       {"after": 0.6, "runs": [run("preview", conclusion="failure"), run("test", id=2)]}])
        result, _ = self.wait("--ignore", "preview", seconds=10)
        self.assertEqual(result["result"], "passed")
        self.assertEqual([c["name"] for c in result["checks"]], ["test"])

    def test_a_rerun_not_visible_yet_counts_as_pending(self):
        self.scenario([{"after": 0, "runs": [run("test", conclusion="failure", id=3)]},
                       {"after": 0.6, "runs": [run("test", conclusion="failure", id=3),
                                               run("test", status="queued", id=7)]},
                       {"after": 1.0, "runs": [run("test", conclusion="failure", id=3), run("test", id=7)]}])
        result, took = self.wait("--rerun", "3", seconds=10)
        self.assertEqual(result["result"], "passed")
        self.assertGreaterEqual(took, 1.0)

    def test_a_deadline_already_passed_is_refused_before_any_read(self):
        self.scenario([{"after": 0, "runs": [run("lint")]}])
        result = subprocess.run([sys.executable, str(SCRIPT), URL, "--head", HEAD, "--deadline", deadline(-5)],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--once", result.stderr)
        self.assertFalse((self.dir / "calls").exists())

    def test_temporary_read_errors_are_missed_polls_until_the_deadline(self):
        self.scenario([{"after": 0, "runs": [run("lint")]}], errors=3)
        result, _ = self.wait(seconds=10)
        self.assertEqual(result["result"], "passed")

    def test_a_check_named_twice_is_missing_once(self):
        self.scenario([{"after": 0, "runs": [run("lint")]}])
        result, _ = self.wait("--once", "--check", "e2e", "--check", "e2e")
        self.assertEqual(result["missing"], ["e2e"])

    def test_it_runs_where_the_platform_has_no_sighup(self):
        self.scenario([{"after": 0, "runs": [run("lint")]}])
        code = ("import runpy, signal, sys; del signal.SIGHUP; sys.argv = sys.argv[1:]; "
                "runpy.run_path(sys.argv[0], run_name='__main__')")
        result = subprocess.run([sys.executable, "-c", code, str(SCRIPT), URL, "--head", HEAD, "--once"],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["result"], "passed")

    def test_reads_name_the_host_and_use_rest(self):
        self.scenario([{"after": 0, "runs": [run("lint")]}])
        self.wait("--once")
        for line in (self.dir / "calls").read_text().splitlines():
            args = json.loads(line)
            self.assertEqual(args[:3], ["api", "--method", "GET"])
            self.assertIn("--hostname", args)
            self.assertEqual(args[args.index("--hostname") + 1], "github.com")


if __name__ == "__main__":
    unittest.main()
