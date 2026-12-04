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
        cls.readme = (REPO / "README.md").read_text(encoding="utf-8")

    def test_available_skills_lists_both_typescript_skills(self):
        rows = [line for line in readme_section(self.readme, "Available skills").splitlines() if line.startswith("| `")]
        for skill in ("typescript-practices", "typescript-review"):
            with self.subTest(skill=skill):
                self.assertTrue(any(row.startswith(f"| `{skill}` |") for row in rows), f"no table row for {skill}")

    def test_readme_no_longer_installs_or_updates_the_upstream_plugin(self):
        for command in (f"plugin install {UPSTREAM}@company", f"plugin update {UPSTREAM}@company"):
            with self.subTest(command=command):
                self.assertNotIn(command, self.readme)
        table = readme_section(self.readme, "Bundled language practice skills")
        self.assertNotIn(f"| `{UPSTREAM}` |", table)

    def test_readme_gives_uninstall_steps_for_the_upstream_plugin(self):
        section = readme_section(self.readme, "Bundled language practice skills")
        self.assertIn(f"claude plugin uninstall {UPSTREAM}@company", section)
        self.assertIn("typescript-practices", section)
        # The note names the release that drops typescript-pro.
        self.assertIn(f"{RELEASE} adds `typescript-practices`", section)

    def test_uninstall_note_covers_typescript_pro_installed_as_a_dependency(self):
        # 0.13.0 to 0.18.0 installed typescript-pro as a company-skills dependency. On Claude Code 2.1.332, once the
        # catalog drops it, `claude plugin prune` refuses to run ("cannot determine orphans") until it is uninstalled.
        section = readme_section(self.readme, "Bundled language practice skills")
        note = after(section, "removes the bundled `typescript-pro` plugin")
        note = note.split("removes the bundled `golang-pro`", 1)[0]
        # typescript-pro first shipped as a dependency in 0.13.0; 0.12.0 depended only on differential-review and
        # insecure-defaults (cipherstash/skills#234).
        self.assertIn("0.13.0 to 0.18.0", note)
        self.assertNotIn("0.12.0", note, "0.12.0 never installed typescript-pro")
        self.assertIn("cannot determine orphans", note)

    def test_update_note_covers_every_release_that_listed_typescript_pro(self):
        # The marketplace listed typescript-pro from 0.13.0 up to the last release before this one (0.23.5 on main),
        # so a note ending at 0.23.0 tells a user on 0.23.1 to 0.23.5 to skip the uninstall (cipherstash/skills#234).
        note = after(self.readme, "from a release that listed `typescript-pro`").split("\n", 1)[0]
        self.assertTrue(
            "0.13.0 to 0.23.5" in note or f"before {RELEASE}" in note,
            f"the note must cover 0.13.0 to 0.23.5, or say any release before {RELEASE}: {note!r}",
        )

    def test_prune_advice_says_to_uninstall_typescript_pro_first(self):
        # The update section tells 0.12.0 to 0.18.0 users to run prune, which fails while typescript-pro is installed.
        advice = after(self.readme, "\nUpdating from 0.12.0 to 0.18.0").split("\nUpdating company-skills does not", 1)[0]
        self.assertIn(f"claude plugin uninstall {UPSTREAM}@company", advice)
        self.assertLess(
            advice.index(f"claude plugin uninstall {UPSTREAM}@company"),
            advice.index("removes the rest"),
            "the advice must say to uninstall typescript-pro before it says prune removes the rest",
        )

    def test_a_missing_marker_fails_with_a_message(self):
        with self.assertRaisesRegex(AssertionError, "no longer contains 'gone'"):
            after("some text", "gone")


if __name__ == "__main__":
    unittest.main()
