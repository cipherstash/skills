"""Tests that the GitHub scripts have one shared copy, in using-github, and that every skill runs it (ticket #423)."""

from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins" / "company-skills" / "skills"
SHARED = SKILLS / "using-github" / "scripts"
SCRIPTS = ("read.py", "checkout.py", "resolve_threads.py", "guard_push.py")
CALLERS = {
    "review-audit": "read.py feedback",
    "review-cross-check": "read.py feedback",
    "review-fix-loop": "read.py\" feedback",
    "review-resolve": "resolve_threads.py",
    "stacking-pull-requests": "guard_push.py",
    "vanta-remediate": "read.py prs",
}


class OneSharedCopyTest(unittest.TestCase):
    def test_no_other_skill_has_a_copy(self):
        for name in (*SCRIPTS, "pr_feedback.py", "prs.py"):
            with self.subTest(script=name):
                found = [path.parent for path in SKILLS.rglob(name)]
                self.assertEqual(found, [SHARED] if name in SCRIPTS else [])

    def test_each_skill_runs_the_shared_copy_by_sibling_path(self):
        for skill, command in CALLERS.items():
            with self.subTest(skill=skill):
                text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
                self.assertRegex(text, r"/\.\./using-github/scripts/" + re.escape(command))

    def test_every_sibling_path_names_a_script_that_exists(self):
        for path in sorted(SKILLS.rglob("*")):
            if path.suffix in (".md", ".js", ".py") and "tests" not in path.relative_to(SKILLS).parts:
                for name in re.findall(r"using-github/scripts/([\w.]+\.py)", path.read_text(encoding="utf-8")):
                    with self.subTest(path=path.relative_to(SKILLS), script=name):
                        self.assertTrue((SHARED / name).is_file())

    def test_only_two_scripts_hold_a_write(self):
        writes = re.compile(r"\"POST\"|\"PATCH\"|\"PUT\"|\"DELETE\"|mutation\(|\"git\", \"push\"|git\(\"push\"|\"stack\"")
        holders = sorted(path.name for path in SHARED.glob("*.py") if writes.search(path.read_text(encoding="utf-8")))
        self.assertEqual(holders, ["guard_push.py", "resolve_threads.py"])


class SupportingSkillTest(unittest.TestCase):
    def setUp(self):
        self.text = (SKILLS / "using-github" / "SKILL.md").read_text(encoding="utf-8")

    def test_it_is_hidden_from_the_menu_and_another_skill_can_still_load_it(self):
        frontmatter = self.text.split("---")[1]
        self.assertIn("user-invocable: false", frontmatter)
        self.assertNotIn("disable-model-invocation", frontmatter)
        self.assertRegex(frontmatter, r'description: "Supports other company skills')

    def test_it_names_every_script(self):
        for name in SCRIPTS:
            self.assertIn(f"`{name}`", self.text)


class ContributingTest(unittest.TestCase):
    def setUp(self):
        self.text = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")

    def test_it_allows_the_sibling_path(self):
        self.assertIn("`<skill dir>/../using-github/scripts/<script>`", self.text)

    def test_it_gives_a_permission_rule_for_each_script(self):
        for command in ("read.py", "checkout.py", "resolve_threads.py", "guard_push.py push-branch",
                        "guard_push.py push", "guard_push.py submit", "guard_push.py sync"):
            with self.subTest(command=command):
                self.assertIn(f"`python3 /absolute/path/to/using-github/scripts/{command} *`", self.text)
        self.assertNotIn("stacking-pull-requests/scripts", self.text)


if __name__ == "__main__":
    unittest.main()
