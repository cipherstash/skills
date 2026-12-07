"""Keep stack API calls on origin when gh defaults to another host."""

import re
import unittest

from test_skills_never_wait import read


SKILL = "plugins/company-skills/skills/stacking-pull-requests"


class OriginApiHostTest(unittest.TestCase):
    def test_initial_graphql_probe_targets_origins_host(self):
        command = re.search(r"`(gh api graphql [^`]+)`", read(f"{SKILL}/SKILL.md"))
        self.assertIsNotNone(command)
        self.assertIn('--hostname "$origin_host"', command.group(1))

    def test_rest_targets_origin_even_when_origin_is_github_com(self):
        rule = next(line for line in read(f"{SKILL}/references/rest.md").splitlines()
                    if "{owner}" in line and "GH_REPO" in line)
        self.assertIn('--hostname "$origin_host"', rule)
        self.assertIn("every call", rule)


if __name__ == "__main__":
    unittest.main()
