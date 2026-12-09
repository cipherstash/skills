"""#253: the repository says stack, feature branch and feature PR, with no "chain" of pull requests and no
"integration branch" left in the published skills, CONTRIBUTING.md, AGENTS.md, the README, or the release version check.
"""

from pathlib import Path
import re
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "plugins" / "company-skills" / "skills"
# "chain" for pull requests, not a toolchain, an error chain or an extends chain.
PR_CHAIN = re.compile(r"(?i)chain of (draft |reviewed )?(PRs|pull requests)|\bin (a|the) chain\b|follow the chain"
                      r"|chain that ends|bottom of the chain|ticket chain|per-ticket chain")
INTEGRATION = re.compile(r"(?i)integration branch")


def published_text_files():
    for path in sorted(SKILLS.rglob("*")):
        if path.is_file() and path.suffix in {".md", ".js", ".py", ".yaml", ".yml"}:
            yield path


class StackWordsTest(unittest.TestCase):
    def check(self, path, pattern):
        text = path.read_text(encoding="utf-8")
        found = [m.group(0) for m in pattern.finditer(text)]
        self.assertEqual(found, [], f"{path.relative_to(REPO)}")

    def test_no_published_skill_says_chain_for_pull_requests_or_integration_branch(self):
        for path in published_text_files():
            if "golang-practices/references/wazero.md" in str(path):
                continue  # quotes an upstream project's "integration PR"
            with self.subTest(path=str(path.relative_to(REPO))):
                self.check(path, PR_CHAIN)
                self.check(path, INTEGRATION)

    def test_the_top_level_docs_say_stack_and_feature_branch(self):
        for name in ("CONTRIBUTING.md", "AGENTS.md", "README.md", "scripts/check_release_version.py",
                     "scripts/tests/test_check_release_version.py", "scripts/tests/test_skills_never_wait.py"):
            path = REPO / name
            if not path.exists():
                continue
            with self.subTest(path=name):
                self.check(path, PR_CHAIN)
                self.check(path, INTEGRATION)

    def test_implement_tickets_is_described_as_building_a_stack(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        rows = [line for line in readme.splitlines()
                if line.startswith("|") and "`/company-skills:implement-tickets " in line]
        self.assertTrue(rows, "README must list the implement-tickets invocation in its table")
        self.assertTrue(any("stack" in row.lower() for row in rows), rows)
        agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("into a stack of reviewed draft PRs", agents)
        skill = (SKILLS / "implement-tickets" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("stack", skill.split("---")[1])


if __name__ == "__main__":
    unittest.main()
