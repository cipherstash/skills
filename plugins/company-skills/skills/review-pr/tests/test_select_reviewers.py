"""Tests for scripts/select_reviewers.py, the fixed mapping from changed paths to reviewers.

Run: python3 -m unittest discover -s <skill>/tests
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "select_reviewers.py"


def run(paths, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *args],
        input="\n".join(paths) + "\n",
        capture_output=True,
        text=True,
    )


def select(*paths: str, args=()) -> dict:
    out = run(paths, *args)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


def dimensions(result: dict) -> list[str]:
    return [r["dimension"] for r in result["reviewers"]]


class AlwaysPicked(unittest.TestCase):
    def test_a_docs_change_gets_correctness_and_spec_only(self):
        result = select("README.md", "docs/guide.md")
        self.assertEqual(dimensions(result), ["correctness", "spec"])


class LanguageReviewers(unittest.TestCase):
    def test_a_mixed_language_change_gets_one_reviewer_per_language(self):
        result = select("cmd/main.go", "web/src/app.tsx", "tools/gen.py", "README.md")
        langs = {r["dimension"]: r for r in result["reviewers"] if "skill" in r}
        self.assertEqual(sorted(langs), ["go", "python", "typescript"])
        self.assertEqual(langs["go"]["skill"], "golang-review")
        self.assertEqual(langs["typescript"]["skill"], "typescript-review")
        self.assertEqual(langs["python"]["skill"], "generic-review")
        self.assertEqual(langs["go"]["paths"], ["cmd/main.go"])

    def test_manifests_and_javascript_map_to_their_language(self):
        result = select("go.mod", "Cargo.lock", "lib/util.mjs", "package.json")
        langs = {r["dimension"]: r["paths"] for r in result["reviewers"] if "skill" in r}
        self.assertEqual(langs, {"go": ["go.mod"], "rust": ["Cargo.lock"], "typescript": ["lib/util.mjs", "package.json"]})

    def test_language_reviewers_follow_correctness_and_spec_in_a_fixed_order(self):
        a = dimensions(select("a.rs", "b.go"))
        b = dimensions(select("b.go", "a.rs"))
        self.assertEqual(a, b)
        self.assertEqual(a[:2], ["correctness", "spec"])


class SecurityReviewer(unittest.TestCase):
    def security(self, *paths):
        return next((r for r in select(*paths)["reviewers"] if r["dimension"] == "security"), None)

    def test_mapped_security_paths_pick_the_security_reviewer(self):
        cases = [
            "src/auth/login.ts",
            "pkg/crypto/aead.go",
            "internal/secrets.rs",
            "app/authMiddleware.ts",
            "lib/jwt_verify.py",
            ".github/workflows/ci.yml",
            "deploy/Dockerfile",
            ".env.example",
            "iam/policy.json",
        ]
        for path in cases:
            with self.subTest(path=path):
                found = self.security(path)
                self.assertIsNotNone(found)
                self.assertEqual(found["paths"], [path])

    def test_dependency_changes_pick_the_security_reviewer(self):
        for path in ("go.sum", "web/package-lock.json", "Cargo.lock", "uv.lock"):
            with self.subTest(path=path):
                self.assertIsNotNone(self.security(path))

    def test_every_language_manifest_picks_both_its_language_and_security(self):
        cases = {
            "go.work": "go",
            "pnpm-workspace.yaml": "typescript",
            "setup.py": "python",
            "poetry.lock": "python",
            "requirements-dev.txt": "python",
            "Pipfile.lock": "python",
        }
        for path, lang in cases.items():
            with self.subTest(path=path):
                self.assertEqual(dimensions(select(path))[2:], [lang, "security"])

    def test_registry_and_toolchain_files_pick_their_language_and_security(self):
        cases = {
            ".cargo/config.toml": "rust",
            "crates/x/.cargo/config": "rust",
            "deny.toml": "rust",
            "rust-toolchain.toml": "rust",
            "rust-toolchain": "rust",
            "supply-chain/audits.toml": "rust",
            ".npmrc": "typescript",
            "web/.yarnrc.yml": "typescript",
            "bun.lock": "typescript",
            "bun.lockb": "typescript",
            "go.work.sum": "go",
        }
        for path, lang in cases.items():
            with self.subTest(path=path):
                self.assertEqual(dimensions(select(path))[2:], [lang, "security"])

    def test_a_config_file_outside_a_registry_directory_picks_nothing(self):
        self.assertEqual(dimensions(select("app/config.toml", "docs/supply-chain.md")), ["correctness", "spec"])

    def test_a_leading_acronym_splits_from_the_next_word(self):
        for path in ("src/JWTVerifier.ts", "cmd/TLSConfig.go", "app/OIDCProvider.ts", "web/CSRFGuard.tsx"):
            with self.subTest(path=path):
                self.assertIsNotNone(self.security(path))

    def test_word_forms_and_crypto_terms_pick_the_security_reviewer(self):
        cases = [
            "src/authentication/checker.go",
            "src/authorization.go",
            "src/encrypted_store.rs",
            "src/signer.rs",
            "src/oauth2.ts",
            "vitaminc-aead/src/lib.rs",
            "packages/zerokms-keyset/src/lib.rs",
            "src/nonce.rs",
            "src/hkdf.rs",
            "src/aes_gcm.rs",
            "src/apiKey.ts",
            "src/bearer.go",
            "src/pkce.ts",
            "src/zeroize.rs",
        ]
        for path in cases:
            with self.subTest(path=path):
                self.assertIsNotNone(self.security(path))

    def test_ordinary_paths_do_not(self):
        for path in (
            "src/keyboard.ts",
            "docs/authors.md",
            "pkg/tokenizer/lex.go",
            "README.md",
            "src/signal.ts",
            "src/signup_form.tsx",
            "docs/design.md",
        ):
            with self.subTest(path=path):
                self.assertIsNone(self.security(path))

    def test_security_comes_last(self):
        self.assertEqual(dimensions(select("src/auth/login.go")), ["correctness", "spec", "go", "security"])


class AddAndOnly(unittest.TestCase):
    def test_the_scope_agent_adds_a_reviewer_with_its_reason(self):
        result = select("src/billing.go", args=["--add", "security=stores card numbers"])
        sec = result["reviewers"][-1]
        self.assertEqual(sec["dimension"], "security")
        self.assertEqual(sec["reason"], "added: stores card numbers")

    def test_an_addition_never_drops_or_duplicates_a_mapped_reviewer(self):
        result = select("src/auth.go", args=["--add", "security=again", "--add", "python=generated stubs"])
        self.assertEqual(dimensions(result), ["correctness", "spec", "go", "python", "security"])
        self.assertEqual(result["reviewers"][-1]["reason"], "the change touches mapped security paths; scope: again")
        self.assertEqual(result["reviewers"][3]["skill"], "generic-review")

    def test_scope_evidence_accompanies_mapped_python_paths(self):
        result = select("app.py", "deploy.sh", args=["--add", "python=deploy.sh:12", "--only", "python"])
        self.assertEqual(dimensions(result), ["python"])
        reviewer = result["reviewers"][0]
        self.assertEqual(reviewer["paths"], ["app.py"])
        self.assertEqual(reviewer["reason"], "the change touches python files; scope: deploy.sh:12")

    def test_reviewer_names_are_case_insensitive(self):
        result = select("a.go", args=["--add", "Security=reason", "--only", "GO,security"])
        self.assertEqual(dimensions(result), ["go", "security"])

    def test_an_addition_needs_a_reason_and_a_known_dimension(self):
        self.assertNotEqual(run(["a.go"], "--add", "security").returncode, 0)
        self.assertNotEqual(run(["a.go"], "--add", "security=").returncode, 0)
        self.assertNotEqual(run(["a.go"], "--add", "style=because").returncode, 0)

    def test_only_keeps_the_named_reviewers_and_lists_every_one_left_out(self):
        result = select("src/auth.go", "web/a.ts", args=["--only", "correctness,go"])
        self.assertEqual(dimensions(result), ["correctness", "go"])
        self.assertEqual([e["dimension"] for e in result["excluded"]], ["spec", "typescript", "security"])
        self.assertTrue(all(e["excluded_by"] == "only" for e in result["excluded"]))

    def test_scope_adds_independent_generic_languages_without_overriding_specialists(self):
        result = select(
            "app.js", "main.go", "lib.rs", "uv.lock", "deploy", "schema.sql", "main.tf",
            args=[
                "--add", "generic-shell=deploy:1", "--add", "generic-sql=schema.sql:1",
                "--add", "generic-hcl=main.tf:1", "--add", "generic-sql=schema.sql:2",
            ],
        )
        reviewers = {reviewer["dimension"]: reviewer for reviewer in result["reviewers"]}
        self.assertEqual(
            list(reviewers),
            ["correctness", "spec", "go", "typescript", "python", "rust",
             "generic-hcl", "generic-shell", "generic-sql", "security"],
        )
        for dimension, language in (("python", "python"), ("generic-sql", "sql"),
                                    ("generic-shell", "shell"), ("generic-hcl", "hcl")):
            self.assertEqual(reviewers[dimension]["skill"], "generic-review")
            self.assertEqual(reviewers[dimension]["language"], language)
        self.assertEqual(reviewers["generic-sql"]["reason"], "added: schema.sql:1; schema.sql:2")

    def test_only_filters_generic_languages_after_scope(self):
        result = select("app.py", args=["--add", "generic-sql=schema.sql:1",
                                       "--only", "generic-sql,generic-kotlin"])
        self.assertEqual(dimensions(result), ["generic-sql"])
        self.assertEqual(result["only_not_picked"], ["generic-kotlin"])
        self.assertEqual([entry["dimension"] for entry in result["excluded"]],
                         ["correctness", "spec", "python"])

    def test_only_python_keeps_generic_python_assignment(self):
        result = select("setup.py", args=["--only", "python"])
        self.assertEqual(dimensions(result), ["python"])
        self.assertEqual(result["reviewers"][0]["skill"], "generic-review")
        self.assertEqual(result["reviewers"][0]["language"], "python")
        self.assertEqual([entry["dimension"] for entry in result["excluded"]],
                         ["correctness", "spec", "security"])

    def test_generic_dimensions_cannot_duplicate_existing_language_routes(self):
        for dimension in ("generic-go", "generic-rust", "generic-typescript",
                          "generic-javascript", "generic-python", "generic-",
                          "generic-golang", "generic-js", "generic-py",
                          "generic-ts", "generic-security", "generic-spec", "generic-correctness"):
            with self.subTest(dimension=dimension):
                self.assertEqual(run(["a.go"], "--add", f"{dimension}=reason").returncode, 2)
                self.assertEqual(run(["a.go"], "--only", f"correctness,{dimension}").returncode, 2)

    def test_only_applies_after_additions(self):
        result = select("a.go", args=["--add", "security=reason", "--only", "go"])
        self.assertEqual([e["dimension"] for e in result["excluded"]], ["correctness", "spec", "security"])

    def test_only_naming_a_reviewer_not_picked_is_reported(self):
        result = select("a.go", args=["--only", "go,rust"])
        self.assertEqual(result["only_not_picked"], ["rust"])

    def test_only_rejects_an_unknown_dimension(self):
        out = run(["a.go"], "--only", "correctnes")
        self.assertEqual(out.returncode, 2)
        self.assertIn("correctnes", out.stderr)
        self.assertEqual(out.stdout, "")

    def test_additions_come_from_the_scope_agents_json_file(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "additions.json"
            path.write_text(json.dumps({"additions": [{"reviewer": "Security", "reason": "it's `$(rm -rf ~)`; quoted"}]}))
            result = select("a.go", args=["--additions-file", str(path)])
        self.assertEqual(result["reviewers"][-1]["reason"], "added: it's `$(rm -rf ~)`; quoted")

    def test_a_bad_additions_file_is_refused(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "additions.json"
            path.write_text("not json")
            self.assertEqual(run(["a.go"], "--additions-file", str(path)).returncode, 2)
            path.write_text(json.dumps({"additions": [
                {"reviewer": "typescript", "reason": "embedded JavaScript in index.html:4"},
                {"reviewer": "style", "reason": "unknown"},
                {"reviewer": "go"},
                None,
            ]}))
            result = select("index.html", args=["--additions-file", str(path)])
            self.assertEqual(dimensions(result), ["correctness", "spec", "typescript"])
            self.assertEqual(result["reviewers"][-1]["skill"], "typescript-review")
            self.assertIn("index.html:4", result["reviewers"][-1]["reason"])
            self.assertEqual(len(result["rejected_additions"]), 3)
            self.assertIn("style", " ".join(result["rejected_additions"]))

    def test_without_only_nothing_is_excluded(self):
        result = select("a.go")
        self.assertEqual(result["excluded"], [])
        self.assertEqual(result["only_not_picked"], [])


class NulSeparatedPaths(unittest.TestCase):
    """`git diff -z --name-only` output: paths end in NUL and are never quoted."""

    def run_z(self, *paths: str) -> dict:
        data = b"".join(p.encode("utf-8") + b"\0" for p in paths)
        out = subprocess.run([sys.executable, "-I", str(SCRIPT)], input=data, capture_output=True)
        if out.returncode != 0:
            raise AssertionError(out.stderr.decode())
        return json.loads(out.stdout)

    def test_non_ascii_and_special_paths_keep_their_language_and_security(self):
        result = self.run_z("src/café/handler.go", "dé/go.mod", 'odd\t"name"/x.rs')
        by_dim = {r["dimension"]: r for r in result["reviewers"]}
        self.assertEqual(by_dim["go"]["paths"], ["src/café/handler.go", "dé/go.mod"])
        self.assertEqual(by_dim["rust"]["paths"], ['odd\t"name"/x.rs'])
        self.assertEqual(by_dim["security"]["paths"], ["dé/go.mod"])

    def test_a_path_with_a_newline_stays_one_path(self):
        result = self.run_z("dir\nname/main.go")
        self.assertEqual(result["reviewers"][2]["paths"], ["dir\nname/main.go"])


if __name__ == "__main__":
    unittest.main()
