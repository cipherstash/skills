# Tests that rust-practices and rust-review have replaced the bundled upstream rust-engineer plugin, and that the
# README and the other skills point to rust-practices in place of the three convention skills it folded in
# (cipherstash/skills#166, spec #161, ADR 0007).
# Run: python3 -m unittest discover -s tests (from the skill directory).
#
# rust-practices adapts rust-engineer (see NOTICE). Once it ships, the company marketplace must not also offer
# rust-engineer, because the two would compete to activate on Rust work.
import ast
import json
import re
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SKILLS = SKILL.parent
REPO = SKILL.parents[3]
UPSTREAM = "rust-engineer"
CATALOGS = (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json")
BUNDLED_LISTS = ("CLAUDE_BUNDLED_PLUGINS", "CODEX_BUNDLED_PLUGINS")
# The bundled plugins that stay after this release (the ticket's first criterion).
KEPT = {
    "CLAUDE_BUNDLED_PLUGINS": {"differential-review", "insecure-defaults", "code-improver", "plugin-dev", "python-pro"},
    "CODEX_BUNDLED_PLUGINS": {"differential-review", "insecure-defaults"},
}
# The convention skills folded into rust-practices, each a deprecated alias for one release.
ALIASES = ("rust-sdk-dx", "rust-security", "rust-testing")
OLD_NAME_RE = re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, ALIASES)) + r")(?![\w-])")
# Files that may name an old skill: the aliases themselves, rust-practices' own record of what it folded in, and the
# repository's test suites, which keep the old names while the aliases exist.
OLD_NAME_ALLOWED = {SKILLS / alias for alias in ALIASES} | {SKILL / "NOTICE", SKILL / "tests"}


def bundled_names(name: str) -> set[str]:
    """Read the plugin names written in the assignment to `name` in scripts/validate.py, without importing it."""
    tree = ast.parse((REPO / "scripts" / "validate.py").read_text(encoding="utf-8"))
    names = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                names[getattr(target, "id", None)] = node.value
    if name not in names:
        raise AssertionError(f"scripts/validate.py does not assign {name}")

    def strings(value):
        found = set()
        for leaf in ast.walk(value):
            if isinstance(leaf, ast.Constant) and isinstance(leaf.value, str):
                found.add(leaf.value)
            elif isinstance(leaf, ast.Name) and leaf.id in names and leaf.id != name:
                found |= strings(names[leaf.id])
        return found

    return strings(names[name])


def after(text, marker):
    """Return the text after the first marker, failing with a message when the marker is missing."""
    if marker not in text:
        raise AssertionError(f"README no longer contains {marker.strip()!r}")
    return text.split(marker, 1)[1]


def readme_section(readme: str, heading: str) -> str:
    """Return the body of the README's `## heading` section, up to the next `## ` heading."""
    return after(readme, f"\n## {heading}\n").split("\n## ", 1)[0]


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

    def test_the_other_bundled_plugins_stay(self):
        for name, kept in KEPT.items():
            with self.subTest(list=name):
                self.assertLessEqual(kept, bundled_names(name))
        claude = json.loads((REPO / CATALOGS[0]).read_text(encoding="utf-8"))["plugins"]
        self.assertLessEqual(KEPT["CLAUDE_BUNDLED_PLUGINS"], {entry.get("name") for entry in claude})


class ReadmeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme = (REPO / "README.md").read_text(encoding="utf-8")

    def test_available_skills_lists_both_rust_skills_and_no_alias(self):
        section = readme_section(self.readme, "Available skills")
        for skill in ("rust-practices", "rust-review"):
            with self.subTest(skill=skill):
                self.assertIn(f"[`{skill}`](plugins/company-skills/skills/{skill}/SKILL.md)", section)
        self.assertEqual(OLD_NAME_RE.findall(section), [])

    def test_renamed_skills_has_a_row_for_each_alias(self):
        section = readme_section(self.readme, "Renamed skills")
        for alias in ALIASES:
            with self.subTest(alias=alias):
                self.assertRegex(section, rf"(?m)^\| `{alias}` \| `rust-practices` \|")
        self.assertIn("Their old names remain available for one release", section)

    def test_readme_no_longer_installs_or_offers_the_upstream_plugin(self):
        for command in (f"plugin install {UPSTREAM}@company", f"plugin update {UPSTREAM}@company"):
            with self.subTest(command=command):
                self.assertNotIn(command, self.readme)
        self.assertNotIn(UPSTREAM, readme_section(self.readme, "Optional marketplace plugins"))

    def test_readme_gives_uninstall_steps_before_prune(self):
        uninstall = self.readme.index(f"claude plugin uninstall {UPSTREAM}@company")
        prune = self.readme.index("claude plugin prune")
        self.assertLess(uninstall, prune)
        self.assertIn("including if it was installed as a dependency", self.readme)
        self.assertIn("cannot determine orphans", self.readme)

    def test_script_test_paragraph_says_what_the_rust_tests_need(self):
        contribute = readme_section(self.readme, "Contribute")
        for phrase in ("need no Rust toolchain", "rust-check-suite", "cargo", "rustup",
                       "RUST_REVIEW_FIXTURE_TOOLS"):
            self.assertIn(phrase, contribute)


class OldNamesTests(unittest.TestCase):
    """Outside the aliases, the skills, CONTRIBUTING.md and the README name rust-practices, not an old skill."""

    def allowed(self, path: Path) -> bool:
        return any(path == allowed or allowed in path.parents for allowed in OLD_NAME_ALLOWED)

    def test_no_other_skill_names_an_old_skill(self):
        offenders = []
        for path in sorted(SKILLS.rglob("*")):
            if not path.is_file() or self.allowed(path) or "target" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if OLD_NAME_RE.search(line):
                    offenders.append(f"{path.relative_to(REPO)}:{number}")
        self.assertEqual(offenders, [], "these lines name an old skill; name rust-practices")

    def test_contributing_names_no_old_skill(self):
        text = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertEqual(OLD_NAME_RE.findall(text), [])

    def test_readme_names_old_skills_only_in_renamed_skills(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        renamed = readme_section(readme, "Renamed skills")
        self.assertEqual(OLD_NAME_RE.findall(readme.replace(renamed, "")), [])


if __name__ == "__main__":
    unittest.main()
