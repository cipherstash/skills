"""What read.py, checkout.py and resolve_threads.py share: one way to call gh, and one way to name a pull request.

Every call names its host. A read that fails for a temporary reason is tried once more. A write goes through `gh`
directly and is never repeated. A bare pull request number means the repository at the clone's `origin` remote, and
a full URL overrides it.
"""

from __future__ import annotations

import json
import re
import subprocess
from typing import Any, NamedTuple, Optional

URL_RE = re.compile(
    r"^https?://(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<name>[^/]+)/pull/(?P<number>\d+)(?=[/?#]|$)")
# https://host/owner/name, ssh://git@host:22/owner/name, or git@host:owner/name, each with or without .git.
REMOTE_RE = re.compile(
    r"^(?:(?P<scheme>https?|ssh|git)://(?:[^@/]+@)?(?P<host>[^/:]+)(?::\d+)?/|(?:[^@/:]+@)?(?P<scp>[^/:]+):)"
    r"(?P<owner>[^/]+)/(?P<name>[^/]+?)(?:\.git)?/?$")
# How Claude Code cloud sessions and routines name origin: their own proxy to github.com.
PROXY_RE = re.compile(r"^http://(?:[^@/]+@)?(?:127\.0\.0\.1|localhost):\d+/git/(?P<owner>[^/]+)/(?P<name>[^/]+?)(?:\.git)?/?$")
GRAPHQL_REFUSED = "GraphQL is not available"
THREADS = """query($owner: String!, $name: String!, $number: Int!, $cursor: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    reviewThreads(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes { id isResolved resolvedBy { login } comments(first: 1) { nodes { databaseId } } }
    }
  } }
}"""
# A gateway or network failure, which a second try can get past. A refusal or a missing page is not one.
TEMPORARY_RE = re.compile(
    r"HTTP 5\d\d|error connecting to|dial tcp|no such host|i/o timeout|TLS handshake|context deadline exceeded"
    r"|Client\.Timeout|connection (?:reset|refused)|\bEOF\b|stream error|Something went wrong while executing")


class GhError(Exception):
    pass


class GraphQLRefused(GhError):
    pass


def gh(*args: str) -> Any:
    """Run gh once and return its JSON, or {} when it printed nothing. A write uses this, so it is never repeated."""
    try:
        result = subprocess.run(["gh", *args], capture_output=True, text=True)
    except OSError as exc:
        raise GhError(f"gh (GitHub CLI) is not installed or cannot run: {exc}") from exc
    if result.returncode != 0:
        # gh prints the pages it read before it fails, so its output counts only on exit 0.
        message = result.stderr.strip() or f"gh {' '.join(args[:2])} exited {result.returncode}"
        raise (GraphQLRefused if GRAPHQL_REFUSED in message else GhError)(message)
    try:
        return json.loads(result.stdout) if result.stdout.strip() else {}
    except ValueError as exc:
        raise GhError(f"gh returned invalid JSON: {exc}") from exc


def read(*args: str) -> Any:
    """Run gh for a read, once more when the first try fails for a temporary reason."""
    try:
        return gh(*args)
    except GhError as exc:
        if not TEMPORARY_RE.search(str(exc)):
            raise
    return gh(*args)


def get(host: str, path: str) -> Any:
    """One object over REST."""
    return read("api", "--method", "GET", "--hostname", host, path)


def get_pages(host: str, path: str) -> list:
    """Every page of a REST list, in order, each as GitHub returned it. gh follows GitHub's own link to the next page."""
    join = "&" if "?" in path else "?"
    pages = read("api", "--method", "GET", "--hostname", host, f"{path}{join}per_page=100", "--paginate", "--slurp")
    if not isinstance(pages, list):
        raise GhError(f"gh did not return pages for {path}")
    return pages


def get_list(host: str, path: str) -> list[dict]:
    """Every entry of a REST list."""
    pages = get_pages(host, path)
    if not all(isinstance(page, list) for page in pages):
        raise GhError(f"gh did not return pages of a list for {path}")
    return [entry for page in pages for entry in page]


def graphql(host: str, query: str, **variables: Any) -> Any:
    """One GraphQL read. A string goes as a string, so an owner named "true" stays one. A None is left out."""
    args = ["api", "graphql", "--hostname", host, "-f", f"query={query}"]
    for key, value in variables.items():
        if value is not None:
            args += ["-F" if isinstance(value, int) else "-f", f"{key}={value}"]
    return read(*args)


class Repo(NamedTuple):
    host: str
    owner: str
    name: str

    @property
    def path(self) -> str:
        return f"repos/{self.owner}/{self.name}"

    def same(self, other: "Repo") -> bool:
        return tuple(part.lower() for part in self) == tuple(part.lower() for part in other)


class Pull(NamedTuple):
    repo: Repo
    number: int

    @property
    def path(self) -> str:
        return f"{self.repo.path}/pulls/{self.number}"


def git(*args: str, cwd: Optional[str] = None) -> str:
    """Run git and return its stdout, or raise ValueError with its error."""
    result = subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd)
    if result.returncode != 0:
        raise ValueError(result.stderr.strip() or f"git {args[0]} exited {result.returncode}")
    return result.stdout.strip()


def ssh_host(alias: str) -> str:
    """The host an SSH remote reaches, since ~/.ssh/config can give it another name."""
    try:
        config = subprocess.run(["ssh", "-G", alias], capture_output=True, text=True).stdout
    except OSError:
        return alias
    host = next((line.split()[1] for line in config.splitlines() if line.startswith("hostname ")), alias)
    # GitHub also answers SSH on ssh.github.com, port 443. Its API is still github.com's.
    return "github.com" if host == "ssh.github.com" else host


def origin() -> tuple[Repo, str]:
    """The repository at `origin`, and the URL that names it."""
    urls = []
    # `get-url` applies insteadOf, which can shorten a GitHub URL or point one at a mirror. Try both.
    for command in (("remote", "get-url", "origin"), ("config", "--get-all", "remote.origin.url")):
        try:
            urls.append(git(*command).splitlines()[0])
        except (OSError, ValueError, IndexError):
            continue
    found = []
    for url in urls:
        match = PROXY_RE.match(url)
        if match:
            found.append((Repo("github.com", match["owner"], match["name"]), url))
            continue
        match = REMOTE_RE.match(url)
        if match:
            host = match["host"] or match["scp"]
            if match["scp"] or match["scheme"] == "ssh":
                host = ssh_host(host)
            found.append((Repo(host, match["owner"], match["name"]), url))
    if found:
        # A github.com URL names the repository, and the other one only says where Git fetches it from.
        return next((pair for pair in found if pair[0].host == "github.com"), found[0])
    raise GhError("a bare pull request number means the repository at `origin`, and "
                  + ("`origin`'s URL names no host, owner and repository" if urls else "there is no `origin` remote here")
                  + "; pass the pull request's URL")


def pull_from_url(url: object) -> Pull:
    match = URL_RE.match(url) if isinstance(url, str) else None
    if not match:
        raise GhError(f"cannot parse pull request URL: {url!r}")
    return Pull(Repo(match["host"], match["owner"], match["name"]), int(match["number"]))


def find_pull(target: str) -> Pull:
    """The pull request a number or a URL names."""
    if URL_RE.match(target):
        return pull_from_url(target)
    if target.isascii() and target.isdigit():
        return Pull(origin()[0], int(target))
    raise GhError(f"pass a PR number or URL, not {target!r}")


def read_pull(target: str) -> tuple[Pull, dict]:
    """The pull request as REST gives it. Its own URL names its repository, which may have been renamed."""
    asked = find_pull(target)
    node = get(asked.repo.host, asked.path)
    if not isinstance(node, dict) or "head" not in node:
        raise GhError(f"GitHub returned no pull request for {asked.path}")
    return pull_from_url(node.get("html_url")), node


def group_threads(comments: list[dict]) -> dict[int, list[dict]]:
    """A pull request's inline comments over REST, as threads. A thread's id is the REST id of its first comment."""
    by_id = {c["id"]: c for c in comments}

    def root(comment: dict) -> int:
        while comment.get("in_reply_to_id") in by_id:
            comment = by_id[comment["in_reply_to_id"]]
        return comment.get("in_reply_to_id") or comment["id"]

    groups: dict[int, list[dict]] = {}
    for comment in sorted(comments, key=lambda c: c["id"]):
        groups.setdefault(root(comment), []).append(comment)
    return {group[0]["id"]: group for group in groups.values()}


def graphql_threads(pull: Pull) -> dict[int, dict]:
    """Every review thread's GraphQL node, by thread id. Raises GraphQLRefused where the host refuses GraphQL."""
    threads: dict[int, dict] = {}
    cursor = None
    while True:
        answer = graphql(pull.repo.host, THREADS, owner=pull.repo.owner, name=pull.repo.name, number=pull.number,
                         cursor=cursor)
        try:
            page = answer["data"]["repository"]["pullRequest"]["reviewThreads"]
            threads.update({node["comments"]["nodes"][0]["databaseId"]: node
                            for node in page["nodes"] if node["comments"]["nodes"]})
            more, cursor = page["pageInfo"]["hasNextPage"], page["pageInfo"]["endCursor"]
        except (KeyError, TypeError) as exc:
            raise GhError("unexpected GraphQL response for the review threads") from exc
        if not more:
            return threads
