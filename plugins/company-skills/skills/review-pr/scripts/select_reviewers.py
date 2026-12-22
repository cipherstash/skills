#!/usr/bin/env python3
"""Pick review-pr's reviewers from a pull request's changed paths, with a fixed mapping.

The same paths always get the same reviewers. correctness and spec review every pull request; each language the
paths map gets its assigned review skill; mapped security paths get the security reviewer.

Usage: git diff -z --no-renames --name-only <base>...<head> | python3 select_reviewers.py
           [--additions-file <path>] [--add <dimension>=<reason>]... [--only <d,...>]

  Paths are read NUL-separated, as `-z` writes them, so Git never quotes a non-ASCII or special-character path.
  Input with no NUL is read one path per line.

  --additions-file  the scope agent's return as JSON, {"additions": [{"reviewer", "reason"}]} or the bare list. Its
                    reasons quote the pull request, so they come from a file and never pass through a shell.
  --add    a reviewer the scope agent adds, with its reason. It never drops or replaces a mapped reviewer, so adding
           one already picked appends scope evidence to its reason. Repeatable.
  --only   keep only these dimensions, applied after the mapping and the additions.

Dimensions: correctness, spec, go, typescript, python, rust, security, and generic-<language>.

Output: JSON on stdout:
  reviewers        [{dimension, reason, skill?, language?, paths?}] in a fixed order: correctness, spec, languages, security.
                   `skill` names a language's review skill; `language` scopes a generic reviewer;
                   `paths` lists the changed paths that picked it.
  excluded         the reviewers `--only` left out, each with "excluded_by": "only".
  only_not_picked  the dimensions `--only` named that nothing picked.
  rejected_additions  errors for ignored scope file entries.

Exit status: 0 on success; 2 with a message on stderr for a CLI addition with no reason, an unknown dimension in a CLI
addition or `--only`, an empty `--only`, or an additions file that cannot be read as that JSON. Standard library only: no network, no Git.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys

# Language reviewers, in the order they are listed. Each maps file suffixes and exact file names to the language's
# review skill. The names are the language's manifests, lockfiles, and registry and toolchain configuration, which also
# pick security. JavaScript goes to the TypeScript reviewer, which covers JavaScript files.
LANGUAGES = [
    ("go", "golang-review", (".go",), ("go.mod", "go.sum", "go.work", "go.work.sum")),
    (
        "typescript",
        "typescript-review",
        (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"),
        (
            "package.json",
            "package-lock.json",
            "pnpm-lock.yaml",
            "pnpm-workspace.yaml",
            "yarn.lock",
            "bun.lock",
            "bun.lockb",
            ".npmrc",
            ".yarnrc",
            ".yarnrc.yml",
        ),
    ),
    (
        "python",
        "generic-review",
        (".py", ".pyi"),
        ("pyproject.toml", "uv.lock", "setup.cfg", "setup.py", "poetry.lock", "Pipfile", "Pipfile.lock"),
    ),
    (
        "rust",
        "rust-review",
        (".rs",),
        ("Cargo.toml", "Cargo.lock", "deny.toml", "rust-toolchain", "rust-toolchain.toml"),
    ),
]


# Security review. A path picks it when one of its words, split at punctuation and camelCase and with trailing digits
# removed, is in SECURITY_WORDS or a form SECURITY_STEMS matches, when it sits under a SECURITY_PREFIXES directory,
# when its file name is in SECURITY_NAMES or starts with `.env` or `Dockerfile`, or when it is a language's manifest or
# lockfile (supply chain).
SECURITY_WORDS = frozenset(
    """
    auth authn authz oauth oidc saml sso jwt jwk jwks login logout password passwords passwd credential credentials
    secret secrets token tokens session sessions cookie cookies csrf cors permission permissions acl acls rbac iam
    policy policies crypto cryptography cipher ciphers kms hsm
    hmac tls ssl cert certs certificate certificates key keys
    keyring keystore sanitize sanitizer csp
    aead aes gcm nonce nonces kdf hkdf keyset keysets apikey apikeys bearer pkce zeroize
    """.split()
)
# Word forms matched whole: authentication, authorize, encrypted, decryptor, signer, signature, and the like. The
# stems are narrow, so `authors`, `signal`, `signup`, and `design` stay ordinary words.
SECURITY_STEMS = re.compile(
    r"auth(?:entic|ori[sz])\w*|(?:en|de)crypt\w*|sign(?:s|ed|er|ers|ing|ature|atures)?"
)
SECURITY_PREFIXES = (".github/workflows/", ".github/actions/")
SECURITY_NAMES = frozenset({"action.yml", "action.yaml"})


def manifest_language(path: str) -> str | None:
    """The language whose manifest, lockfile, or registry or toolchain configuration this path is, or None."""
    parts = path.split("/")
    name = parts[-1]
    if name.startswith("requirements") and name.endswith(".txt"):
        return "python"
    # Cargo's registry and build settings, and cargo-vet's audits under supply-chain/.
    if len(parts) > 1 and parts[-2] == ".cargo" and name in ("config", "config.toml"):
        return "rust"
    if "supply-chain" in parts[:-1] and name.endswith(".toml"):
        return "rust"
    for dimension, _skill, _suffixes, names in LANGUAGES:
        if name in names:
            return dimension
    return None


def is_manifest(path: str) -> bool:
    return manifest_language(path) is not None


def words(path: str) -> set[str]:
    """The path's words, lower-cased, with trailing digits removed: `JWTVerifier` gives jwt and verifier, and
    `oauth2` gives oauth."""
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", path)
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", spaced)
    found = set()
    for w in re.split(r"[^A-Za-z0-9]+", spaced):
        w = w.lower().rstrip("0123456789")
        if w:
            found.add(w)
    return found


def is_security_word(word: str) -> bool:
    return word in SECURITY_WORDS or SECURITY_STEMS.fullmatch(word) is not None


def is_security_path(path: str) -> bool:
    name = posixpath.basename(path)
    if path.startswith(SECURITY_PREFIXES) or name in SECURITY_NAMES or is_manifest(path):
        return True
    if name.startswith((".env", "Dockerfile")):
        return True
    return any(is_security_word(w) for w in words(path))


def language_of(path: str) -> str | None:
    manifest = manifest_language(path)
    if manifest:
        return manifest
    name = posixpath.basename(path)
    for dimension, _skill, suffixes, _names in LANGUAGES:
        if name.endswith(suffixes):
            return dimension
    # TypeScript's build configuration picks its reviewer but not security.
    if name.startswith("tsconfig") and name.endswith(".json"):
        return "typescript"
    return None


ORDER = ["correctness", "spec", *(lang[0] for lang in LANGUAGES), "security"]
SKILLS = {dimension: skill for dimension, skill, _suffixes, _names in LANGUAGES}


GENERIC_PREFIX = "generic-"
GENERIC_LANGUAGE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
RESERVED_GENERIC_LANGUAGES = {*ORDER, "golang", "javascript", "js", "ts", "py"}


def generic_language(dimension: str) -> str | None:
    if not dimension.startswith(GENERIC_PREFIX):
        return None
    language = dimension.removeprefix(GENERIC_PREFIX)
    if language in RESERVED_GENERIC_LANGUAGES or not GENERIC_LANGUAGE.fullmatch(language):
        return None
    return language


def known_dimension(dimension: str) -> bool:
    return dimension in ORDER or generic_language(dimension) is not None


def review_skill(dimension: str) -> dict[str, str]:
    skill = SKILLS.get(dimension)
    if skill:
        if skill == "generic-review":
            return {"skill": skill, "language": dimension}
        return {"skill": skill}
    language = generic_language(dimension)
    if language:
        return {"skill": "generic-review", "language": language}
    return {}


def select(paths: list[str], additions: dict[str, str] | None = None, only: list[str] | None = None) -> dict:
    picked: dict[str, dict] = {
        "correctness": {"dimension": "correctness", "reason": "every pull request"},
        "spec": {"dimension": "spec", "reason": "every pull request"},
    }
    for path in paths:
        lang = language_of(path)
        if lang:
            entry = picked.setdefault(
                lang, {"dimension": lang, **review_skill(lang), "reason": f"the change touches {lang} files", "paths": []}
            )
            entry["paths"].append(path)
        if is_security_path(path):
            entry = picked.setdefault(
                "security", {"dimension": "security", "reason": "the change touches mapped security paths", "paths": []}
            )
            entry["paths"].append(path)
    # The scope agent may add a reviewer, with a reason, but never drop or replace one the mapping picked.
    for dimension, reason in (additions or {}).items():
        if dimension in picked:
            picked[dimension]["reason"] += f"; scope: {reason}"
        else:
            picked[dimension] = {"dimension": dimension, "reason": f"added: {reason}", **review_skill(dimension)}
    order = [*ORDER[:-1], *sorted(picked.keys() - set(ORDER)), "security"]
    reviewers = [picked[d] for d in order if d in picked]
    excluded: list[dict] = []
    only_not_picked: list[str] = []
    if only is not None:
        excluded = [dict(r, excluded_by="only") for r in reviewers if r["dimension"] not in only]
        reviewers = [r for r in reviewers if r["dimension"] in only]
        only_not_picked = [d for d in only if d not in picked]
    return {"reviewers": reviewers, "excluded": excluded, "only_not_picked": only_not_picked}


def parse_args(argv: list[str]) -> tuple[dict[str, str], list[str] | None, list[str]]:
    parser = argparse.ArgumentParser(description="Pick review-pr's reviewers from changed paths on stdin.")
    parser.add_argument("--additions-file", metavar="PATH")
    parser.add_argument("--add", action="append", default=[], metavar="DIMENSION=REASON")
    parser.add_argument("--only", metavar="DIMENSION,...")
    ns = parser.parse_args(argv)
    pairs: list[tuple[str, str, str, bool]] = []
    rejected: list[str] = []
    if ns.additions_file is not None:
        try:
            with open(ns.additions_file, encoding="utf-8") as f:
                data = json.load(f)
            items = data["additions"] if isinstance(data, dict) else data
            if not isinstance(items, list):
                raise ValueError("expected a list")
            for index, item in enumerate(items, 1):
                if not isinstance(item, dict) or not all(
                    isinstance(item.get(key), str) for key in ("reviewer", "reason")
                ):
                    rejected.append(f"entry {index} needs a reviewer and reason, both strings")
                    continue
                pairs.append((item["reviewer"], item["reason"], f"entry {index}", True))
        except (OSError, ValueError, KeyError) as err:
            parser.error(f"--additions-file {ns.additions_file!r} is not a list of {{reviewer, reason}}: {err}")
    for item in ns.add:
        dimension, sep, reason = item.partition("=")
        pairs.append((dimension, reason if sep else "", repr(item), False))
    additions: dict[str, str] = {}
    for dimension, reason, item, from_file in pairs:
        dimension, reason = dimension.strip().lower(), reason.strip()
        problem = None
        if not reason:
            problem = f"addition {item} ({dimension!r}) needs a reason"
        elif not known_dimension(dimension):
            problem = f"addition {item} names an unknown reviewer {dimension!r}"
        if problem:
            if not from_file:
                parser.error(problem)
            rejected.append(problem)
            continue
        if dimension in additions:
            additions[dimension] += f"; {reason}"
        else:
            additions[dimension] = reason
    only = None
    if ns.only is not None:
        only = [d.strip().lower() for d in ns.only.split(",") if d.strip()]
        if not only:
            parser.error("--only needs at least one dimension")
        unknown = [d for d in only if not known_dimension(d)]
        if unknown:
            parser.error(f"--only {', '.join(map(repr, unknown))} is not a dimension; use one of {', '.join(ORDER)}, or generic-<language>")
    return additions, only, rejected


def read_paths(data: bytes) -> list[str]:
    """Paths from `git diff -z --name-only` (NUL-terminated, never quoted), or one per line for other input."""
    text = data.decode("utf-8", errors="surrogateescape")
    if "\0" in text:
        return [p for p in text.split("\0") if p]
    return [line.strip() for line in text.splitlines() if line.strip()]


def main(argv: list[str]) -> int:
    additions, only, rejected = parse_args(argv)
    paths = read_paths(sys.stdin.buffer.read())
    result = select(paths, additions, only)
    result["rejected_additions"] = rejected
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
