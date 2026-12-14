"""Check the GitHub command forms in published skills (ADRs 0026 and 0027)."""

import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = Path("plugins/company-skills/skills")
THREAD_SCRIPTS = {
    Path("using-github/scripts/_github.py"),
    Path("using-github/scripts/resolve_threads.py"),
}
# These fixtures compare argv in fake gh processes. They make no GitHub calls.
THREAD_FIXTURES = {
    Path("using-github/tests/test_read_feedback.py"),
    Path("using-github/tests/test_read_lists.py"),
    Path("using-github/tests/test_resolve_threads.py"),
}

# Match both shell words and quoted argument lists in scripts.
ARGV_SEP = r"""["']\s*,\s*["']"""
SHELL_SEP = r"""["']?\s+["']?"""
CLI = re.compile(rf"\bgh(?:{ARGV_SEP}|{SHELL_SEP})(?:pr|issue|repo|search|stack)\b")
MCP = re.compile(
    r"\b(?:mcp__github(?:__\w+)?|mcp__codex_apps__github(?:_\w+)?|"
    r"github/gh-stack|pull_request_read|issue_read|issue_write|sub_issue_write|get_file_contents|"
    r"search_issues|search_pull_requests|get_label|add_issue_comment|"
    r"list_pull_requests|create_pull_request|update_pull_request)\b",
)
GRAPHQL = re.compile(
    rf"""\bapi(?:{ARGV_SEP}|{SHELL_SEP})/?graphql\b|(?:https?://[^/\s"']+)?/api/graphql\b"""
    r"""|https?://[^/\s"'<>]+/graphql\b|\.graphql\s*\("""
    r"""|\bgh["']?[ \t]+["']?api["']?[ \t]+["']?-[^\n`]*?[ \t]+["']?/?graphql\b"""
    rf"""|\bapi{ARGV_SEP}-[^"'\n]+(?:{ARGV_SEP}[^"'\n]+)*?{ARGV_SEP}/?graphql\b""",
)
LEASE = re.compile(r"""(?<![\w-])--force-with-lease\b(?!=([^\s`"'<>:]|<[^>\n]+>)+:)""")


def violations(path: Path, source: str):
    """Yield one diagnostic per banned form, using the path within the skills root."""
    checks = [
        (CLI, "use gh api over REST"),
        (MCP, "use gh api instead of a GitHub tool or extension"),
        (LEASE, "give the lease a ref and its recorded commit"),
    ]
    if path not in THREAD_SCRIPTS:
        checks.append((GRAPHQL, "only the shared review-thread scripts may call GraphQL"))
    for pattern, message in checks:
        for match in pattern.finditer(source):
            if pattern is GRAPHQL and path in THREAD_FIXTURES:
                start = source.rfind("\n", 0, match.start()) + 1
                if re.search(r"""[!=]=\s*\[["']$""", source[start:match.start()]):
                    continue
            yield source.count("\n", 0, match.start()) + 1, message


def main() -> int:
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", SKILLS], cwd=ROOT)
    failed = False
    for name in tracked.decode().split("\0"):
        if not name:
            continue
        path = Path(name)
        try:
            data = (ROOT / path).read_bytes()
        except FileNotFoundError:
            # A local check may run before deletions are staged.
            continue
        if b"\0" in data:
            continue
        for line, message in sorted(violations(path.relative_to(SKILLS), data.decode("utf-8"))):
            print(f"{path}:{line}: {message}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
