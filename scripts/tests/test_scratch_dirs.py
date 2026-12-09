"""Tests that run-report, vanta-remediate and vanta-triage follow the .scratch/ rule or say why not (ticket #352).

CONTRIBUTING.md's "Where a skill writes its files" says a skill writes its temporary and handoff files under
`.scratch/<skill>/`, writes `*` to that folder's `.gitignore`, says what it removes and keeps at the end of a run, and
says where and why when it keeps a file anywhere else. A fresh run must never read an earlier run's files.
"""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins/company-skills/skills"


def flat(text):
    """Join a Markdown text's lines, so a phrase that wraps still matches."""
    return re.sub(r"\s+", " ", text)


def read(skill, name="SKILL.md"):
    return flat((SKILLS / skill / name).read_text(encoding="utf-8"))


def guard_command(skill):
    """CONTRIBUTING.md's command for a skill's folder, with <skill> filled in and <run> left for the run's name."""
    return (
        f"test ! -L .scratch && test ! -L .scratch/{skill} && test ! -L .scratch/{skill}/.gitignore && "
        f"test -z \"$(git ls-files -- .scratch/{skill})\" && mkdir -p .scratch/{skill}/<run> && "
        f"printf '*\\n' > .scratch/{skill}/.gitignore"
    )


class GuardCommandMatchesContributingTest(unittest.TestCase):
    def test_the_command_the_skills_run_is_contributings(self):
        contributing = flat((REPO / "CONTRIBUTING.md").read_text(encoding="utf-8"))
        self.assertIn(guard_command("<skill>"), contributing)


class VantaTriageScratchTest(unittest.TestCase):
    def setUp(self):
        self.text = read("vanta-triage")
        self.prompts = read("vanta-triage", "tests/prompts.md")

    def test_writes_under_its_own_scratch_folder_with_a_fresh_folder_per_run(self):
        self.assertIn("`.scratch/vanta-triage/<run>/`", self.text)
        self.assertNotIn("Work in a scratch directory.", self.text)
        self.assertIn("never reuse", self.text)

    def test_names_the_run_folder_for_the_run_not_a_bare_uuid(self):
        self.assertNotIn("uuid", self.text)
        self.assertIn("`<YYYYMMDD-HHMMSS>-<mode>-<short id>`", self.text)

    def test_runs_contributings_command_before_writing_and_stops_when_it_fails(self):
        self.assertIn(guard_command("vanta-triage"), self.text)
        self.assertIn("When the command fails, the run writes nothing in `.scratch/`, stops", self.text)
        self.assertNotIn("Whenever the run creates", self.text)

    def test_says_what_a_later_run_does_with_files_left_there(self):
        self.assertIn("A later run never reads or changes them", self.text)

    def test_behaviour_case_writes_the_gitignore_on_every_run(self):
        self.assertNotIn("whenever it creates that folder", self.prompts)
        self.assertIn("on every run", self.prompts)

    def test_says_what_it_removes_and_keeps(self):
        self.assertIn("The run removes none of its files when it ends.", self.text)

    def test_has_a_behaviour_case_for_an_earlier_runs_folder(self):
        self.assertIn("`.scratch/vanta-triage/`", self.prompts)
        self.assertIn("an earlier run's", self.prompts)


class VantaRemediateScratchTest(unittest.TestCase):
    def setUp(self):
        self.text = read("vanta-remediate")
        self.prompts = read("vanta-remediate", "tests/prompts.md")

    def test_writes_under_its_own_scratch_folder_with_a_fresh_folder_per_run(self):
        self.assertIn("`.scratch/vanta-remediate/<run>/`", self.text)
        self.assertIn("never reuse", self.text)

    def test_names_the_run_folder_for_the_run_not_a_bare_uuid(self):
        self.assertNotIn("uuid", self.text)
        self.assertIn("`<YYYYMMDD-HHMMSS>-<work>-<short id>`", self.text)

    def test_runs_contributings_command_before_writing_and_stops_when_it_fails(self):
        self.assertIn(guard_command("vanta-remediate"), self.text)
        self.assertIn("When the command fails, the run writes nothing in `.scratch/`, stops", self.text)
        self.assertNotIn("Whenever the run creates", self.text)

    def test_says_what_a_later_run_does_with_files_left_there(self):
        self.assertIn("A later run never reads or changes them", self.text)

    def test_names_each_issues_files_for_the_issue(self):
        containers = read("vanta-remediate", "references/containers.md")
        for fixed in ("<scratch>/pr-body.md", "<scratch>/prs.json", "<scratch>/determinations.json"):
            self.assertNotIn(fixed, self.text + containers)
        self.assertIn("<scratch>/<id>-prs.json", self.text)
        self.assertIn("<scratch>/<id>-pr-body.md", self.text)
        self.assertIn("<scratch>/<id>-determinations.json", containers)

    def test_an_apply_run_removes_its_clones_but_spares_ones_still_needed(self):
        self.assertIn("At the end of an apply run, remove each clone in `<clones>`", self.text)
        self.assertIn("git -C <clone> worktree list --porcelain", self.text)
        self.assertIn("git -C <clone> log --branches --not --remotes", self.text)
        self.assertIn("The one exception is a clone in `<clones>` that the end of an apply run removes", self.text)

    def test_behaviour_case_writes_the_gitignore_on_every_run(self):
        self.assertNotIn("whenever it creates that folder", self.prompts)
        self.assertIn("on every run", self.prompts)
        self.assertIn("removes each clone", self.prompts)

    def test_clones_stay_outside_the_working_tree_and_it_says_why(self):
        # A clone nested in another repository's working tree can resolve against the outer repository's workspace
        # (Cargo, pnpm, npm and Go workspaces search parent directories), so scratch clones stay outside it.
        self.assertIn("`<clones>`", self.text)
        self.assertIn("parent directories", self.text)

    def test_says_what_it_removes_and_keeps(self):
        self.assertIn("When the run ends, it removes nothing else", self.text)

    def test_has_a_behaviour_case_for_an_earlier_runs_folder(self):
        self.assertIn("`.scratch/vanta-remediate/`", self.prompts)
        self.assertIn("an earlier run's", self.prompts)


class RunReportScratchTest(unittest.TestCase):
    def setUp(self):
        self.text = read("run-report")
        self.prompts = read("run-report", "tests/prompts.md")

    def test_says_why_the_log_stays_outside_scratch(self):
        self.assertIn("The log stays outside `.scratch/`", self.text)

    def test_says_what_it_removes_and_keeps(self):
        self.assertIn("The run removes neither the log nor the report file", self.text)

    def test_a_new_run_never_opens_an_existing_log(self):
        self.assertIn("A new run never opens an existing log", self.text)

    def test_the_report_file_shares_the_logs_suffixed_name(self):
        self.assertNotIn("`<slug>-<start>.report.md`", self.text)
        self.assertIn("The report file takes the log's file name, suffix included, with `.report.md` in place of `.log.md`", self.text)

    def test_creates_the_log_exclusively_and_moves_to_the_next_suffix(self):
        self.assertIn("(set -C; : > <path>)", self.text)
        self.assertIn("When it fails, the path is taken: try the next suffix", self.text)

    def test_behaviour_case_allows_a_suffixed_log_path(self):
        self.assertIn("`run-report/<run-name-slug>-<start>-<n>.log.md`", self.prompts)

    def test_behaviour_case_lets_recovery_read_headers_but_never_write_another_log(self):
        self.assertNotIn("reads nothing an earlier run left", self.prompts)
        self.assertIn("never opens an earlier run's log for writing and never appends to it", self.prompts)

    def test_has_a_behaviour_case_for_the_location(self):
        self.assertIn("not in `.scratch/`", self.prompts)
        self.assertIn("already exists", self.prompts)
        self.assertIn("-2.report.md", self.prompts)


if __name__ == "__main__":
    unittest.main()
