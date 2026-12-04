"""Tests that the Rust check suite gates pull requests in .github/workflows/validate.yml.

The suite and its pinned versions are listed in rust-practices' references/checks.md. These tests check that each suite
check is in place over the rust-practices examples workspace, and that each pinned version matches that list. The checks
every language shares come from language_drift.DriftTests; the rest are Rust's own. None of them runs cargo or rustup.
"""

import ast
import re
import shlex
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

import language_drift


REPO = language_drift.REPO
PRACTICES = REPO / "plugins/company-skills/skills/rust-practices"
CHECKS = PRACTICES / "references/checks.md"
EXAMPLES = "plugins/company-skills/skills/rust-practices/examples"
FUZZ = f"{EXAMPLES}/fuzz"
WORKFLOW = language_drift.yaml.safe_load((REPO / ".github/workflows/validate.yml").read_text(encoding="utf-8"))
SUITE_JOB = "rust-check-suite"
SUITE = WORKFLOW["jobs"].get(SUITE_JOB, {"steps": []})
STEPS = SUITE["steps"]
PINS = {tool: pin.version for tool, pin in language_drift.read_pins(CHECKS).items()}
# The toolchains and their components, read with the shared parser from the `## Toolchains` table.
TOOLCHAINS = language_drift.read_pins(CHECKS, "Toolchains")
# The suite's tools that are not part of a toolchain, each pinned in the workflow.
SUITE_TOOLS = {"cargo-nextest", "cargo-llvm-cov", "cargo-deny", "cargo-shear", "cargo-fuzz", "semgrep"}
# The components the stable toolchain gives the suite. They float with it.
STABLE_COMPONENTS = {"rustfmt", "clippy", "llvm-tools"}
SEMGREP_UNSAFE_RULE = "rust.lang.security.unsafe-usage.unsafe-usage"


def commands_in(directory=EXAMPLES):
    return [command for cwd, command in language_drift.run_lines(WORKFLOW, SUITE_JOB) if cwd == directory]


def steps_running(pattern):
    """Return each step with a command line, in any directory, that matches pattern."""
    return [
        step
        for step in STEPS
        if any(re.search(pattern, line) for line in language_drift.shell_lines(step.get("run") or ""))
    ]


def denies_warnings(step):
    """Report whether step makes warnings errors in one of the ways checks.md accepts.

    `-D warnings` on the command line or in RUSTFLAGS or RUSTDOCFLAGS, CARGO_BUILD_WARNINGS=deny, or
    `[build] warnings = "deny"` in the examples workspace's .cargo/config.toml.
    """
    env = step.get("env") or {}
    commands = [shlex.split(line) for line in language_drift.shell_lines(step.get("run") or "")]
    if len(commands) != 1 or commands[0][:2] not in (["cargo", "clippy"], ["cargo", "doc"]):
        return False
    command = commands[0]
    flag_env = "RUSTDOCFLAGS" if command[1] == "doc" else "RUSTFLAGS"
    flags = shlex.split(str(env.get(flag_env, "")))
    if "--" in command:
        flags += command[command.index("--") + 1:]
    if any(flag.startswith(("-A", "--allow", "--cap-lints")) for flag in flags):
        return False
    if "CARGO_BUILD_WARNINGS" in env:
        return env["CARGO_BUILD_WARNINGS"] == "deny"
    if re.search(r"(?:^| )-D ?warnings(?: |$)", " ".join(flags)):
        return True
    config = REPO / EXAMPLES / ".cargo/config.toml"
    if config.is_file():
        return tomllib.loads(config.read_text(encoding="utf-8")).get("build", {}).get("warnings") == "deny"
    return False


def workspace_roots():
    """Return each directory, relative to the repository, whose Cargo.toml declares a [workspace]."""
    roots = set()
    for manifest in REPO.rglob("Cargo.toml"):
        parts = manifest.relative_to(REPO).parts
        if "target" in parts or ".git" in parts or ("tests", "fixtures") in zip(parts, parts[1:]):
            continue
        if "workspace" in tomllib.loads(manifest.read_text(encoding="utf-8")):
            roots.add(manifest.parent.relative_to(REPO).as_posix())
    return roots


def crates_with_unsafe():
    """Return the name of each examples crate whose source uses the `unsafe` keyword."""
    names = set()
    root = REPO / EXAMPLES
    workspace = tomllib.loads((root / "Cargo.toml").read_text())["workspace"]
    members = {path for pattern in workspace["members"] for path in root.glob(pattern)}
    excluded = {path for pattern in workspace.get("exclude", []) for path in root.glob(pattern)}
    for member in members - excluded:
        manifest = member / "Cargo.toml"
        sources = (manifest.parent / "src").rglob("*.rs")
        if any(re.search(r"\bunsafe\b", path.read_text(encoding="utf-8")) for path in sources):
            names.add(tomllib.loads(manifest.read_text(encoding="utf-8"))["package"]["name"])
    return names


class RustWorkflowInputsTests(unittest.TestCase):
    def test_clippy_warning_settings(self):
        command = "cargo clippy --workspace --all-targets --all-features --locked"
        for env, suffix, expected in (
            ({"CARGO_BUILD_WARNINGS": "deny"}, "", True),
            ({}, " -- -D warnings", True),
            ({"RUSTFLAGS": "-Dwarnings"}, "", True),
            ({"CARGO_BUILD_WARNINGS": "deny"}, " -- -A warnings", False),
            ({}, " # not -D warnings", False),
            ({"RUSTDOCFLAGS": "-Dwarnings"}, "", False),
            ({}, "", False),
        ):
            with self.subTest(env=env, suffix=suffix):
                self.assertEqual(denies_warnings({"run": command + suffix, "env": env}), expected)

    def test_discovers_nested_members_and_skips_excluded_crates(self):
        with tempfile.TemporaryDirectory() as tmp, patch(__name__ + ".REPO", Path(tmp)):
            root = Path(tmp) / EXAMPLES
            root.mkdir(parents=True)
            (root / "Cargo.toml").write_text('[workspace]\nmembers=["crates/*"]\nexclude=["crates/skipped"]')
            for name in ("included", "skipped"):
                crate = root / "crates" / name
                (crate / "src").mkdir(parents=True)
                (crate / "Cargo.toml").write_text(f'[package]\nname="{name}"')
                (crate / "src/lib.rs").write_text("pub unsafe fn read() {}")
            self.assertEqual(crates_with_unsafe(), {"included"})

    def test_miri_requires_the_exact_package(self):
        step = next(s for s in STEPS if s.get("name") == "Miri")
        wrong_package = step["run"].replace("--package unsafe-and-ffi", "--package unsafe-and-ffi-extra")
        with patch.dict(step, run=wrong_package):
            case = CheckSuiteWorkflowTests("test_runs_miri_over_every_crate_with_unsafe")
            result = unittest.TestResult()
            case.run(result)
            self.assertTrue(result.failures, "a different package must fail the Miri check")

    def test_fixture_manifests_are_excluded_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp, patch(__name__ + ".REPO", Path(tmp)):
            fixture = Path(tmp) / "review/tests/fixtures/broken"
            fixture.mkdir(parents=True)
            (fixture / "Cargo.toml").write_text("[workspace")
            try:
                roots = workspace_roots()
            except tomllib.TOMLDecodeError:
                self.fail("workspace discovery parsed an excluded fixture")
            self.assertEqual(roots, set())


class CheckSuiteWorkflowTests(language_drift.DriftTests, unittest.TestCase):
    CHECKS = CHECKS
    JOB = SUITE_JOB

    def assertRuns(self, pattern, directory=EXAMPLES):
        commands = commands_in(directory)
        self.assertTrue(
            any(re.search(pattern, command) for command in commands),
            f"no step in {directory} runs {pattern!r}; steps there run: {commands}",
        )

    # DriftTests checks that the suite runs on every pull request with no filter or job condition, that no job, step
    # or default sets continue-on-error, a condition or a shell, and that a step pins each tool at its version.

    def test_the_job_exists(self):
        self.assertIn(SUITE_JOB, WORKFLOW["jobs"])

    def test_no_check_may_fail_without_failing_the_job(self):
        super().test_no_check_may_fail_without_failing_the_job()
        # Rust's suite also sets no defaults but the examples workspace's working directory.
        self.assertNotIn("defaults", WORKFLOW)
        self.assertEqual(SUITE["defaults"], {"run": {"working-directory": EXAMPLES}})

    def test_reference_pins_every_suite_tool(self):
        self.assertEqual(set(PINS), SUITE_TOOLS)

    def test_the_stable_components_float(self):
        stable = {tool for tool, pin in TOOLCHAINS.items() if pin.version == "stable"}
        self.assertEqual(stable, STABLE_COMPONENTS)

    def test_one_dated_nightly(self):
        nightlies = {pin.version for pin in TOOLCHAINS.values() if pin.version != "stable"}
        self.assertEqual(len(nightlies), 1, f"want one dated nightly, found {nightlies}")
        self.assertRegex(next(iter(nightlies)), r"^nightly-\d{4}-\d{2}-\d{2}$")

    def test_installs_each_toolchain_with_its_components(self):
        for tool, pin in TOOLCHAINS.items():
            with self.subTest(tool=tool):
                installs = [
                    line
                    for line in commands_in()
                    if re.match(rf"rustup toolchain install {re.escape(pin.version)} --profile minimal\b", line)
                ]
                self.assertEqual(len(installs), 1, f"want one install of {pin.version}, found {installs}")
                components = re.search(r"--component (\S+)", installs[0])
                self.assertIsNotNone(components, installs[0])
                self.assertIn(pin.package, components.group(1).split(","))

    def test_miri_has_the_rust_source(self):
        nightly = TOOLCHAINS["miri"].version
        self.assertRuns(rf"^rustup toolchain install {re.escape(nightly)} --profile minimal --component \S*rust-src")

    def test_makes_the_latest_stable_toolchain_the_default(self):
        self.assertRuns(r"^rustup default stable$")

    def test_formats_with_rustfmt(self):
        self.assertRuns(r"^cargo fmt --all --check$")

    def test_lints_with_clippy_and_warnings_as_errors(self):
        pattern = r"^cargo clippy --workspace --all-targets --all-features --locked(?: -- -D ?warnings)?$"
        self.assertRuns(pattern)
        for step in steps_running(pattern):
            with self.subTest(step=language_drift.step_label(step)):
                self.assertTrue(denies_warnings(step), "clippy must fail on warnings")

    def test_runs_the_tests_with_nextest_under_coverage_and_no_threshold(self):
        self.assertRuns(r"^cargo llvm-cov nextest --workspace --all-features --locked$")
        self.assertNotRegex(language_drift.yaml.safe_dump(SUITE), r"fail-under|fail-uncovered")

    def test_runs_the_doctests(self):
        # nextest does not run doctests, so they run on their own.
        self.assertRuns(r"^cargo test --doc --workspace --all-features --locked$")

    def test_builds_the_docs_with_warnings_as_errors(self):
        pattern = r"^cargo doc --workspace --no-deps --all-features --locked$"
        self.assertRuns(pattern)
        for step in steps_running(pattern):
            with self.subTest(step=language_drift.step_label(step)):
                self.assertTrue(denies_warnings(step), "rustdoc must fail on warnings")

    def test_runs_all_four_cargo_deny_checks_from_the_template(self):
        # No check is named after `check`, so cargo-deny runs advisories, bans, licenses and sources.
        self.assertRuns(r"^cargo deny --all-features --locked --config \.\./assets/deny\.toml check$")

    def test_finds_unused_dependencies_with_cargo_shear(self):
        self.assertRuns(r"^cargo shear$")

    def test_replays_the_fuzz_corpus_once_on_the_dated_nightly(self):
        nightly = re.escape(TOOLCHAINS["miri"].version)
        replay = next(step["run"] for step in STEPS if step.get("name") == "Fuzz corpus replay")
        preflight = f"cargo +{TOOLCHAINS['miri'].version} metadata --locked --manifest-path fuzz/Cargo.toml"
        self.assertIn(preflight, replay)
        self.assertLess(replay.index(preflight), replay.index("fuzz list"))
        self.assertRuns(
            rf'cargo \+{nightly} fuzz run "\$target" "fuzz/corpus/\$target" -- -runs=0\b'
        )
        self.assertRuns(rf"cargo \+{nightly} fuzz list\b")

    def test_runs_miri_over_every_crate_with_unsafe(self):
        crates = crates_with_unsafe()
        self.assertTrue(crates, "no examples crate uses unsafe, so the Miri check has nothing to cover")
        nightly = re.escape(TOOLCHAINS["miri"].version)
        miri = steps_running(rf"^cargo \+{nightly} miri test\b")
        self.assertEqual(len(miri), 1, "want one Miri step")
        self.assertEqual((miri[0].get("env") or {}).get("MIRIFLAGS"), "-Zmiri-strict-provenance")
        line = next(
            line for line in language_drift.shell_lines(miri[0]["run"]) if re.search(r"\bmiri test\b", line)
        )
        self.assertRegex(line, r"--locked\b")
        args = shlex.split(line)
        packages = {value for flag, value in zip(args, args[1:]) if flag in {"--package", "-p"}}
        self.assertLessEqual(crates, packages)

    def test_builds_and_tests_on_the_declared_rust_version(self):
        workspace = tomllib.loads((REPO / EXAMPLES / "Cargo.toml").read_text(encoding="utf-8"))
        version = workspace["workspace"]["package"]["rust-version"]
        self.assertRuns(rf"^rustup toolchain install {re.escape(version)} --profile minimal$")
        self.assertRuns(rf"^cargo \+{re.escape(version)} test --workspace --all-features --locked$")

    def test_semgrep_runs_from_the_pinned_image(self):
        scan = next(step for step in STEPS if step.get("name") == "semgrep")
        self.assertEqual(scan["env"]["SEMGREP_PIN"], f"semgrep=={PINS['semgrep']}")
        self.assertRegex(scan["env"]["SEMGREP_DIGEST"], r"^sha256:[0-9a-f]{64}$")
        self.assertIn('image="semgrep/semgrep:${version}@${SEMGREP_DIGEST}"', scan["run"])
        self.assertIn('test "$(docker run --rm "$image" semgrep --version)" = "$version"', scan["run"])

    def test_detached_fuzz_workspace_does_not_claim_a_stable_rust_version(self):
        fuzz = tomllib.loads((REPO / FUZZ / "Cargo.toml").read_text(encoding="utf-8"))
        self.assertNotIn("rust-version", fuzz["package"], "a declared MSRV needs a check in this workspace")

    def test_semgrep_runs_p_rust_and_the_local_rules_at_the_pinned_version(self):
        self.assertRuns(r"if \[ -d \.semgrep \]; then .*--config \.semgrep", directory=".")
        self.assertRuns(
            r'^docker run --rm --volume "\$PWD:/src:ro" --workdir /src "\$image" '
            rf'semgrep scan --config p/rust --exclude-rule {re.escape(SEMGREP_UNSAFE_RULE)} '
            rf'"\$\{{local_rules\[@\]\}}" --error --metrics=off {EXAMPLES}$',
            directory=".",
        )

    def test_checks_md_says_why_semgrep_leaves_out_the_unsafe_rule(self):
        self.assertIn(f"--exclude-rule {SEMGREP_UNSAFE_RULE}", CHECKS.read_text(encoding="utf-8"))

    def test_semgrep_pin_is_the_one_every_language_shares(self):
        go = language_drift.read_pins(REPO / "plugins/company-skills/skills/golang-practices/references/checks.md")
        self.assertEqual(PINS["semgrep"], go["semgrep"].version)

    def test_installs_the_prebuilt_tools_with_checksums_and_no_fallback(self):
        install = [step for step in STEPS if step.get("uses", "").startswith("taiki-e/install-action@")]
        self.assertEqual(len(install), 1)
        tools = install[0]["with"]["tool"].split(",")
        self.assertEqual(
            sorted(tools),
            sorted(f"{tool}@{PINS[tool]}" for tool in ("cargo-nextest", "cargo-llvm-cov", "cargo-deny", "cargo-shear")),
        )
        # With no fallback, a tool the action has no checksum-verified binary for fails the step, rather than being
        # built from source with cargo install.
        self.assertEqual(install[0]["with"].get("fallback"), "none")

    def test_covers_every_cargo_workspace(self):
        # The checks run over the examples workspace and its detached fuzz workspace only, so a workspace anywhere else
        # would go unchecked. Fixtures with planted defects, which a later rust-review ticket adds under its
        # tests/fixtures/, are left out.
        self.assertEqual(workspace_roots(), {EXAMPLES, FUZZ})

    def test_checks_the_detached_fuzz_workspace_too(self):
        # A detached workspace has its own Cargo.lock, so the examples workspace's checks do not reach it. Its targets
        # are no_main binaries with tests, doctests and docs turned off, which leaves these checks to run there.
        self.assertRuns(r"^cargo fmt --all --check$", directory=FUZZ)
        self.assertRuns(r"^cargo deny --all-features --locked --config \.\./\.\./assets/deny\.toml check$", directory=FUZZ)
        self.assertRuns(r"^cargo shear$", directory=FUZZ)
        pattern = r"^cargo clippy --workspace --all-targets --all-features --locked(?: -- -D ?warnings)?$"
        self.assertRuns(pattern, directory=FUZZ)
        for step in steps_running(pattern):
            with self.subTest(step=language_drift.step_label(step)):
                self.assertTrue(denies_warnings(step), "clippy must fail on warnings")

    def test_imports_no_other_languages_drift_test(self):
        # The shared helper is the only test module this one may import: a helper another language's drift test
        # defines belongs in language_drift.py.
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module)
        local = {path.stem for path in Path(__file__).parent.glob("*.py")}
        self.assertEqual(imported & local, {"language_drift"})


if __name__ == "__main__":
    unittest.main()
