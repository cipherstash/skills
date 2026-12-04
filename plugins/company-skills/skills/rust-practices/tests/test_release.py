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


def version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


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
        cls.version = json.loads((REPO / "plugins/company-skills/plugin.json").read_text(encoding="utf-8"))["version"]
        cls.bundled = readme_section(cls.readme, "Bundled language practice skills")
        cls.note = after(cls.bundled, f"removes the bundled `{UPSTREAM}` plugin").split("\n0.", 1)[0]

    def release(self):
        """Return the release the bundled-skills note says drops rust-engineer, such as "0.26.0"."""
        match = re.search(r"\n(\d+\.\d+\.\d+) adds `rust-practices` and `rust-review`, and removes the bundled `"
                          + UPSTREAM + "` plugin", self.bundled)
        self.assertIsNotNone(match, "the bundled-skills section must say which release drops rust-engineer")
        return match.group(1)

    def test_available_skills_lists_both_rust_skills_and_no_alias(self):
        rows = [line for line in readme_section(self.readme, "Available skills").splitlines() if line.startswith("| `")]
        for skill in ("rust-practices", "rust-review"):
            with self.subTest(skill=skill):
                self.assertTrue(any(row.startswith(f"| `{skill}` |") for row in rows), f"no table row for {skill}")
        for alias in ALIASES:
            with self.subTest(alias=alias):
                self.assertFalse(any(row.startswith(f"| `{alias}` |") for row in rows), f"{alias} is an alias now")

    def test_renamed_skills_has_a_row_for_each_alias(self):
        section = readme_section(self.readme, "Renamed skills")
        for alias in ALIASES:
            with self.subTest(alias=alias):
                self.assertRegex(section, rf"(?m)^\| `{alias}` \| `rust-practices` \|")

    def test_readme_no_longer_installs_or_updates_the_upstream_plugin(self):
        for command in (f"plugin install {UPSTREAM}@company", f"plugin update {UPSTREAM}@company"):
            with self.subTest(command=command):
                self.assertNotIn(command, self.readme)
        self.assertNotIn(f"| `{UPSTREAM}` |", self.bundled)

    def test_readme_names_upstream_only_to_say_it_was_removed(self):
        # Outside the uninstall notes, nothing in the README offers rust-engineer.
        install = readme_section(self.readme, "Install").split("\nTo update to the latest", 1)[0]
        self.assertNotIn(UPSTREAM, install)

    def test_readme_gives_uninstall_steps_for_the_upstream_plugin(self):
        self.assertIn(f"claude plugin uninstall {UPSTREAM}@company", self.bundled)
        self.assertIn("rust-practices", self.note)
        self.assertIn(f"Plugin {UPSTREAM} not found in marketplace company", self.note)

    def test_the_release_is_named_no_earlier_than_the_manifests(self):
        # This ticket bumps no version: the main PR does, and names the same release. So the README names a release
        # at or above the one the manifests carry, never a past one.
        self.assertGreaterEqual(version_tuple(self.release()), version_tuple(self.version))

    def test_update_note_covers_any_release_before_this_one(self):
        # A range that ends at a named release goes stale as main moves, as it did for typescript-pro (#234).
        release = self.release()
        install = readme_section(self.readme, "Install")
        lines = [line for line in install.splitlines() if f"`{UPSTREAM}`" in line and "uninstall" in line]
        self.assertTrue(lines, "the update steps must tell users to uninstall rust-engineer")
        self.assertIn(f"to {release} from any release before {release}", lines[0])
        self.assertIn(f"any release before {release}", self.note)

    def test_uninstall_note_covers_rust_engineer_installed_as_a_dependency(self):
        # 0.13.0 to 0.18.0 installed rust-engineer as a company-skills dependency (45acc2c). While it is installed and
        # missing from the catalog, `claude plugin prune` refuses to run ("cannot determine orphans").
        self.assertIn("0.13.0 to 0.18.0", self.note)
        self.assertIn("cannot determine orphans", self.note)

    def test_prune_advice_says_to_uninstall_rust_engineer_first(self):
        advice = after(self.readme, "\nUpdating from 0.12.0 to 0.18.0").split("\nUpdating company-skills does not", 1)[0]
        self.assertIn(f"claude plugin uninstall {UPSTREAM}@company", advice)
        self.assertLess(
            advice.index(f"claude plugin uninstall {UPSTREAM}@company"),
            advice.index("removes the rest"),
            "the advice must say to uninstall rust-engineer before it says prune removes the rest",
        )

    def test_script_test_paragraph_says_what_the_rust_tests_need(self):
        contribute = readme_section(self.readme, "Contribute")
        workflow = (REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8")
        nightly = re.search(r"nightly-\d{4}-\d{2}-\d{2}", workflow).group(0)
        for skill in ("rust-practices", "rust-review"):
            with self.subTest(skill=skill):
                paragraph = after(contribute, f"The `{skill}` script tests").split("\n\n", 1)[0]
                if skill == "rust-review":
                    for phrase in ("cargo", "rustup", nightly, "skipped locally", "fail in CI",
                                   "RUST_REVIEW_FIXTURE_TOOLS"):
                        self.assertIn(phrase, paragraph)
                else:
                    self.assertIn("need no cargo or rustup", paragraph)
                    self.assertIn("rust-check-suite", paragraph)

    def test_a_missing_marker_fails_with_a_message(self):
        with self.assertRaisesRegex(AssertionError, "no longer contains 'gone'"):
            after("some text", "gone")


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
