#!/usr/bin/env python3
"""Pick review-pr's reviewers from a pull request's changed paths, with a fixed mapping.

The same paths always get the same reviewers. correctness and spec review every pull request; each language the
paths touch gets its `<lang>-review` skill; mapped security paths get the security reviewer.

Usage: git diff --name-only <base>...<head> | python3 select_reviewers.py [--add <dimension>=<reason>]... [--only <d,...>]

  --add    a reviewer the scope agent adds, with its reason. It never drops or replaces a mapped reviewer, so adding
           one already picked changes nothing. Repeatable.
  --only   keep only these dimensions, applied after the mapping and the additions.

Dimensions: correctness, spec, go, typescript, python, rust, security.

Output: JSON on stdout:
  reviewers        [{dimension, reason, skill?, paths?}] in a fixed order: correctness, spec, languages, security.
                   `skill` names a language's review skill; `paths` lists the changed paths that picked it.
  excluded         the reviewers `--only` left out, each with "excluded_by": "only".
  only_not_picked  the dimensions `--only` named that nothing picked.

Exit status: 0 on success; 2 with a message on stderr for an `--add` with no reason or an unknown dimension, or an
empty `--only`. Standard library only: no network, no Git.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys

# Language reviewers, in the order they are listed. Each maps file suffixes and exact file names to the language's
# review skill. JavaScript goes to the TypeScript reviewer, which covers JavaScript files.
LANGUAGES = [
    ("go", "golang-review", (".go",), ("go.mod", "go.sum", "go.work")),
    (
        "typescript",
        "typescript-review",
        (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"),
        ("package.json", "package-lock.json", "pnpm-lock.yaml", "pnpm-workspace.yaml", "yarn.lock"),
    ),
    (
        "python",
        "python-review",
        (".py", ".pyi"),
        ("pyproject.toml", "uv.lock", "setup.cfg", "setup.py", "poetry.lock", "Pipfile", "Pipfile.lock"),
    ),
    ("rust", "rust-review", (".rs",), ("Cargo.toml", "Cargo.lock")),
]


# Security review. A path picks it when one of its words, split at punctuation and camelCase, is in SECURITY_WORDS,
# when it sits under a SECURITY_PREFIXES directory, when its file name is in SECURITY_NAMES or starts with `.env` or
# `Dockerfile`, or when it is a language's manifest or lockfile (supply chain).
SECURITY_WORDS = frozenset(
    """
    auth authn authz oauth oidc saml sso jwt jwk jwks login logout password passwords passwd credential credentials
    secret secrets token tokens session sessions cookie cookies csrf cors permission permissions acl acls rbac iam
    policy policies crypto cryptography cipher ciphers encrypt encryption decrypt decryption kms hsm
    signing signature signatures hmac tls ssl cert certs certificate certificates key keys
    keyring keystore sanitize sanitizer csp
    """.split()
)
SECURITY_PREFIXES = (".github/workflows/", ".github/actions/")
SECURITY_NAMES = frozenset({"action.yml", "action.yaml"})


def is_manifest(name: str) -> bool:
    """A dependency manifest or lockfile of a mapped language, or a TypeScript or Python build configuration."""
    if name.startswith("requirements") and name.endswith(".txt"):
        return True
    return any(name in names for _dimension, _skill, _suffixes, names in LANGUAGES)


def words(path: str) -> set[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", path)
    return {w.lower() for w in re.split(r"[^A-Za-z0-9]+", spaced) if w}


def is_security_path(path: str) -> bool:
    name = posixpath.basename(path)
    if path.startswith(SECURITY_PREFIXES) or name in SECURITY_NAMES or is_manifest(name):
        return True
    if name.startswith((".env", "Dockerfile")):
        return True
    return bool(words(path) & SECURITY_WORDS)


def language_of(path: str) -> str | None:
    name = posixpath.basename(path)
    for dimension, _skill, suffixes, names in LANGUAGES:
        if name in names or name.endswith(suffixes):
            return dimension
    if name.startswith("tsconfig") and name.endswith(".json"):
        return "typescript"
    if name.startswith("requirements") and name.endswith(".txt"):
        return "python"
    return None


ORDER = ["correctness", "spec", *(lang[0] for lang in LANGUAGES), "security"]
SKILLS = {dimension: skill for dimension, skill, _suffixes, _names in LANGUAGES}


def select(paths: list[str], additions: dict[str, str] | None = None, only: list[str] | None = None) -> dict:
    picked: dict[str, dict] = {
        "correctness": {"dimension": "correctness", "reason": "every pull request"},
        "spec": {"dimension": "spec", "reason": "every pull request"},
    }
    for path in paths:
        lang = language_of(path)
        if lang:
            entry = picked.setdefault(
                lang, {"dimension": lang, "skill": SKILLS[lang], "reason": f"the change touches {lang} files", "paths": []}
            )
            entry["paths"].append(path)
        if is_security_path(path):
            entry = picked.setdefault(
                "security", {"dimension": "security", "reason": "the change touches mapped security paths", "paths": []}
            )
            entry["paths"].append(path)
    # The scope agent may add a reviewer, with a reason, but never drop or replace one the mapping picked.
    for dimension, reason in (additions or {}).items():
        if dimension not in picked:
            entry = {"dimension": dimension, "reason": f"added: {reason}"}
            if dimension in SKILLS:
                entry["skill"] = SKILLS[dimension]
            picked[dimension] = entry
    reviewers = [picked[d] for d in ORDER if d in picked]
    excluded: list[dict] = []
    only_not_picked: list[str] = []
    if only is not None:
        excluded = [dict(r, excluded_by="only") for r in reviewers if r["dimension"] not in only]
        reviewers = [r for r in reviewers if r["dimension"] in only]
        only_not_picked = [d for d in only if d not in picked]
    return {"reviewers": reviewers, "excluded": excluded, "only_not_picked": only_not_picked}


def parse_args(argv: list[str]) -> tuple[dict[str, str], list[str] | None]:
    parser = argparse.ArgumentParser(description="Pick review-pr's reviewers from changed paths on stdin.")
    parser.add_argument("--add", action="append", default=[], metavar="DIMENSION=REASON")
    parser.add_argument("--only", metavar="DIMENSION,...")
    ns = parser.parse_args(argv)
    additions: dict[str, str] = {}
    for item in ns.add:
        dimension, sep, reason = item.partition("=")
        dimension, reason = dimension.strip().lower(), reason.strip()
        if not sep or not reason:
            parser.error(f"--add {item!r} needs a reason: --add <dimension>=<reason>")
        if dimension not in ORDER:
            parser.error(f"--add {dimension!r} is not a dimension; use one of {', '.join(ORDER)}")
        additions.setdefault(dimension, reason)
    only = None
    if ns.only is not None:
        only = [d.strip().lower() for d in ns.only.split(",") if d.strip()]
        if not only:
            parser.error("--only needs at least one dimension")
    return additions, only


def main(argv: list[str]) -> int:
    additions, only = parse_args(argv)
    paths = [line.strip() for line in sys.stdin if line.strip()]
    json.dump(select(paths, additions, only), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
