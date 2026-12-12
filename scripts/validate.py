#!/usr/bin/env python3
"""Validate repository manifests and Agent Skills.

Needs PyYAML, which CI installs, to read SKILL.md frontmatter as the hosts do.
"""

from __future__ import annotations

import fnmatch
import functools
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
# The plugin and its three manifests, as paths from the repository root. scripts/check_release_version.py and the
# tests import these, so adding or moving a manifest is one edit here.
PLUGIN_PATH = "plugins/company-skills"
MANIFESTS = (
    f"{PLUGIN_PATH}/plugin.json",
    f"{PLUGIN_PATH}/.codex-plugin/plugin.json",
    f"{PLUGIN_PATH}/.claude-plugin/plugin.json",
)
PLUGIN = ROOT / PLUGIN_PATH
SKILLS = PLUGIN / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# The grammar from semver.org's specification, version 2.0.0. [0-9], not \d, which matches any Unicode digit.
SEMVER_NUMBER = r"(?:0|[1-9][0-9]*)"
SEMVER_IDENTIFIER = r"(?:0|[1-9][0-9]*|[0-9]*[a-zA-Z-][0-9a-zA-Z-]*)"
SEMVER = re.compile(
    rf"({SEMVER_NUMBER})\.({SEMVER_NUMBER})\.({SEMVER_NUMBER})"
    rf"(?:-({SEMVER_IDENTIFIER}(?:\.{SEMVER_IDENTIFIER})*))?"
    r"(?:\+[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*)?"
)
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
LINK_RE =re.compile(r"\[[^]]*]\(([^)]+)\)")
REQUIRED_CASES = ("Should activate", "Should not activate", "Expected behavior")
RESERVED_WORDS = ("anthropic", "claude")
XML_TAG_RE = re.compile(r"<[^>]+>")
# A frontmatter delimiter: three dashes at the start of the line. An indented
# --- is content, such as a line of a block-scalar description.
DELIMITER_RE = re.compile(r"---[ \t]*")
errors: list[str] = []

# The only keys a published SKILL.md's frontmatter may use, as ADR 0012
# decides (docs/adr/0012-content-checks-gate-every-pull-request.md): the
# portable Agent Skills keys, then the Claude Code keys company-skills uses.
# Adding a key here is a reviewed change.
ALLOWED_FRONTMATTER_KEYS = frozenset(
    {
        "name",
        "description",
        "license",
        "compatibility",
        "metadata",
        "allowed-tools",
        "argument-hint",
        "user-invocable",
        "disable-model-invocation",
    }
)

# Plugins each catalog lists beside company-skills, for users to install by
# name. company-skills must not declare them as dependencies: Claude Code
# disables a plugin while a dependency is missing, and the claude.ai
# organisation sync delivers company-skills without its sibling plugins.
# Removing a bundled plugin means removing it here and from every catalog.
CODEX_BUNDLED_PLUGINS = frozenset({"differential-review", "insecure-defaults"})
CLAUDE_BUNDLED_PLUGINS = CODEX_BUNDLED_PLUGINS | frozenset(
    {"code-improver", "plugin-dev", "python-pro"}
)

# A skill can use another plugin's skill only as an option: within three lines
# of the reference, before or after, a sentence that names the plugin or skill
# must say what to do when it is missing, because company-skills cannot make
# Claude Code or Codex install it.
SKILL_NAME = r"[a-z0-9]+(?:-[a-z0-9]+)*"
# Backticked `<plugin>:<skill>` (optionally a /command), for any plugin.
BACKTICKED_SKILL_RE = re.compile(rf"`/?({SKILL_NAME}):({SKILL_NAME}(?:-\*)?)`")
# Unbackticked <plugin>:<skill>, only for names that are clearly plugins.
PLAIN_SKILL_RE = re.compile(rf"(?<![\w/.:-])({SKILL_NAME}):({SKILL_NAME}(?:-\*)?)(?![\w/:-])")
# Backticked forms that look like <plugin>:<skill> but are not.
NOT_SKILL_NAMESPACES = frozenset({"localhost", "http", "https", "file", "path", "npm", "pypi", "docker", "github"})
NOT_SKILL_NAMES = frozenset({"line", "col", "column", "port"})
BARE_SKILL_RE = re.compile(rf"\b(?:[Tt]he|[Aa]n?) `({SKILL_NAME}(?:-\*)?)` skills?\b")
FALLBACK_RE = re.compile(r"cannot be loaded|is not installed|is not available|is unavailable|if (?:it is |it's )?available")
FALLBACK_LINES = 3
REFERENCE_SUFFIXES = (".md", ".js", ".yaml", ".yml", ".py", ".json", ".sh", ".toml")

# The agent-instruction rules from ADR 0012 (docs/adr/0012-content-checks-gate-every-pull-request.md).
# 200 lines is the size Claude Code's guidance gives for an instruction file.
AGENTS_MAX_LINES = 200
# CLAUDE.md holds only this import, so every Claude Code version reads AGENTS.md.
CLAUDE_IMPORT = "@AGENTS.md"

def fail(path: Path, message: str) -> None:
    errors.append(f"{path.relative_to(ROOT)}: {message}")


def load_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(path, f"invalid JSON: {exc}")
        return {}
    if not isinstance(value, dict):
        fail(path, "root must be an object")
        return {}
    return value


@functools.cache
def require_yaml():
    """Import PyYAML on first use, so scripts/check_release_version.py, which imports this module's constants and
    reads no YAML, runs without it."""
    try:
        import yaml
    except ImportError:
        sys.exit(
            "scripts/validate.py needs PyYAML. Install the version CI uses, in a virtual environment if pip refuses:\n"
            "  python3 -m pip install pyyaml==6.0.2"
        )
    return yaml


class DuplicateKeyError(Exception):
    def __init__(self, key: object) -> None:
        super().__init__(key)
        self.key = key


class MergeKeyError(Exception):
    pass


class YAML11BooleanError(Exception):
    def __init__(self, value: str) -> None:
        super().__init__(value)
        self.value = value


@functools.cache
def frontmatter_loader():
    """PyYAML's safe loader, except that a repeated key in any mapping is an
    error: PyYAML keeps the last value, and a host may keep another. A merge
    key (<<) is an error too: PyYAML merges it as YAML 1.1 does, but a YAML 1.2
    host reads it as a key named <<, so the two would see different keys."""
    yaml = require_yaml()

    class FrontmatterLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            seen = set()
            for key_node, _ in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    raise MergeKeyError()
                key = self.construct_object(key_node, deep=deep)
                try:
                    duplicate = key in seen
                except TypeError:
                    continue  # unhashable: the base constructor reports it
                if duplicate:
                    raise DuplicateKeyError(key)
                seen.add(key)
            return super().construct_mapping(node, deep=deep)

        def construct_yaml_bool(self, node):
            """Reject yes, no, on and off: PyYAML reads them as booleans, as YAML
            1.1 does, but a YAML 1.2 host reads them as strings."""
            value = self.construct_scalar(node)
            if value.lower() not in ("true", "false"):
                raise YAML11BooleanError(value)
            return super().construct_yaml_bool(node)

    FrontmatterLoader.add_constructor("tag:yaml.org,2002:bool", FrontmatterLoader.construct_yaml_bool)
    return FrontmatterLoader


# Spaces or tabs, then #: what ends a plain scalar and starts a YAML comment on the same line.
TRAILING_COMMENT_RE = re.compile(r"[ \t]+#")


def keys_cut_by_comments(source: str) -> list[str]:
    """The keys, as dotted paths such as metadata.author, whose unquoted value is followed by a YAML comment on the
    same line, which silently cuts the value short at the first ' #'."""
    yaml = require_yaml()
    try:
        root = yaml.compose(source, Loader=frontmatter_loader())
    except yaml.YAMLError:
        return []
    found = []

    def walk(node, path: str) -> None:
        if isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                name = key.value if isinstance(key, yaml.ScalarNode) else "?"
                walk(value, f"{path}.{name}" if path else name)
        elif isinstance(node, yaml.SequenceNode):
            for index, item in enumerate(node.value):
                walk(item, f"{path}[{index}]")
        elif isinstance(node, yaml.ScalarNode) and node.style is None and path:
            # The mark's index is into the source itself, so no line splitting can disagree with PyYAML's.
            if TRAILING_COMMENT_RE.match(source, node.end_mark.index):
                found.append(path)

    walk(root, "")
    return found


def parse_frontmatter(path: Path, text: str) -> dict | None:
    """Return the SKILL.md frontmatter as parsed YAML, or None after reporting why it cannot be read."""
    yaml = require_yaml()
    # Split on the file's own line endings only: read_text has already turned CRLF and CR into LF, and
    # str.splitlines() would also break at characters such as a vertical tab, which PyYAML rejects.
    lines = text.split("\n")
    if not DELIMITER_RE.fullmatch(lines[0]):
        fail(path, "must start with YAML frontmatter")
        return None
    try:
        end = next(index for index, line in enumerate(lines[1:], 1) if DELIMITER_RE.fullmatch(line))
    except StopIteration:
        fail(path, "frontmatter has no closing ---")
        return None
    if not "\n".join(lines[end + 1 :]).strip():
        fail(path, "instruction body must not be empty")
    try:
        # The blank first line stands in for the opening ---, so the line
        # numbers in a YAML error are SKILL.md's own.
        source = "\n".join([""] + lines[1:end])
        fields = yaml.load(source, Loader=frontmatter_loader())
    except DuplicateKeyError as exc:
        fail(path, f"frontmatter key {exc.key!r} is duplicated")
        return None
    except MergeKeyError:
        fail(path, "frontmatter must not use YAML merge keys (<<)")
        return None
    except YAML11BooleanError as exc:
        fail(
            path,
            f"frontmatter value {exc.value!r} is a YAML 1.1 boolean, which a YAML 1.2 host reads as a string; "
            "write true or false, or quote it",
        )
        return None
    except yaml.YAMLError as exc:
        fail(path, f"frontmatter is not valid YAML: {' '.join(str(exc).split())}")
        return None
    if not isinstance(fields, dict):
        fail(path, "frontmatter must be a YAML mapping")
        return None
    for key in keys_cut_by_comments(source):
        fail(path, f"frontmatter {key} is cut short by a YAML comment (' #'); put the value in double quotes")
    return fields


def validate_git_subdir(path: Path, entry: dict) -> None:
    """A git-subdir entry must be pinned to a full commit so nothing auto-updates."""
    source = entry.get("source")
    if not isinstance(source, dict) or source.get("source") != "git-subdir":
        return
    name = entry.get("name")
    if not all(isinstance(source.get(field), str) and source[field].strip() for field in ("url", "path")):
        fail(path, f"{name}: git-subdir source needs url and path")
    if not isinstance(source.get("sha"), str) or not SHA_RE.fullmatch(source["sha"]):
        fail(path, f"{name}: sha must be a full 40-character lowercase commit SHA")


def git_subdir_pins(entries: list) -> dict[str, tuple]:
    """Map each git-subdir plugin name to its (url, path, sha) pin."""
    pins = {}
    for entry in entries:
        source = entry.get("source") if isinstance(entry, dict) else None
        if isinstance(source, dict) and source.get("source") == "git-subdir":
            path = source.get("path")
            if isinstance(path, str):
                path = path.removeprefix("./")
            pins[entry.get("name")] = (source.get("url"), path, source.get("sha"))
    return pins


def nested_manifests(plugin_root: Path) -> list[str]:
    """Every plugin.json under plugin_root except the manifests at its root.

    Claude Code refuses to install or update a plugin with one of these.
    """
    allowed = {Path(".claude-plugin/plugin.json"), Path(".codex-plugin/plugin.json"), Path("plugin.json")}
    return [
        path.relative_to(plugin_root).as_posix()
        for path in sorted(plugin_root.rglob("plugin.json"))
        if path.relative_to(plugin_root) not in allowed
    ]


def validate_local_sources(path: Path, entries: list) -> None:
    """A catalog's local plugin folders must exist and hold no nested plugin.json."""
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        source = entry.get("source")
        if isinstance(source, dict) and source.get("source") == "local":
            source = source.get("path")
        if not isinstance(source, str):
            continue
        folder = ROOT / source
        if not folder.is_dir():
            fail(path, f"{entry.get('name')}: local source {source} is not a folder")
            continue
        nested = nested_manifests(folder)
        if nested:
            fail(
                path,
                f"{entry.get('name')}: {source} holds plugin.json below its root, "
                f"which Claude Code refuses to install or update: {', '.join(nested)}",
            )


def validate_manifests() -> None:
    portable_path = ROOT / MANIFESTS[0]
    portable = load_json(portable_path)
    expected_schema = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    if portable.get("$schema") != expected_schema:
        fail(portable_path, f"$schema must be {expected_schema}")
    if portable.get("name") != PLUGIN.name:
        fail(portable_path, "name must match the plugin directory")
    if not SEMVER.fullmatch(str(portable.get("version", ""))):
        fail(portable_path, "version must be semantic versioning")
    expected_license = "MIT AND Apache-2.0 AND OGL-UK-3.0"
    if portable.get("license") != expected_license:
        fail(portable_path, f"license must be {expected_license}")
    author = portable.get("author")
    if (
        not isinstance(author, dict)
        or not isinstance(author.get("name"), str)
        or not author["name"].strip()
    ):
        fail(portable_path, "author.name is required")
    if not isinstance(portable.get("description"), str) or not portable["description"].strip():
        fail(portable_path, "description is required")

    for relative in MANIFESTS[1:]:
        path = ROOT / relative
        manifest = load_json(path)
        for field in ("name", "version", "description", "license", "author"):
            if manifest.get(field) != portable.get(field):
                fail(path, f"{field} must match plugin.json")
        if relative == MANIFESTS[1] and manifest.get("skills") != "./skills/":
            fail(path, "skills must be ./skills/ (relative to the plugin root)")

    if not SKILLS.is_dir():
        fail(SKILLS, "shared skills directory is required")

    # A portable OpenAI extension overrides the compatibility fallback. This
    # repository keeps its OpenAI settings in the latter, so reject a shadow.
    extensions = portable.get("extensions", {})
    if isinstance(extensions, dict) and "com.openai" in extensions:
        fail(portable_path, "keep OpenAI settings in .codex-plugin/plugin.json; com.openai would override it")

    codex_market_path = ROOT / ".agents" / "plugins" / "marketplace.json"
    codex_market = load_json(codex_market_path)
    if codex_market.get("name") != "company":
        fail(codex_market_path, "name must be company (the documented install selector)")
    interface = codex_market.get("interface", {})
    if (
        not isinstance(interface, dict)
        or not isinstance(interface.get("displayName"), str)
        or not interface["displayName"].strip()
    ):
        fail(codex_market_path, "interface.displayName is required")
    codex_entries = codex_market.get("plugins", [])
    if not isinstance(codex_entries, list):
        fail(codex_market_path, "plugins must be an array")
        codex_entries = []
    for entry in codex_entries:
        if not isinstance(entry, dict):
            fail(codex_market_path, "each plugin entry must be an object")
            continue
        policy = entry.get("policy", {})
        if (
            not isinstance(policy, dict)
            or policy.get("installation") != "AVAILABLE"
            or policy.get("authentication") != "ON_INSTALL"
        ):
            fail(codex_market_path, "plugin policy must use AVAILABLE installation and ON_INSTALL authentication")
        if entry.get("category") != "Productivity":
            fail(codex_market_path, "plugin category must be Productivity")
        validate_git_subdir(codex_market_path, entry)
    if not any(
        entry.get("name") == portable.get("name")
        and entry.get("source", {}).get("source") == "local"
        and entry.get("source", {}).get("path") == "./plugins/company-skills"
        for entry in codex_entries
        if isinstance(entry, dict) and isinstance(entry.get("source"), dict)
    ):
        fail(codex_market_path, "must publish ./plugins/company-skills")

    claude_market_path = ROOT / ".claude-plugin" / "marketplace.json"
    claude_market = load_json(claude_market_path)
    if claude_market.get("name") != "company":
        fail(claude_market_path, "name must be company (the documented install selector)")
    claude_entries = claude_market.get("plugins", [])
    if not isinstance(claude_entries, list):
        fail(claude_market_path, "plugins must be an array")
        claude_entries = []
    for entry in claude_entries:
        if isinstance(entry, dict):
            validate_git_subdir(claude_market_path, entry)
    if not any(
        entry.get("name") == portable.get("name")
        and entry.get("source") == "./plugins/company-skills"
        for entry in claude_entries
        if isinstance(entry, dict)
    ):
        fail(claude_market_path, "must publish ./plugins/company-skills")

    for manifest_path in (ROOT / path for path in MANIFESTS):
        if "dependencies" in load_json(manifest_path):
            fail(
                manifest_path,
                "must not declare dependencies: Claude Code disables company-skills when a synced copy lacks them",
            )
    # Any catalog entry not in its bundled list, or listed plugin missing from
    # its catalog, is a half-finished addition or removal: update the list and
    # every catalog together. A catalog that did not parse has already failed,
    # so skip it rather than report every listed plugin as missing.
    for path, market, entries, bundled in (
        (claude_market_path, claude_market, claude_entries, CLAUDE_BUNDLED_PLUGINS),
        (codex_market_path, codex_market, codex_entries, CODEX_BUNDLED_PLUGINS),
    ):
        if not isinstance(market.get("plugins"), list):
            continue
        listed = {entry.get("name") for entry in entries if isinstance(entry, dict)}
        for name in sorted(listed - bundled - {portable.get("name")}, key=str):
            fail(path, f"{name}: a bundled plugin in the catalog must be listed in validate.py")
        for name in sorted(bundled - listed):
            fail(path, f"{name}: listed in validate.py as bundled but missing from the catalog")

    validate_local_sources(claude_market_path, claude_entries)
    validate_local_sources(codex_market_path, codex_entries)

    claude_pins = git_subdir_pins(claude_entries)
    codex_pins = git_subdir_pins(codex_entries)
    # The Claude catalog may list plugins the Codex catalog does not; a plugin
    # the Codex catalog lists must carry the Claude catalog's pin.
    for name in sorted(codex_pins, key=str):
        if claude_pins.get(name) != codex_pins[name]:
            fail(claude_market_path, f"{name}: git-subdir pin must match in both marketplace catalogs")


def count_lines(text: str) -> int:
    """Count lines as editors and `wc -l` do: break on LF only, not on str.splitlines()'s other breaks."""
    return text.count("\n") + (bool(text) and not text.endswith("\n"))


def validate_agent_instructions() -> None:
    """AGENTS.md stays small enough for agents to follow, and CLAUDE.md only imports it."""
    claude = ROOT / "CLAUDE.md"
    # A symlink breaks on Windows checkouts, and Claude's Edit and Write tools refuse to write through one.
    if claude.is_symlink():
        fail(claude, "must be a regular file, not a symlink")
    elif not claude.exists():
        fail(claude, f"is required, holding only the {CLAUDE_IMPORT} import")
    elif not claude.is_file():
        fail(claude, "must be a regular file")
    # The one line, with at most one line ending (LF, or CRLF on a Windows checkout).
    elif claude.read_bytes().decode("utf-8", "replace") not in (
        CLAUDE_IMPORT,
        CLAUDE_IMPORT + "\n",
        CLAUDE_IMPORT + "\r\n",
    ):
        fail(claude, f"must hold only the {CLAUDE_IMPORT} import, so that AGENTS.md stays the one source of guidance")
    agents = ROOT / "AGENTS.md"
    if not agents.is_file():
        fail(agents, "is required")
        return
    try:
        lines = count_lines(agents.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        fail(agents, "must be valid UTF-8")
        return
    if lines > AGENTS_MAX_LINES:
        fail(agents, f"must stay at or below {AGENTS_MAX_LINES} lines (has {lines})")


def validate_cases(skill: Path) -> None:
    path = skill / "tests" / "prompts.md"
    if not path.is_file():
        fail(path, "is required for behavior testing")
        return
    text = path.read_text(encoding="utf-8")
    for index, heading in enumerate(REQUIRED_CASES):
        match = re.search(rf"(?m)^## {re.escape(heading)}\s*$", text)
        if not match:
            fail(path, f"missing '## {heading}'")
            continue
        next_heading = re.search(r"(?m)^## ", text[match.end() :])
        end = match.end() + next_heading.start() if next_heading else len(text)
        if not re.search(r"(?m)^- \S", text[match.end() : end]):
            fail(path, f"'## {heading}' needs at least one case")


def validate_frontmatter(path: Path, fields: dict, directory: str) -> None:
    allowed = ", ".join(sorted(ALLOWED_FRONTMATTER_KEYS))
    for key in sorted((key for key in fields if key not in ALLOWED_FRONTMATTER_KEYS), key=str):
        fail(path, f"frontmatter key {key!r} is not allowed; the allowed keys are {allowed} (ADR 0012)")
    for key in ("user-invocable", "disable-model-invocation"):
        if key in fields and not isinstance(fields[key], bool):
            fail(path, f"frontmatter {key} must be true or false")
    for key in ("license", "compatibility", "allowed-tools", "argument-hint"):
        if key in fields and not isinstance(fields[key], str):
            fail(path, f"frontmatter {key} must be a string")
    metadata = fields.get("metadata")
    if "metadata" in fields and not (
        isinstance(metadata, dict)
        and all(isinstance(key, str) and isinstance(value, str) for key, value in metadata.items())
    ):
        fail(path, "frontmatter metadata must be a mapping of strings to strings")
    name = fields.get("name")
    description = fields.get("description")
    if "name" not in fields:
        fail(path, "frontmatter name is missing")
    elif not isinstance(name, str):
        fail(path, "frontmatter name must be a string")
    else:
        if name != directory:
            fail(path, "frontmatter name must match the directory")
        if not 1 <= len(name) <= 64 or not NAME_RE.fullmatch(name):
            fail(path, "name must be 1-64 lowercase letters, digits, and single hyphens")
        if any(word in name for word in RESERVED_WORDS):
            fail(path, "name must not contain reserved words: " + ", ".join(RESERVED_WORDS))
    if "description" not in fields:
        fail(path, "frontmatter description is missing")
    elif not isinstance(description, str):
        fail(path, "frontmatter description must be a string")
    elif not 1 <= len(description) <= 1024:
        fail(path, "description must be 1-1024 characters")
    elif not description.strip():
        fail(path, "description must not be blank")
    elif description.startswith("Deprecated alias for ") and fields.get("disable-model-invocation") is True:
        fail(path, "deprecated aliases must allow Claude routines to invoke them by name")
    if any(isinstance(value, str) and XML_TAG_RE.search(value) for value in (name, description)):
        fail(path, "name and description must not contain XML tags")


def validate_skill(skill: Path) -> str:
    """Validate one skill and return its description, or "" when it has none."""
    path = skill / "SKILL.md"
    if not path.is_file():
        fail(path, "is required")
        return ""
    text = path.read_text(encoding="utf-8")
    fields = parse_frontmatter(path, text)
    if fields is not None:
        validate_frontmatter(path, fields, skill.name)
    description = fields.get("description") if fields is not None else None
    description = description if isinstance(description, str) else ""
    if count_lines(text) > 500:
        fail(path, "SKILL.md must stay at or below 500 lines")
    if "[TODO:" in text:
        fail(path, "contains an unfinished scaffold placeholder")

    for target in LINK_RE.findall(text):
        target = target.split("#", 1)[0]
        if not target or "://" in target or target.startswith(("#", "mailto:")):
            continue
        resolved = (skill / target).resolve()
        try:
            resolved.relative_to(skill.resolve())
        except ValueError:
            # A skill's paths resolve from its own directory, and other skills are invoked by name. Whether a
            # target exists is the link and anchor check's decision (ADR 0012).
            fail(path, f"reference escapes the skill directory: {target}")
    validate_cases(skill)
    return description


def is_plugin_namespace(name: str) -> bool:
    return name == "company-skills" or name in CLAUDE_BUNDLED_PLUGINS or name.endswith("-skills")


def skill_references(line: str) -> set[tuple[str, str]]:
    found = {
        (plugin, name)
        for plugin, name in BACKTICKED_SKILL_RE.findall(line)
        if plugin not in NOT_SKILL_NAMESPACES and name not in NOT_SKILL_NAMES and not name.isdigit()
    }
    found |= {(plugin, name) for plugin, name in PLAIN_SKILL_RE.findall(line) if is_plugin_namespace(plugin)}
    return found


def has_fallback(lines: list[str], number: int, plugin: str, name: str) -> bool:
    window = lines[max(0, number - FALLBACK_LINES) : number + 1 + FALLBACK_LINES]
    # The fallback and the plugin or skill name must share a sentence, so an
    # unrelated "is not available" next to the reference does not count.
    return any(
        FALLBACK_RE.search(sentence.lower()) and (plugin in sentence or f":{name}" in sentence)
        for line in window
        for sentence in re.split(r"(?<=[.;])\s+", line)
    )


def validate_skill_references(skills: list[Path]) -> None:
    """Fail on a reference to a skill company-skills does not ship, unless it is
    a `<plugin>:<skill>` reference to another plugin's skill with a fallback."""
    shipped = {skill.name for skill in skills}
    for skill in skills:
        for path in sorted(skill.rglob("*")):
            if not path.is_file() or path.suffix not in REFERENCE_SUFFIXES:
                continue
            if "tests" in path.relative_to(skill).parts:
                continue  # behaviour cases describe hosts and prompts, not instructions
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for number, line in enumerate(lines):
                for plugin, name in sorted(skill_references(line)):
                    if plugin == "company-skills":
                        if not fnmatch.filter(shipped, name):
                            fail(path, f"line {number + 1}: company-skills does not ship `{name}`")
                    elif not has_fallback(lines, number, plugin, name):
                        fail(
                            path,
                            f"line {number + 1}: `{plugin}:{name}` is another plugin's skill; within "
                            f"{FALLBACK_LINES} lines, a sentence naming it must say what to do when it cannot be loaded",
                        )
                for name in BARE_SKILL_RE.findall(line):
                    if not fnmatch.filter(shipped, name):
                        fail(
                            path,
                            f"line {number + 1}: `{name}` is not a company-skills skill; name it as "
                            "`<plugin>:<skill>` with a fallback",
                        )


def main() -> int:
    require_yaml()
    errors.clear()
    validate_manifests()
    validate_agent_instructions()
    skills = (
        sorted(path for path in SKILLS.iterdir() if path.is_dir() and not path.name.startswith("."))
        if SKILLS.is_dir() else []
    )
    if SKILLS.is_dir() and not skills:
        fail(SKILLS, "must contain at least one skill")
    # Every description loads at the start of every session. ADR 0012 reports the
    # total, which CI writes to the job summary, with no threshold.
    total = sum(len(validate_skill(skill)) for skill in skills)
    validate_skill_references(skills)
    count = len(skills)
    skill_count = f"{count} skill{'s' if count != 1 else ''}"
    print(f"Description total: {total} characters across {skill_count}.")
    if errors:
        print("Validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Validation passed ({skill_count}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
