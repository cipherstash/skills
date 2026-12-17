# Tests that typescript-practices and typescript-review have replaced the bundled upstream typescript-pro plugin
# (cipherstash/skills#151).
# Moved from typescript-practices' tests (cipherstash/skills#287), because it reads the README, both catalogs and
# scripts/validate.py, not the skill.
#
# typescript-practices adapts typescript-pro (see NOTICE). Once it ships, the company marketplace must not also offer
# typescript-pro, because the two would compete to activate on TypeScript work.
import ast
import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "plugins/company-skills/skills/typescript-practices"
UPSTREAM = "typescript-pro"
# The release that added typescript-practices and typescript-review and dropped typescript-pro.
RELEASE = "0.24.0"
CATALOGS = (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json")
BUNDLED_LISTS = ("CLAUDE_BUNDLED_PLUGINS", "CODEX_BUNDLED_PLUGINS")


def bundled_names(name: str) -> set[str]:
    """Read the plugin names written in the assignment to `name` in scripts/validate.py, without importing it."""
    tree = ast.parse((REPO / "scripts" / "validate.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(target, "id", None) == name for target in node.targets):
            return {
                leaf.value
                for leaf in ast.walk(node.value)
                if isinstance(leaf, ast.Constant) and isinstance(leaf.value, str)
            }
    raise AssertionError(f"scripts/validate.py does not assign {name}")


def after(text, marker):
    """Return the text after the first marker, failing with a message when the marker is missing."""
    if marker not in text:
        raise AssertionError(f"README no longer contains {marker.strip()!r}")
    return text.split(marker, 1)[1]


class UpstreamPluginRemovedTests(unittest.TestCase):
    def test_notice_names_the_upstream_plugin(self):
        self.assertIn(f"skills/{UPSTREAM}", (SKILL / "NOTICE").read_text(encoding="utf-8"))

    def test_no_catalog_lists_the_upstream_plugin(self):
        for relative in CATALOGS:
            with self.subTest(catalog=relative):
                plugins = json.loads((REPO / relative).read_text(encoding="utf-8"))["plugins"]
                self.assertNotIn(UPSTREAM, [entry.get("name") for entry in plugins])

    def test_validate_py_does_not_list_the_upstream_plugin_as_bundled(self):
        for name in BUNDLED_LISTS:
            with self.subTest(list=name):
                names = bundled_names(name)
                self.assertTrue(names, f"{name} names no plugin, so this test would pass by accident")
                self.assertNotIn(UPSTREAM, names)


def readme_section(readme: str, heading: str) -> str:
    """Return the body of the README's `## heading` section, up to the next `## ` heading."""
    return after(readme, f"\n## {heading}\n").split("\n## ", 1)[0]


class ReadmeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migration = (REPO / "docs" / "migration.md").read_text(encoding="utf-8")
        cls.readme = (REPO / "README.md").read_text(encoding="utf-8")

    def test_available_skills_lists_both_typescript_skills(self):
        section = readme_section(self.readme, "Available skills")
        for skill in ("typescript-practices", "typescript-review"):
            with self.subTest(skill=skill):
                self.assertIn(f"[`{skill}`](plugins/company-skills/skills/{skill}/SKILL.md)", section)

    def test_readme_no_longer_installs_or_updates_the_upstream_plugin(self):
        for command in (f"plugin install {UPSTREAM}@company", f"plugin update {UPSTREAM}@company"):
            with self.subTest(command=command):
                self.assertNotIn(command, self.readme)
        self.assertNotIn(f"`{UPSTREAM}`", readme_section(self.readme, "Optional marketplace plugins"))

    def test_update_note_names_the_retired_plugin_and_links_the_changelog(self):
        section = readme_section(self.readme, "Update the plugin")
        self.assertIn("](docs/migration.md)", section)
        self.assertIn(f"`claude plugin uninstall {UPSTREAM}@company`", self.migration)
        self.assertIn("](plugins/company-skills/CHANGELOG.md)", section)
        self.assertNotIn(f"Release {RELEASE}", section)

    def test_dependency_cleanup_explains_the_error_and_orders_the_commands(self):
        section = self.migration
        self.assertIn("cannot determine orphans", section)
        uninstall = f"`claude plugin uninstall {UPSTREAM}@company`"
        prune = "`claude plugin prune`"
        self.assertLess(section.index(uninstall), section.index(prune))

    def test_changelog_names_the_replacement_and_affected_releases(self):
        changelog = (REPO / "plugins" / "company-skills" / "CHANGELOG.md").read_text(encoding="utf-8")
        entry = after(changelog, f"\n## {RELEASE}\n").split("\n## ", 1)[0]
        for term in ("typescript-practices", "typescript-review", f"0.13.0 or later, before {RELEASE}",
                     f"`claude plugin uninstall {UPSTREAM}@company`"):
            with self.subTest(term=term):
                self.assertIn(term, entry)
        dependency = after(changelog, "\n## 0.18.1\n").split("\n## ", 1)[0]
        self.assertIn(f"0.13.0 to 0.18.0 installed `{UPSTREAM}` as a dependency", dependency)
        self.assertIn("cannot determine orphans", dependency)

    def test_a_missing_marker_fails_with_a_message(self):
        with self.assertRaisesRegex(AssertionError, "no longer contains 'gone'"):
            after("some text", "gone")


if __name__ == "__main__":
    unittest.main()
