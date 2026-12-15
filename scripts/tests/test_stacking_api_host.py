"""Keep stack API calls on origin when gh defaults to another host."""

import re
import unittest

from test_skills_never_wait import REPO, read


SKILL = "plugins/company-skills/skills/authoring-pull-requests"


class OriginApiHostTest(unittest.TestCase):
    def test_every_gh_api_example_names_origins_host_after_the_endpoint(self):
        for name in ("stack.md", "rest.md", "restructuring.md", "github-behavior.md"):
            path = REPO / SKILL / "references" / name
            for number, line in enumerate(path.read_text().splitlines(), start=1):
                for command in re.findall(r"\bgh api [^`\n]+", line):
                    with self.subTest(path=path.relative_to(REPO), line=number):
                        before, flag, _ = command.rpartition('--hostname "$origin_host"')
                        self.assertTrue(flag, command)
                        self.assertRegex(before, r"(?:graphql|repos/\{owner\}/\{repo\})")

    def test_rest_targets_origin_even_when_origin_is_github_com(self):
        rule = next(line for line in read(f"{SKILL}/references/rest.md").splitlines()
                    if "{owner}" in line and "GH_REPO" in line)
        self.assertIn('--hostname "$origin_host"', rule)
        self.assertIn("every call", rule)


if __name__ == "__main__":
    unittest.main()
