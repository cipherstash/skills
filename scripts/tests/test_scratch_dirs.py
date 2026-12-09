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


class VantaTriageScratchTest(unittest.TestCase):
    def setUp(self):
        self.text = read("vanta-triage")
        self.prompts = read("vanta-triage", "tests/prompts.md")

    def test_writes_under_its_own_scratch_folder_with_a_fresh_folder_per_run(self):
        self.assertIn("`.scratch/vanta-triage/<run id>/`", self.text)
        self.assertNotIn("Work in a scratch directory.", self.text)
        self.assertIn("never reuse", self.text)

    def test_writes_the_gitignore_whenever_it_creates_its_folder(self):
        self.assertIn("writes `*` to `.scratch/vanta-triage/.gitignore`", self.text)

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
        self.assertIn("`.scratch/vanta-remediate/<run id>/`", self.text)
        self.assertIn("never reuse", self.text)

    def test_writes_the_gitignore_whenever_it_creates_its_folder(self):
        self.assertIn("writes `*` to `.scratch/vanta-remediate/.gitignore`", self.text)

    def test_clones_stay_outside_the_working_tree_and_it_says_why(self):
        # A clone nested in another repository's working tree can resolve against the outer repository's workspace
        # (Cargo, pnpm, npm and Go workspaces search parent directories), so scratch clones stay outside it.
        self.assertIn("`<clones>`", self.text)
        self.assertIn("parent directories", self.text)

    def test_says_what_it_removes_and_keeps(self):
        self.assertIn("When the run ends it removes nothing else", self.text)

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

    def test_has_a_behaviour_case_for_the_location(self):
        self.assertIn("not in `.scratch/`", self.prompts)
        self.assertIn("already exists", self.prompts)
        self.assertIn("-2.report.md", self.prompts)


if __name__ == "__main__":
    unittest.main()
