"""Regression tests for the repository's plugin packaging contract."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[2]
PIN = "149d7b21f4067765b82e67029730b42d228ef4b4"


def git_subdir(name="example-plugin", **changes):
    source = {
        "source": "git-subdir",
        "url": "https://github.com/example/skills.git",
        "path": f"./plugins/{name}",
        "sha": PIN,
    }
    source.update(changes)
    return {"name": name, "source": {key: value for key, value in source.items() if value is not None}}
spec = importlib.util.spec_from_file_location("validate", REPO / "scripts/validate.py")
validate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate)


class RepositoryTreeTestCase(unittest.TestCase):
    """Runs the validator's main entry point over a temporary copy of the repository."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for directory in ("plugins", ".agents", ".claude-plugin"):
            shutil.copytree(REPO / directory, self.root / directory)
        for name in ("AGENTS.md", "CLAUDE.md"):
            if (REPO / name).is_file():
                shutil.copy2(REPO / name, self.root / name)
        plugin = self.root / "plugins/company-skills"
        paths = patch.multiple(validate, ROOT=self.root, PLUGIN=plugin, SKILLS=plugin / "skills")
        paths.start()
        self.addCleanup(paths.stop)

    def check_result(self, expected, diagnostic=""):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            result = validate.main()
        self.output = output.getvalue()
        self.assertEqual(result, expected, self.output)
        self.assertIn(diagnostic, self.output)


class PackagingTests(RepositoryTreeTestCase):
    def change_json(self, relative, change):
        path = self.root / relative
        value = json.loads((REPO / relative).read_text())
        change(value)
        path.write_text(json.dumps(value))

    def test_repository_passes(self):
        self.check_result(0, "Validation passed")

    def write_agents(self, lines):
        (self.root / "AGENTS.md").write_text("".join(f"line {number}\n" for number in range(lines)), encoding="utf-8")

    def test_agents_md_may_have_200_lines(self):
        self.write_agents(200)
        self.check_result(0, "Validation passed")

    def test_agents_md_over_200_lines_fails(self):
        self.write_agents(201)
        self.check_result(1, "AGENTS.md: must stay at or below 200 lines (has 201)")

    def test_claude_md_is_required(self):
        (self.root / "CLAUDE.md").unlink(missing_ok=True)
        self.check_result(1, "CLAUDE.md: is required, holding only the @AGENTS.md import")

    def test_claude_md_must_not_be_a_symlink(self):
        claude = self.root / "CLAUDE.md"
        claude.unlink()
        claude.symlink_to("AGENTS.md")
        self.check_result(1, "CLAUDE.md: must be a regular file, not a symlink")

    def test_claude_md_must_not_be_a_dangling_symlink(self):
        claude = self.root / "CLAUDE.md"
        claude.unlink()
        claude.symlink_to("missing.md")
        self.check_result(1, "CLAUDE.md: must be a regular file, not a symlink")

    def test_claude_md_holding_only_the_import_passes(self):
        for text in ("@AGENTS.md", "@AGENTS.md\n", "@AGENTS.md\r\n"):
            with self.subTest(text=text):
                (self.root / "CLAUDE.md").write_bytes(text.encode())
                self.check_result(0, "Validation passed")

    def test_claude_md_must_hold_only_the_import(self):
        for text in ("", "\n", "# Guidance\n\n@AGENTS.md\n", "@AGENTS.md\nAlso run the tests.\n", "@README.md\n", "@./AGENTS.md\n", "@AGENTS.md\n\n"):
            with self.subTest(text=text):
                (self.root / "CLAUDE.md").write_text(text, encoding="utf-8")
                self.check_result(1, "CLAUDE.md: must hold only the @AGENTS.md import")

    def test_agents_md_lines_count_only_line_feeds(self):
        # str.splitlines() also splits on these, which would count 201 lines.
        for separator in ("\f", "\v", "\x1c", "\x85", "\u2028", "\u2029"):
            with self.subTest(separator=repr(separator)):
                text = "".join(f"line {number}\n" for number in range(199)) + f"a{separator}b\n"
                (self.root / "AGENTS.md").write_text(text, encoding="utf-8")
                self.check_result(0, "Validation passed")

    def test_agents_md_last_line_without_a_line_feed_counts(self):
        text = "".join(f"line {number}\n" for number in range(200)) + "line 200"
        (self.root / "AGENTS.md").write_text(text, encoding="utf-8")
        self.check_result(1, "AGENTS.md: must stay at or below 200 lines (has 201)")

    def test_agents_md_is_required(self):
        (self.root / "AGENTS.md").unlink()
        self.check_result(1, "AGENTS.md: is required")

    def test_agents_md_must_be_valid_utf8(self):
        (self.root / "AGENTS.md").write_bytes(b"# Guidance\n\xff\n")
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            result = validate.main()
        self.assertEqual(result, 1, output.getvalue())
        self.assertIn("AGENTS.md: must be valid UTF-8", output.getvalue())
        self.assertIn("Description total:", output.getvalue())

    def test_claude_md_must_be_a_file(self):
        claude = self.root / "CLAUDE.md"
        claude.unlink()
        claude.mkdir()
        self.check_result(1, "CLAUDE.md: must be a regular file")
        self.assertNotIn("must hold only", self.output)

    def replace_skills(self, descriptions):
        """Replace the published skills with minimal ones holding these descriptions."""
        shutil.rmtree(validate.SKILLS)
        cases = "".join(f"## {heading}\n\n- A case.\n\n" for heading in validate.REQUIRED_CASES)
        for name, description in descriptions.items():
            skill = validate.SKILLS / name
            (skill / "tests").mkdir(parents=True)
            (skill / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n\nDo the thing.\n")
            (skill / "tests/prompts.md").write_text(cases)

    def test_skill_md_lines_count_only_line_feeds(self):
        self.replace_skills({"first-skill": "Ten chars."})
        head = "---\nname: first-skill\ndescription: Ten chars.\n---\n\nDo the thing.\n"
        body = "".join(f"line {number}\n" for number in range(500 - head.count("\n") - 1)) + "a\u2028b\n"
        (validate.SKILLS / "first-skill/SKILL.md").write_text(head + body, encoding="utf-8")
        self.check_result(0, "Validation passed")

    def test_skill_md_over_500_lines_fails(self):
        self.replace_skills({"first-skill": "Ten chars."})
        head = "---\nname: first-skill\ndescription: Ten chars.\n---\n\nDo the thing.\n"
        body = "".join(f"line {number}\n" for number in range(501 - head.count("\n")))
        (validate.SKILLS / "first-skill/SKILL.md").write_text(head + body, encoding="utf-8")
        self.check_result(1, "SKILL.md must stay at or below 500 lines")

    def test_reports_the_description_total(self):
        # 10 + 25 characters.
        self.replace_skills({"first-skill": "Ten chars.", "second-skill": "Exactly twenty-five here."})
        self.check_result(0, "Description total: 35 characters across 2 skills.")

    def test_reports_the_description_total_when_validation_fails(self):
        self.replace_skills({"first-skill": "x" * 1025, "second-skill": "Ten chars."})
        self.check_result(1, "Description total: 1035 characters across 2 skills.")
        self.check_result(1, "first-skill/SKILL.md: description must be 1-1024 characters")

    def test_codex_skill_path_is_required(self):
        for value in (None, "./.codex-plugin/skills/", "../skills/"):
            with self.subTest(value=value):
                self.change_json("plugins/company-skills/.codex-plugin/plugin.json", lambda data: data.update(skills=value))
                self.check_result(1, "skills must be ./skills/")

    def test_version_must_follow_the_semver_grammar(self):
        # The version bump check rejects these, so a main that holds one would stop every later plugin pull request.
        for version in ("01.0.0", "1.0.0-rc.01", "0.2\u0662.0", "1.0.0-\u0662"):
            with self.subTest(version=version):
                self.change_json("plugins/company-skills/plugin.json", lambda data: data.update(version=version))
                self.check_result(1, "version must be semantic versioning")

    def test_versions_stay_aligned(self):
        self.change_json("plugins/company-skills/.codex-plugin/plugin.json", lambda data: data.update(version="9.0.0"))
        self.check_result(1, "version must match plugin.json")

    def test_marketplace_identity_and_source(self):
        for change, diagnostic in (
            (lambda data: data.update(name="other"), "name must be company"),
            (lambda data: data["plugins"][0]["source"].update(source="git"), "must publish ./plugins/company-skills"),
            (lambda data: data["plugins"][0]["source"].update(path="./missing"), "must publish ./plugins/company-skills"),
        ):
            with self.subTest(diagnostic=diagnostic):
                self.change_json(".agents/plugins/marketplace.json", change)
                self.check_result(1, diagnostic)

    def test_marketplace_requires_policy(self):
        self.change_json(".agents/plugins/marketplace.json", lambda data: data["plugins"][0].pop("policy"))
        self.check_result(1, "plugin policy must use")

    def test_marketplace_requires_category_and_display_name(self):
        self.change_json(".agents/plugins/marketplace.json", lambda data: data["plugins"][0].pop("category"))
        self.check_result(1, "plugin category must be Productivity")
        self.change_json(".agents/plugins/marketplace.json", lambda data: data.pop("interface"))
        self.check_result(1, "interface.displayName is required")

    def test_malformed_entries_report_errors(self):
        for value in (None, {}, [None]):
            with self.subTest(value=value):
                self.change_json(".agents/plugins/marketplace.json", lambda data: data.update(plugins=value))
                self.check_result(1, "Validation failed")

    def test_openai_extension_cannot_shadow_fallback(self):
        self.change_json("plugins/company-skills/plugin.json", lambda data: data.update(extensions={"com.openai": {}}))
        self.check_result(1, "com.openai would override it")

    def test_missing_skill_directory_reports_error(self):
        shutil.rmtree(validate.SKILLS)
        self.check_result(1, "shared skills directory is required")

    def bundle(self, name, claude=True, codex=True):
        """List a plugin as bundled in validate.py for the catalogs given."""
        changes = {}
        if claude:
            changes["CLAUDE_BUNDLED_PLUGINS"] = validate.CLAUDE_BUNDLED_PLUGINS | {name}
        if codex:
            changes["CODEX_BUNDLED_PLUGINS"] = validate.CODEX_BUNDLED_PLUGINS | {name}
        bundled = patch.multiple(validate, **changes)
        bundled.start()
        self.addCleanup(bundled.stop)

    def add_to_both_catalogs(self, claude_entry, codex_entry, declare=True):
        policy = {"policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, "category": "Productivity"}
        if declare and (claude_entry or codex_entry):
            self.bundle((claude_entry or codex_entry)["name"], claude=bool(claude_entry), codex=bool(codex_entry))
        self.change_json(".claude-plugin/marketplace.json", lambda data: data["plugins"].extend([claude_entry] if claude_entry else []))
        self.change_json(
            ".agents/plugins/marketplace.json",
            lambda data: data["plugins"].extend([{**codex_entry, **policy}] if codex_entry else []),
        )

    def test_pinned_git_subdir_entry_passes(self):
        self.add_to_both_catalogs(git_subdir(), git_subdir())
        self.check_result(0, "Validation passed")

    def test_git_subdir_pins_match_across_catalogs(self):
        other = "0" * 40
        for claude_entry, codex_entry in (
            (git_subdir(), git_subdir(sha=other)),
            (git_subdir(), git_subdir(path="./plugins/other")),
            (None, git_subdir()),
        ):
            with self.subTest(claude=claude_entry, codex=codex_entry):
                self.add_to_both_catalogs(claude_entry, codex_entry)
                self.check_result(1, "example-plugin: git-subdir pin must match in both marketplace catalogs")

    def test_claude_only_git_subdir_entry_passes(self):
        self.add_to_both_catalogs(git_subdir(), None)
        self.check_result(0, "Validation passed")

    def test_claude_git_subdir_entries_are_pinned(self):
        for changes, diagnostic in (
            ({"sha": None}, "sha must be a full 40-character lowercase commit SHA"),
            ({"sha": PIN[:7]}, "sha must be a full 40-character lowercase commit SHA"),
            ({"sha": PIN.upper()}, "sha must be a full 40-character lowercase commit SHA"),
            ({"path": None}, "git-subdir source needs url and path"),
            ({"url": None}, "git-subdir source needs url and path"),
        ):
            with self.subTest(changes=changes):
                self.change_json(".claude-plugin/marketplace.json", lambda data: data["plugins"].append(git_subdir(**changes)))
                self.check_result(1, diagnostic)

    def test_codex_git_subdir_entries_are_pinned(self):
        policy = {"policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, "category": "Productivity"}
        for changes, diagnostic in (
            ({"sha": PIN[:7]}, "sha must be a full 40-character lowercase commit SHA"),
            ({"path": None}, "git-subdir source needs url and path"),
        ):
            with self.subTest(changes=changes):
                self.change_json(
                    ".agents/plugins/marketplace.json",
                    lambda data: data["plugins"].append({**git_subdir(**changes), **policy}),
                )
                self.check_result(1, diagnostic)

    def test_manifests_declare_no_dependencies(self):
        for manifest in validate.MANIFESTS:
            self.assertNotIn("dependencies", json.loads((REPO / manifest).read_text()))
            for dependencies in (["differential-review"], [], "differential-review"):
                with self.subTest(manifest=manifest, dependencies=dependencies):
                    self.change_json(manifest, lambda data: data.update(dependencies=dependencies))
                    self.check_result(1, f"{manifest}: must not declare dependencies")
            shutil.copy(REPO / manifest, self.root / manifest)

    def test_local_plugin_must_not_hold_nested_manifest(self):
        for plugin in ("company-skills", "code-improver"):
            nested = self.root / "plugins" / plugin / "tests/fixtures/fake/.claude-plugin/plugin.json"
            with self.subTest(plugin=plugin):
                nested.parent.mkdir(parents=True)
                nested.write_text("{}")
                self.check_result(1, f"./plugins/{plugin} holds plugin.json below its root")
                shutil.rmtree(self.root / "plugins" / plugin / "tests/fixtures/fake")

    def test_local_plugin_source_must_exist(self):
        shutil.rmtree(self.root / "plugins/code-improver")
        self.check_result(1, "code-improver: local source ./plugins/code-improver is not a folder")

    def test_bundled_plugin_must_be_listed(self):
        self.add_to_both_catalogs(git_subdir(), git_subdir(), declare=False)
        self.check_result(1, "example-plugin: a bundled plugin in the catalog must be listed in validate.py")

    def test_bundled_plugin_of_any_source_type_must_be_listed(self):
        for source in (
            {"source": "github", "repo": "example/skills"},
            {"source": "url", "url": "https://github.com/example/skills.git"},
            "./plugins/example-plugin",
        ):
            with self.subTest(source=source):
                shutil.copy(REPO / ".claude-plugin/marketplace.json", self.root / ".claude-plugin/marketplace.json")
                self.change_json(
                    ".claude-plugin/marketplace.json",
                    lambda data: data["plugins"].append({"name": "example-plugin", "source": source}),
                )
                self.check_result(1, "example-plugin: a bundled plugin in the catalog must be listed in validate.py")

    def test_claude_only_plugins_are_not_bundled_for_codex(self):
        self.check_result(0, "Validation passed")
        codex_market = ".agents/plugins/marketplace.json"
        policy = {"policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, "category": "Productivity"}
        self.change_json(
            codex_market,
            lambda data: data["plugins"].append({**git_subdir(name="plugin-dev"), **policy}),
        )
        self.check_result(1, f"{codex_market}: plugin-dev: a bundled plugin in the catalog must be listed in validate.py")

    def test_codex_bundled_plugin_must_be_listed(self):
        codex_market = ".agents/plugins/marketplace.json"
        policy = {"policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, "category": "Productivity"}
        for entry in (
            git_subdir(),
            {"name": "example-plugin", "source": {"source": "local", "path": "./plugins/example-plugin"}},
        ):
            with self.subTest(entry=entry):
                shutil.copy(REPO / codex_market, self.root / codex_market)
                self.change_json(codex_market, lambda data: data["plugins"].append({**entry, **policy}))
                self.check_result(
                    1, f"{codex_market}: example-plugin: a bundled plugin in the catalog must be listed in validate.py"
                )

    def test_removing_a_bundled_plugin_needs_both_catalogs_and_the_list(self):
        claude_market = ".claude-plugin/marketplace.json"
        codex_market = ".agents/plugins/marketplace.json"
        # A plugin both catalogs list, so every removal path is exercised.
        bundled = "differential-review"
        for relative in (claude_market, codex_market):
            self.assertIn(bundled, [entry["name"] for entry in json.loads((REPO / relative).read_text())["plugins"]])

        def drop_entry(data):
            data["plugins"] = [entry for entry in data["plugins"] if entry["name"] != bundled]

        unlisted = {
            "CLAUDE_BUNDLED_PLUGINS": validate.CLAUDE_BUNDLED_PLUGINS - {bundled},
            "CODEX_BUNDLED_PLUGINS": validate.CODEX_BUNDLED_PLUGINS - {bundled},
        }
        for removed, drop_from_list, diagnostic in (
            ((), True, f"{bundled}: a bundled plugin in the catalog must be listed in validate.py"),
            ((claude_market,), False, f"{bundled}: listed in validate.py as bundled but missing from the catalog"),
            ((claude_market, codex_market), False, f"{bundled}: listed in validate.py as bundled but missing from the catalog"),
            ((claude_market, codex_market), True, "Validation passed"),
        ):
            with self.subTest(removed=removed, drop_from_list=drop_from_list):
                for relative in (claude_market, codex_market):
                    shutil.copy(REPO / relative, self.root / relative)
                for relative in removed:
                    self.change_json(relative, drop_entry)
                with patch.multiple(validate, **unlisted) if drop_from_list else contextlib.nullcontext():
                    self.check_result(0 if diagnostic == "Validation passed" else 1, diagnostic)

    def add_reference(self, text, relative="references/extra.md"):
        path = self.root / "plugins/company-skills/skills/plain-language" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_reference_to_a_shipped_skill_passes(self):
        self.add_reference(
            "Follow the `rust-security` skill, the `rust-*` skills, `company-skills:golang-practices`, "
            "or `company-skills:rust-*`.\n"
        )
        self.check_result(0, "Validation passed")

    def test_reference_to_an_unshipped_company_skill_fails(self):
        for text, relative in (
            ("Use `company-skills:review-code` if it is installed.\n", "references/extra.md"),
            ("Use company-skills:review-code here.\n", "references/extra.md"),
            ("# see company-skills:review-code\n", "assets/extra.yml"),
            ("# see company-skills:review-code\n", "scripts/extra.py"),
        ):
            with self.subTest(text=text, relative=relative):
                path = self.add_reference(text, relative)
                self.check_result(1, "company-skills does not ship `review-code`")
                path.unlink()

    def test_bare_reference_to_another_plugins_skill_fails(self):
        for text in ("Invoke the `python-pro` skill.\n", "Load the `upstream-*` skills.\n"):
            with self.subTest(text=text):
                self.add_reference(text)
                self.check_result(1, "is not a company-skills skill")

    def test_other_plugins_skill_needs_a_fallback(self):
        for text in (
            "Invoke `mattpocock-skills:tdd` and follow it.\n\n\n\n\nIf mattpocock-skills cannot be loaded, too far.\n",
            "Invoke `superpowers:brainstorming` and follow it.\n",
            "Use `mattpocock-skills:tdd`. PGPORT is not available on Windows.\n",
            "Invoke `mattpocock-skills:tdd`.\nIf it cannot be loaded, work red-green yourself.\n",
        ):
            with self.subTest(text=text):
                self.add_reference(text)
                self.check_result(1, "is another plugin's skill")
        for text in (
            "Invoke `mattpocock-skills:tdd`.\nIf `mattpocock-skills:tdd` cannot be loaded, work red-green yourself.\n",
            "If the superpowers plugin is not installed, skip this.\nInvoke `superpowers:brainstorming`.\n",
            "Run `/differential-review:diff-review` if it is available; otherwise review by hand.\n",
            "Invoke \\`mattpocock-skills:tdd\\`. If the mattpocock-skills plugin is not installed, follow its steps.\n",
        ):
            with self.subTest(text=text):
                self.add_reference(text)
                self.check_result(0, "Validation passed")

    def test_behaviour_cases_and_non_skill_colons_are_ignored(self):
        self.add_reference("Report `path:line`, `file:12` and `localhost:6060`; set key:value.\n")
        self.check_result(0, "Validation passed")
        self.add_reference("Invoke `mattpocock-skills:tdd`.\n", relative="tests/extra.md")
        self.check_result(0, "Validation passed")

    def add_skill_link(self, target):
        path = self.root / "plugins/company-skills/skills/plain-language/SKILL.md"
        path.write_text(path.read_text() + f"\nSee [the link]({target}).\n")

    def test_skill_link_to_a_missing_file_is_left_to_the_link_and_anchor_check(self):
        # remark-validate-links decides whether a link target exists (ADR 0012).
        self.add_skill_link("references/missing.md#nowhere")
        self.check_result(0, "Validation passed")

    def test_skill_link_that_escapes_the_skill_directory_fails(self):
        for target in ("../golang-practices/SKILL.md", "../../../../README.md#license"):
            with self.subTest(target=target):
                shutil.copy(
                    REPO / "plugins/company-skills/skills/plain-language/SKILL.md",
                    self.root / "plugins/company-skills/skills/plain-language/SKILL.md",
                )
                self.add_skill_link(target)
                self.check_result(1, f"plain-language/SKILL.md: reference escapes the skill directory: {target.split('#')[0]}")

    def test_unparsed_catalog_reports_no_missing_bundled_plugins(self):
        for relative in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
            with self.subTest(catalog=relative):
                self.change_json(relative, lambda data: data.update(plugins="not a list"))
                output = io.StringIO()
                with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    result = validate.main()
                self.assertEqual(result, 1, output.getvalue())
                self.assertIn("plugins must be an array", output.getvalue())
                self.assertNotIn("missing from the catalog", output.getvalue())
                shutil.copy(REPO / relative, self.root / relative)

    def test_publisher_required(self):
        for author in (None, {}, {"name": None}, {"name": ""}):
            with self.subTest(author=author):
                self.change_json("plugins/company-skills/plugin.json", lambda data: data.update(author=author))
                self.check_result(1, "author.name is required")


class FrontmatterTests(RepositoryTreeTestCase):
    """SKILL.md frontmatter is read as YAML, the way the hosts read it (ADR 0012)."""

    SKILL = "plugins/company-skills/skills/plain-language/SKILL.md"

    def write_frontmatter(self, frontmatter):
        """Replace plain-language's frontmatter, keeping its instruction body."""
        path = self.root / self.SKILL
        body = path.read_text(encoding="utf-8").split("\n---\n", 1)[1]
        path.write_text(f"---\n{frontmatter}---\n{body}", encoding="utf-8")

    def test_block_description_is_measured_at_its_real_length(self):
        for indicator in (">-", ">", "|", "|-"):
            with self.subTest(indicator=indicator):
                lines = "\n".join("  " + "word " * 20 for _ in range(11))
                self.write_frontmatter(f"name: plain-language\ndescription: {indicator}\n{lines}\n")
                self.check_result(1, f"{self.SKILL}: description must be 1-1024 characters")

    def test_malformed_frontmatter_fails(self):
        for frontmatter, diagnostic in (
            ("name: plain-language\ndescription: Writes prose: plainly.\n", "frontmatter is not valid YAML"),
            ("name: [plain-language\ndescription: Writes prose.\n", "frontmatter is not valid YAML"),
            ("? [name]\n: plain-language\ndescription: Writes prose.\n", "frontmatter is not valid YAML"),
            ("- plain-language\n", "frontmatter must be a YAML mapping"),
            ("", "frontmatter must be a YAML mapping"),
        ):
            with self.subTest(frontmatter=frontmatter):
                self.write_frontmatter(frontmatter)
                self.check_result(1, f"{self.SKILL}: {diagnostic}")

    def test_yaml_error_gives_the_line_number_in_skill_md(self):
        # The description is on line 3 of SKILL.md: line 1 is the opening ---.
        self.write_frontmatter("name: plain-language\ndescription: Writes prose: plainly.\n")
        self.check_result(1, "line 3, column 26")

    def test_merge_key_fails_with_its_own_message(self):
        for frontmatter in (
            "base: &b {name: plain-language}\n<<: *b\ndescription: Writes prose.\n",
            "name: plain-language\ndescription: Writes prose.\nmetadata:\n  <<: {author: example}\n",
        ):
            with self.subTest(frontmatter=frontmatter):
                self.write_frontmatter(frontmatter)
                self.check_result(1, f"{self.SKILL}: frontmatter must not use YAML merge keys (<<)")

    def test_duplicate_key_fails(self):
        self.write_frontmatter("name: plain-language\ndescription: Writes prose.\ndescription: Writes other prose.\n")
        self.check_result(1, f"{self.SKILL}: frontmatter key 'description' is duplicated")

    def test_name_and_description_must_be_strings(self):
        for frontmatter, key in (
            ("name: 2026\ndescription: Writes prose.\n", "name"),
            ("name: [plain-language]\ndescription: Writes prose.\n", "name"),
            ("name: plain-language\ndescription: true\n", "description"),
            ("name: plain-language\ndescription:\n  short: Writes prose.\n", "description"),
        ):
            with self.subTest(frontmatter=frontmatter):
                self.write_frontmatter(frontmatter)
                self.check_result(1, f"{self.SKILL}: frontmatter {key} must be a string")

    def test_missing_name_or_description_is_reported_as_missing(self):
        for frontmatter, key in (
            ("name: plain-language\n", "description"),
            ("description: Writes prose.\n", "name"),
        ):
            with self.subTest(frontmatter=frontmatter):
                self.write_frontmatter(frontmatter)
                self.check_result(1, f"{self.SKILL}: frontmatter {key} is missing")

    def test_optional_keys_must_have_their_types(self):
        for line, diagnostic in (
            ('user-invocable: "false"\n', "frontmatter user-invocable must be true or false"),
            ("disable-model-invocation: 1\n", "frontmatter disable-model-invocation must be true or false"),
            ("metadata: hello\n", "frontmatter metadata must be a mapping of strings to strings"),
            ("metadata:\n  version: 2\n", "frontmatter metadata must be a mapping of strings to strings"),
            ("license: 2026\n", "frontmatter license must be a string"),
            ("compatibility: [python]\n", "frontmatter compatibility must be a string"),
            ("allowed-tools: [Read, Grep]\n", "frontmatter allowed-tools must be a string"),
            ("argument-hint: true\n", "frontmatter argument-hint must be a string"),
        ):
            with self.subTest(line=line):
                self.write_frontmatter(f"name: plain-language\ndescription: Writes prose.\n{line}")
                self.check_result(1, f"{self.SKILL}: {diagnostic}")

    def test_yaml_1_1_booleans_fail(self):
        # PyYAML reads yes, no, on and off as booleans, as YAML 1.1 does; a
        # YAML 1.2 host reads them as strings.
        for value in ("off", "yes", "On", "NO"):
            with self.subTest(value=value):
                self.write_frontmatter(f"name: plain-language\ndescription: Writes prose.\nuser-invocable: {value}\n")
                self.check_result(1, f"{self.SKILL}: frontmatter value {value!r} is a YAML 1.1 boolean")
        for value in ("true", "false", "True", "FALSE"):
            with self.subTest(value=value):
                self.write_frontmatter(f"name: plain-language\ndescription: Writes prose.\nuser-invocable: {value}\n")
                self.check_result(0, "Validation passed")

    def test_blank_description_fails(self):
        for description in ('"   "', '"\\t"', '" \\n "'):
            with self.subTest(description=description):
                self.write_frontmatter(f"name: plain-language\ndescription: {description}\n")
                self.check_result(1, f"{self.SKILL}: description must not be blank")

    def test_comment_in_a_plain_description_fails(self):
        self.write_frontmatter("name: plain-language\ndescription: Fixes issue #12 and more.\n")
        self.check_result(1, f"{self.SKILL}: frontmatter description is cut short by a YAML comment")
        for frontmatter in (
            'name: plain-language\ndescription: "Fixes issue #12 and more."\n',
            "name: plain-language\ndescription: Fixes issue#12 and more.\n",
            "name: plain-language\ndescription: >-\n  Fixes issue #12 and more.\n",
        ):
            with self.subTest(frontmatter=frontmatter):
                self.write_frontmatter(frontmatter)
                self.check_result(0, "Validation passed")

    def test_comment_in_any_plain_frontmatter_value_fails(self):
        for frontmatter, key in (
            ("name: plain-language\ndescription: Writes prose.\nargument-hint: PR #123\n", "argument-hint"),
            ("name: plain-language\ndescription: Writes prose.\nlicense: MIT #see NOTICE\n", "license"),
            ("name: plain-language\ndescription: Writes prose.\ncompatibility: Python 3 #or later\n", "compatibility"),
            ("name: plain-language\ndescription: Writes prose.\nallowed-tools: Read #Grep\n", "allowed-tools"),
            ("name: plain-language\ndescription: Writes prose.\nmetadata:\n  author: Team #4\n", "metadata.author"),
        ):
            with self.subTest(key=key):
                self.write_frontmatter(frontmatter)
                self.check_result(1, f"{self.SKILL}: frontmatter {key} is cut short by a YAML comment (' #')")
        self.write_frontmatter('name: plain-language\ndescription: Writes prose.\nargument-hint: "PR #123"\n')
        self.check_result(0, "Validation passed")

    def test_frontmatter_is_parsed_with_its_own_line_endings(self):
        # str.splitlines() breaks lines at characters YAML does not, such as a vertical tab; PyYAML rejects these
        # characters in the file's own text, so the validator must too.
        for separator in ("\x0b", "\x0c", "\x1c"):
            with self.subTest(separator=repr(separator)):
                self.write_frontmatter(f"name: plain-language\ndescription: Writes{separator}  prose.\n  More.\n")
                self.check_result(1, f"{self.SKILL}: frontmatter is not valid YAML")

    def test_indented_dashes_do_not_close_the_frontmatter(self):
        self.write_frontmatter("name: plain-language\ndescription: |\n  Writes prose.\n  ---\n  More prose.\nfoo: bar\n")
        self.check_result(1, f"{self.SKILL}: frontmatter key 'foo' is not allowed")

    def test_closing_delimiter_may_have_trailing_spaces(self):
        path = self.root / self.SKILL
        body = path.read_text(encoding="utf-8").split("\n---\n", 1)[1]
        path.write_text(f"--- \nname: plain-language\ndescription: Writes prose.\n---\t\n{body}", encoding="utf-8")
        self.check_result(0, "Validation passed")

    def test_key_outside_the_allowed_list_fails(self):
        for key in ("desciption", "model", "version"):
            with self.subTest(key=key):
                self.write_frontmatter(f"name: plain-language\ndescription: Writes prose.\n{key}: x\n")
                self.check_result(
                    1,
                    f"{self.SKILL}: frontmatter key '{key}' is not allowed; the allowed keys are allowed-tools, "
                    "argument-hint, compatibility, description, disable-model-invocation, license, metadata, name, "
                    "user-invocable (ADR 0012)",
                )

    def test_skill_using_all_nine_allowed_keys_passes(self):
        self.write_frontmatter(
            "name: plain-language\n"
            "description: >-\n"
            "  Writes, rewrites, and reviews prose in plain language.\n"
            "  Use when writing a document for people to read.\n"
            "license: Apache-2.0\n"
            "compatibility: Needs Python 3.\n"
            "metadata:\n"
            "  author: example\n"
            "allowed-tools: Read Grep\n"
            'argument-hint: "[file]"\n'
            "user-invocable: true\n"
            "disable-model-invocation: false\n"
        )
        self.check_result(0, "Validation passed")

    def test_name_and_description_rules_run_on_parsed_values(self):
        for frontmatter, diagnostic in (
            ('name: "plain-language-claude"\ndescription: Writes prose.\n', "name must not contain reserved words"),
            ("name: 'Plain_Language'\ndescription: Writes prose.\n", "name must be 1-64 lowercase letters"),
            ('name: "other-skill"\ndescription: Writes prose.\n', "frontmatter name must match the directory"),
            ("name: plain-language\ndescription: >-\n  Writes <b>prose</b>.\n", "name and description must not contain XML tags"),
            ('name: plain-language\ndescription: ""\n', "description must be 1-1024 characters"),
        ):
            with self.subTest(frontmatter=frontmatter):
                self.write_frontmatter(frontmatter)
                self.check_result(1, f"{self.SKILL}: {diagnostic}")
        self.write_frontmatter('name: "plain-language"\ndescription: "Writes prose: plainly."\n')
        self.check_result(0, "Validation passed")


class MissingPyYAMLTests(unittest.TestCase):
    def test_validator_says_how_to_install_pyyaml(self):
        # A None entry in sys.modules makes `import yaml` raise ImportError.
        code = (
            "import runpy, sys; sys.modules['yaml'] = None; "
            f"runpy.run_path({str(REPO / 'scripts/validate.py')!r}, run_name='__main__')"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("needs PyYAML", result.stderr)
        # CI's install line is the pin; the validator's hint and CONTRIBUTING.md must name the same version.
        workflow = (REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8")
        pins = re.findall(r"pip install (pyyaml==\S+)", workflow)
        self.assertEqual(len(pins), 1, f"expected one PyYAML install in validate.yml, found {pins}")
        self.assertIn(f"pip install {pins[0]}", result.stderr)
        contributing = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"pyyaml==\S+", contributing), [pins[0]], "CONTRIBUTING.md must pin CI's PyYAML")


class LicenseDeclarationTests(unittest.TestCase):
    # plain-language ships Apache-2.0 code and OGL-UK-3.0 content
    # (skills/plain-language/LICENSE and NOTICE); the rest of the plugin is MIT.
    BUNDLED = ("MIT", "Apache-2.0", "OGL-UK-3.0")

    def test_manifests_declare_every_bundled_license(self):
        for relative in ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
            license_value = json.loads((REPO / "plugins/company-skills" / relative).read_text())["license"]
            identifiers = set(license_value.replace("(", " ").replace(")", " ").split())
            for spdx in self.BUNDLED:
                with self.subTest(manifest=relative, spdx=spdx):
                    self.assertIn(spdx, identifiers, f"{relative} license is {license_value!r}")

    def test_readme_license_section_names_every_bundled_license(self):
        readme = (REPO / "README.md").read_text()
        section = readme.split("\n## License\n", 1)[1].split("\n## ", 1)[0]
        for name in ("MIT", "Apache", "Open Government Licence"):
            with self.subTest(name=name):
                self.assertIn(name, section)


def readme_section(heading):
    readme = (REPO / "README.md").read_text()
    return readme.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


class ReadmeSkillListTests(unittest.TestCase):
    # AGENTS.md: a published skill is done when the README is current for both hosts.
    def test_readme_lists_every_published_skill(self):
        section = readme_section("Available skills")
        for skill in sorted(path.name for path in (REPO / "plugins/company-skills/skills").iterdir() if path.is_dir()):
            with self.subTest(skill=skill):
                self.assertIn(f"| `{skill}` |", section)


class ReplacedUpstreamPluginTests(unittest.TestCase):
    # Each bundled upstream plugin that company-skills' own language skills replaced.
    REPLACED = {"golang-pro": ("golang-practices", "golang-review"), "python-pro": ("python-practices", "python-review")}

    def test_replaced_plugin_is_in_no_catalog_or_bundled_list(self):
        for relative in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
            names = [entry["name"] for entry in json.loads((REPO / relative).read_text())["plugins"]]
            for plugin in self.REPLACED:
                with self.subTest(catalog=relative, plugin=plugin):
                    self.assertNotIn(plugin, names)
        for plugin in self.REPLACED:
            with self.subTest(plugin=plugin):
                self.assertNotIn(plugin, validate.CLAUDE_BUNDLED_PLUGINS | validate.CODEX_BUNDLED_PLUGINS)

    def test_readme_tells_users_to_uninstall_a_replaced_plugin_and_never_to_install_it(self):
        readme = (REPO / "README.md").read_text()
        bundled = readme_section("Bundled language practice skills")
        for plugin, replacements in self.REPLACED.items():
            with self.subTest(plugin=plugin):
                for verb in ("install", "update"):
                    command = f"claude plugin {verb} {plugin}@company"
                    self.assertFalse(command in readme, f"README still says {command!r}")
                self.assertNotIn(f"| `{plugin}` |", bundled)
                self.assertIn(f"claude plugin uninstall {plugin}@company", bundled)
                for skill in replacements:
                    self.assertIn(f"`{skill}`", bundled)

    def test_replaced_plugin_note_says_prune_is_blocked_until_it_is_uninstalled(self):
        # A replaced plugin left installed fails to load, and then `claude plugin prune` removes nothing.
        bundled = readme_section("Bundled language practice skills")
        for plugin in self.REPLACED:
            with self.subTest(plugin=plugin):
                notes = [p for p in bundled.split("\n\n") if f"Plugin {plugin} not found in marketplace company" in p]
                self.assertEqual(len(notes), 1, f"no single uninstall note for {plugin}")
                self.assertIn("cannot determine orphans", notes[0])

    def test_python_pro_note_covers_installs_made_as_a_dependency(self):
        # company-skills 0.12.0 to 0.18.0 installed python-pro as a dependency, so users who never chose it have it.
        bundled = readme_section("Bundled language practice skills")
        note = next(p for p in bundled.split("\n\n") if "Plugin python-pro not found in marketplace company" in p)
        self.assertIn("0.12.0 to 0.18.0", note)
        self.assertNotIn("because you installed it by name", note)
        update = next(p for p in (REPO / "README.md").read_text().split("\n\n") if p.startswith("Updating from 0.12.0 to 0.18.0"))
        self.assertIn("`python-pro`", update, "the prune paragraph must say python-pro cannot be kept")


if __name__ == "__main__":
    unittest.main()
