"""Tests that the GitHub scripts have one shared copy, in using-github, and that every skill runs it (ticket #423)."""

from fnmatch import fnmatchcase
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import unittest


REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins" / "company-skills" / "skills"
SHARED = SKILLS / "using-github" / "scripts"
SCRIPTS = ("read.py", "checkout.py", "resolve_threads.py", "guard_push.py", "signatures.py")
INSTALLED = "/home/me/plugins/company-skills/skills"
CALLERS = {
    "review-audit/SKILL.md": "read.py feedback",
    "review-cross-check/SKILL.md": "read.py feedback",
    "review-fix-loop/SKILL.md": "read.py\" feedback",
    "review-resolve/SKILL.md": "resolve_threads.py",
    "authoring-pull-requests/references/stack.md": 'checkout.py" origin',
    "vanta-remediate/SKILL.md": "read.py prs",
}


class OneSharedCopyTest(unittest.TestCase):
    def test_no_other_skill_has_a_copy(self):
        for name in (*SCRIPTS, "pr_feedback.py", "prs.py"):
            with self.subTest(script=name):
                found = [path.parent for path in SKILLS.rglob(name)]
                self.assertEqual(found, [SHARED] if name in SCRIPTS else [])

    def test_each_skill_runs_the_shared_copy_by_sibling_path(self):
        for guide, command in CALLERS.items():
            with self.subTest(guide=guide):
                text = (SKILLS / guide).read_text(encoding="utf-8")
                self.assertRegex(text, r"/\.\./using-github/scripts/" + re.escape(command))

    def test_each_skill_given_a_pull_request_number_runs_the_script_from_the_persons_clone(self):
        for skill in ("review-audit", "review-cross-check", "review-resolve"):
            with self.subTest(skill=skill):
                text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
                self.assertRegex(text, r"`origin`.*from the person's clone, never from a skill's directory")

    def test_language_review_targets_load_using_github_before_selecting_a_route(self):
        for language in ("golang", "rust", "typescript"):
            with self.subTest(language=language):
                target = SKILLS / f"{language}-review" / "references" / "target.md"
                intro, _, _ = target.read_text(encoding="utf-8").partition("## Pull request")
                self.assertIn("Load the using-github skill", intro)
                self.assertIn("<skill dir>/../using-github/scripts/", intro)

    def test_every_sibling_path_names_a_script_that_exists(self):
        for path in sorted(SKILLS.rglob("*")):
            if path.suffix in (".md", ".js", ".py") and "tests" not in path.relative_to(SKILLS).parts:
                for name in re.findall(r"using-github/scripts/([\w.]+\.py)", path.read_text(encoding="utf-8")):
                    with self.subTest(path=path.relative_to(SKILLS), script=name):
                        self.assertTrue((SHARED / name).is_file())

    def test_only_documented_scripts_hold_a_write(self):
        writes = re.compile(r"\"POST\"|\"PATCH\"|\"PUT\"|\"DELETE\"|mutation\(|\"git\", \"push\"|git\(\"push\"|\"stack\"")
        holders = sorted(path.name for path in SHARED.glob("*.py") if writes.search(path.read_text(encoding="utf-8")))
        self.assertEqual(holders, ["guard_push.py", "publish_attestation.py", "resolve_threads.py"])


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

    def test_the_gh_version_resolve_threads_needs_is_stated_wherever_its_needs_are(self):
        row, = [line for line in self.text.splitlines() if line.startswith("| `resolve_threads.py`")]
        usage = subprocess.run([sys.executable, SHARED / "resolve_threads.py", "--help"], capture_output=True, text=True)
        caller = (SKILLS / "review-resolve" / "SKILL.md").read_text(encoding="utf-8")
        for place, text in (("table", row), ("--help", usage.stdout), ("review-resolve", caller)):
            with self.subTest(place=place):
                self.assertIn("2.48", text)

    def test_cleanup_uses_the_shared_worktree_command(self):
        self.assertIn("checkout.py remove-clean <path>", self.text)

    def test_access_and_refused_push_rules(self):
        access = self.text.split("## Reach GitHub")[1].split("## Scripts")[0]
        pushes = self.text.split("## Pushes")[1]
        for section, rule in (
            (access, "Use no GitHub MCP server"),
            (access, "Run no `gh auth status`"),
            (access, "Never wait for a person"),
            (pushes, "If Git refuses a lease, stop"),
            (pushes, "Never record a new lease to retry"),
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, section)


class ContributingTest(unittest.TestCase):
    def setUp(self):
        self.text = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")

    def test_it_allows_the_sibling_path(self):
        self.assertIn("`<skill dir>/../using-github/scripts/<script>`", self.text)

    def commands(self):
        """Each shared script's command as a skill runs it, with and without quotes round the path."""
        for operation in ("read.py feedback 42", "checkout.py read 42 --path /tmp/tree", "resolve_threads.py 42 --head abc",
                          "guard_push.py push-branch lease", "guard_push.py push-stack leases", "signatures.py main HEAD"):
            script, _, rest = operation.partition(" ")
            path = f"{INSTALLED}/authoring-pull-requests/../using-github/scripts/{script}"
            yield operation, f"python3 {path} {rest}", f'python3 "{path}" {rest}'

    def test_one_permission_pattern_in_the_table_matches_each_command_as_a_skill_runs_it(self):
        patterns = re.findall(r"^\| `(python3 .*?)` \|", self.text, re.M)
        for operation, *commands in self.commands():
            for command in commands:
                with self.subTest(command=command):
                    matches = [pattern for pattern in patterns if fnmatchcase(command, pattern)]
                    self.assertEqual(len(matches), 1, matches)
                    self.assertIn(operation.split()[0], matches[0])
        self.assertNotIn("authoring-pull-requests/scripts", self.text)

    def test_the_claude_code_example_asks_before_opening_the_pull_request(self):
        example = json.loads(re.search(r"```json\n(.*?)```", self.text, re.S)[1])
        rules = [rule[len("Bash("):-1] for rule in example["permissions"]["ask"] if rule.startswith("Bash(")]
        for command in self.create_commands():
            with self.subTest(command=command):
                self.assertTrue(any(fnmatchcase(command, rule) for rule in rules))

    def test_the_codex_example_prompts_before_opening_the_pull_request(self):
        rules = []
        exec(re.search(r"```python\n(prefix_rule.*?)```", self.text, re.S)[1],  # The example is a list of calls.
             {"prefix_rule": lambda **rule: rules.append(rule)})
        for command in self.create_commands():
            with self.subTest(command=command):
                tokens = shlex.split(command.replace(INSTALLED, "/absolute/path/to/skills"))
                self.assertTrue(any(
                    len(tokens) >= len(rule["pattern"]) and all(
                        token in ([expected] if isinstance(expected, str) else expected)
                        for token, expected in zip(tokens, rule["pattern"]))
                    for rule in rules if rule["decision"] == "prompt"))

    def create_commands(self):
        for endpoint in ("repos/{owner}/{repo}/pulls", "repos/<owner>/<repo>/pulls"):
            yield f"gh api --method POST {endpoint} -F draft=true"

if __name__ == "__main__":
    unittest.main()
