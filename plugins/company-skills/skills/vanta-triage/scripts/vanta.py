#!/usr/bin/env python3
"""Fetch open Vanta vulnerabilities, group them into issues, and reconcile with Linear.

Usage:
  vanta.py fetch [--out FILE] [--config FILE] [--with-observation]
  vanta.py plan --findings FILE --issues FILE [FILE ...] [--config FILE] [--today YYYY-MM-DD]
                [--rescan-days N] [--reopen-days N]

Standard library only. Python 3.9+.

fetch
  Authenticates with the Vanta API (OAuth client credentials, read scope) and
  writes every active vulnerability, joined to its vulnerable asset, as
  normalised findings JSON. Credentials come from VANTA_CLIENT_ID and
  VANTA_CLIENT_SECRET, or from the JSON file named by VANTA_ENV_FILE with
  client_id and client_secret keys. With none of these set, requests go
  without an Authorization header, for an environment whose network secret
  (OAuth 2.0 client credentials for api.vanta.com) adds it; a missing or
  misconfigured secret then shows as HTTP 401 or 403. Exits 1 on a half-set
  credential pair, an unreadable VANTA_ENV_FILE, or an API error, with the
  reason on stderr.

  Each finding:
    id, advisory (CVE or GHSA), severity (CRITICAL|HIGH|MEDIUM|LOW), cvss,
    kind ("dependency" from GitHub/Dependabot, "container" from AWS
    Inspector), target (owner/repo for dependency, image name for
    container), repo (owner/repo for dependency; for container, the source
    repo from the config's images map, or null), ecosystem (npm, rust, go,
    ...; "os" for container), package, affected (version range; the
    installed version for container), fixed_version (null when Vanta has
    none), sla (YYYY-MM-DD), detected (YYYY-MM-DD), url (Dependabot alert
    or Inspector finding), advisory_url, summary (first sentence of the
    description).

plan
  Reads findings (from fetch) and the Linear issues in the tracking
  project, and prints one JSON document:
    groups   one entry per issue Vanta findings call for. Dependency
             findings group by (repo, ecosystem, package); container
             findings group by (source repo, package) across every image
             built from that repo — one base-image fix clears them all —
             or by (image, package) when the image is not in the config. A
             container group with a repo also carries source_images, every
             image the config maps to that repo; an issue titled for any of
             them fits the group. Each carries key, kind
             (remediate | track-upstream | assess-container), severity,
             priority (Linear 1-4), sla, images (container only), targets (highest fixed version
             per major line), advisories, title, description (Markdown),
             advisory_digest (the description's "Advisory set:" value: a
             hash of each advisory's id, affected range and fix, plus the
             images for a container group), match (the open Linear issue it
             maps to, or null).
    actions  create | retarget | refresh | reopen | resolve | guard | keep |
             await-rescan | scan-review | canceled | realign | damaged, one per group or unmatched open issue, each with
             the reason. Each open issue serves at most one group; an open
             issue that fits a group another issue already serves is listed
             in the first such group's duplicates, never resolved. An issue
             keyed container:<image>:<pkg> still fits once the image is
             mapped to a repo, and is refreshed to the new key. The digest in an
             issue's generated section (from the first "## Vulnerability" to
             the end of the first "Vanta key:" line after it) is the only
             test of whether it is current, for every group kind: refresh
             keeps the issue's title but its digest differs from the group's
             (or it has none). A container group is judged, and written, with
             every image the issue's advisory block already lists beside the
             ones Vanta reports, since Vanta alternates between images: an
             image dropping out is a keep with images_dropped (a scanning
             signal), never a refresh, and an added image or any change to
             the advisories refreshes, keeping the dropped images listed. An explicit config mapping
             to another repo prunes that image from the old issue instead. Groups for the new repo
             require current findings; the config alone never creates findings.
             Only images from a block its digest seals are kept, and an
             issue whose advisory block fails that check is refreshed. retarget and refresh carry patch, a save_issue
             patch to pass verbatim: a replace of that span, or a prepend for
             an issue with no such span. An action whose issue the plan saw
             without a whole generated section (no description, or a list
             result truncated before its "Vanta key:" line) and not from
             get_issue carries fetch_description: true (and no patch); add
             get_issue's result and rerun. A fetched description with generated
             markers but no complete key becomes damaged: preserve its text,
             report it for human repair and withhold matching groups.
             A retarget or keep
             whose issue was matched by title alone and also fits other
             groups carries ambiguous: [group keys]; the issue's description
             (with its "Vanta key:" line) settles it. An ambiguous open candidate
             hidden by cancellation still gets a fetch-only keep with issue and
             ambiguous keys, but no group key until its ownership is settled.
             await-rescan replaces create when a matching issue was closed
             as Done within --rescan-days (default 7) of --today, its version
             covers the targets, and its digest equals the group's: Vanta has
             not rescanned yet. A closed issue seen without a description
             gives await-rescan with fetch_description: true.
             reopen replaces create when, short of await-rescan, an issue
             closed as Done within --reopen-days (default 14) of --today
             carries a "Vanta key:" line for the group: Vanta reports its
             finding again. It carries title (the group's title when a
             retarget would change it, else the issue's own) and, when the
             generated section is not current, patch. A matching closed issue
             seen without its description gives reopen with
             fetch_description: true; once fetched, one with no key line
             gives create.
             canceled replaces create, await-rescan and reopen when an issue
             cancelled within --reopen-days of --today (by canceledAt; a
             state named Duplicate does not count) carries a "Vanta key:"
             line for the group and a valid sealed block with the same advisory set and targets:
             report only, no write. Image scan coverage does not change the accepted risk.
             One seen without its description gives canceled with fetch_description: true.
             A changed risk uses an open issue or creates a new one with relatedTo listing prior
             cancelled issue ids; the cancelled issues remain unchanged.
             realign follows the action of a group's open or reopened issue,
             once that action needs no fetch and is not ambiguous,
             when the issue's priority (1-4; none counts as least urgent) is
             less urgent than the group's, or its due date is later than the
             group's sla or missing while sla is set. It carries only the
             stricter fields (priority, dueDate) and a reason naming the old
             value, the new one, and Vanta's severity or SLA. It never
             relaxes a value.
             guard replaces every resolve when the mass-resolve guard trips
             (see guard below); its reason says why it was withheld.
    guard    null, or why every resolve was withheld: findings is empty while
             open package issues exist, or resolves would exceed 5 and exceed
             half the open package issues. A partial Vanta response looks
             exactly like everything being fixed.
    unparsed open Linear issues whose title is not a recognised Vanta
             package title, left untouched.

  --issues takes one or more files, each saved as the connector returned it:
  a list_issues page (an object with an "issues" array and a boolean
  "hasNextPage", every issue carrying each field in LIST_FIELDS, null when
  empty) or a get_issue result (a bare issue, or {"issue": {...}}, carrying
  each field in ISSUE_FIELDS, its description whole); a host-saved list of
  {"type": "text"} blocks is unwrapped first. A bare array, a missing field
  or "hasNextPage", a description cut off inside the generated section, or
  any other shape exits 2 naming the file: the fetch is redone, never
  repaired by hand. Issues carry id or identifier, title, status or state (a
  string or an object with name and type), statusType, completedAt,
  canceledAt, priority (an integer or {"value", "name"}), and dueDate. An issue whose state type is completed (or named Done) is done,
  canceled (or named Canceled or Duplicate) is ignored, and anything else is
  open. A description line "Vanta key: `<key>`" takes precedence over the
  title for matching. Records that share any of id, identifier or uuid are
  one issue and are merged; a get_issue result's description (even an empty
  one) wins over a list's. Every issue id the plan emits (match, duplicates,
  issue) is the issue's identifier (CIP-123) whenever any record carries it.

  Exits 2 on bad usage or unreadable input.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

API = "https://api.vanta.com"
SCOPE = "vanta-api.all:read"
SEVERITY_RANK = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
PRIORITY = {"CRITICAL": 1, "HIGH": 2, "MEDIUM": 3, "LOW": 4}
DONE_STATES = {"done", "completed"}
CANCELED_STATES = {"canceled", "cancelled", "duplicate"}
NO_FIX = {None, "", "notavailable", "none", "n/a"}
DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "references" / "config.json"

DEPENDABOT_RE = re.compile(r"^https://github\.com/(?P<repo>[^/]+/[^/]+)/security/dependabot/\d+")
PACKAGE_RE = re.compile(r"^(?P<eco>[a-z0-9]+)-(?P<pkg>\S+?)(?:\s+(?P<range>[<>=!~^].*))?$")
OS_PACKAGE_RE = re.compile(r"^(?P<pkg>[^:\s]+):(?P<ver>\S+)$")
KEY_LINE_RE = re.compile(r"Vanta key:\s*`([^`]+)`")
DIGEST_LINE_RE = re.compile(r"Advisory set:\s*`([0-9a-f]+)`")
TITLE_RES = [
    ("remediate", re.compile(r"^\[Vanta\] Remediate (?P<pkg>[^\s\"]+) to (?P<ver>\S.*?) \((?P<where>[^()]+)\)\s*$")),
    ("track-upstream", re.compile(r"^\[Vanta\] Track upstream fix for (?P<pkg>\S+) \((?P<where>[^()]+)\)\s*$")),
    ("assess", re.compile(r"^\[Vanta\] Assess (?P<pkg>\S+)\b.*\((?P<where>[^()]+?)(?: image)?\)\s*$")),
]


# ---------------------------------------------------------------- versions

PY_SUFFIX = re.compile(
    r"^(?:[-_.]?(?P<pre>a|alpha|b|beta|c|rc|pre|preview)[-_.]?(?P<pre_n>\d*))?"
    r"(?:[-_.]?(?:post|rev|r)[-_.]?(?P<post>\d*))?"
    r"(?:[-_.]?(?P<dev>dev)[-_.]?(?P<dev_n>\d*))?$", re.I)
PY_PRE = {"a": "a", "alpha": "a", "b": "b", "beta": "b"}


def version_key(version: str) -> tuple:
    """Order versions: numeric release parts, then pre-release, post-release, and dev-release.

    A `-` suffix is a semver pre-release (1.2.3-rc.1); a dashless suffix is read as PEP 440
    (1.2.3rc1, 1.2.3.post1, 1.2.3.dev1). Any other suffix is ignored."""
    v = version.strip().lstrip("vV=")
    v = v.split("+", 1)[0]
    if ":" in v and v.split(":", 1)[0].isdigit():  # Debian epoch
        v = v.split(":", 1)[1]
    m = re.match(r"(\d+(?:\.\d+)*)(.*)$", v)
    py = PY_SUFFIX.match(m.group(2)) if m and m.group(2) and not m.group(2).startswith("-") else None
    pre_key, post_key, dev_key = (1,), (-1,), (1,)
    if py and (py["pre"] or py["post"] is not None or py["dev"]):
        parts = [int(p) for p in m.group(1).split(".")]
        if py["pre"]:
            label = PY_PRE.get(py["pre"].lower(), "rc")
            pre_key = (0, ((1, label), (0, int(py["pre_n"] or 0))))
        elif py["dev"] and py["post"] is None:
            pre_key = (-1,)  # 1.2.3.dev1 precedes every 1.2.3 pre-release
        if py["post"] is not None:
            post_key = (int(py["post"] or 0),)
        if py["dev"]:
            dev_key = (0, int(py["dev_n"] or 0))
    else:
        release, _, pre = v.partition("-")
        parts = []
        for piece in release.split("."):
            d = re.match(r"\d+", piece)
            parts.append(int(d.group()) if d else 0)
        if pre:
            pre_key = (0, tuple((0, int(p)) if p.isdigit() else (1, p) for p in pre.split(".")))
    while len(parts) > 3 and parts[-1] == 0:
        parts.pop()
    while len(parts) < 3:
        parts.append(0)
    return (tuple(parts), pre_key, post_key, dev_key)


def major_line(version: str) -> str:
    """The compatibility line a version belongs to: major, or 0.minor for 0.x."""
    parts = version_key(version)[0]
    return f"0.{parts[1]}" if parts[0] == 0 else str(parts[0])


def max_per_line(versions) -> list[str]:
    best: dict[str, str] = {}
    for v in versions:
        line = major_line(v)
        if line not in best or version_key(v) > version_key(best[line]):
            best[line] = v
    return sorted(best.values(), key=version_key, reverse=True)


# ---------------------------------------------------------------- fetch

def load_credentials() -> tuple[str, str] | None:
    """The client id and secret, or None when none is set and a network secret supplies the token."""
    cid, secret = os.environ.get("VANTA_CLIENT_ID"), os.environ.get("VANTA_CLIENT_SECRET")
    if cid and secret:
        return cid, secret
    env_file = os.environ.get("VANTA_ENV_FILE")
    if env_file:
        try:
            data = json.loads(Path(env_file).read_text())
            return data["client_id"], data["client_secret"]
        except (OSError, ValueError, KeyError) as exc:
            raise SystemExit(f"error: cannot read client_id/client_secret from VANTA_ENV_FILE={env_file}: {exc}")
    if cid or secret:
        missing = "VANTA_CLIENT_SECRET" if cid else "VANTA_CLIENT_ID"
        raise SystemExit(f"error: {missing} is unset; set both VANTA_CLIENT_ID and VANTA_CLIENT_SECRET, or neither "
                         "when a network secret supplies the token")
    return None


def http_json(req: urllib.request.Request, hint: str = "") -> dict:
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            # Vanta descriptions can carry raw control characters; strict=False accepts them.
            return json.loads(resp.read().decode("utf-8"), strict=False)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:500]
        raise SystemExit(f"error: {req.get_method()} {req.full_url} -> HTTP {exc.code}: {body}"
                         + (hint if exc.code in (401, 403) else ""))
    except urllib.error.URLError as exc:
        raise SystemExit(f"error: {req.full_url}: {exc.reason} (is api.vanta.com allowed by the network policy?)")


def token() -> str | None:
    """A bearer token, or None when a network secret adds the Authorization header instead."""
    creds = load_credentials()
    if creds is None:
        return None
    cid, secret = creds
    body = json.dumps({"client_id": cid, "client_secret": secret, "grant_type": "client_credentials", "scope": SCOPE})
    req = urllib.request.Request(f"{API}/oauth/token", data=body.encode(), headers={"Content-Type": "application/json"})
    return http_json(req)["access_token"]


def get_all(path: str, bearer: str | None) -> list[dict]:
    out, cursor = [], None
    headers = {"Authorization": f"Bearer {bearer}"} if bearer else {}
    hint = ("" if bearer else " (no Vanta credentials set in the environment: check that a network secret for "
            f"api.vanta.com is configured, with scope {SCOPE})")
    while True:
        params = {"pageSize": 100}
        if cursor:
            params["pageCursor"] = cursor
        req = urllib.request.Request(f"{API}{path}?{urllib.parse.urlencode(params)}", headers=headers)
        results = http_json(req, hint)["results"]
        out.extend(results["data"])
        if not results["pageInfo"].get("hasNextPage"):
            return out
        cursor = results["pageInfo"]["endCursor"]


def first_sentence(text: str | None) -> str:
    text = " ".join((text or "").split())
    m = re.match(r"(.{20,300}?[.!?])(\s|$)", text)
    return m.group(1) if m else text[:300]


def advisory_url(vuln: dict) -> str | None:
    urls = vuln.get("relatedUrls") or []
    for u in urls:
        if "github.com/advisories/GHSA-" in u:
            return u
    return urls[0] if urls else None


def normalise(vuln: dict, assets: dict, config: dict) -> dict:
    asset = assets.get(vuln.get("targetId")) or {}
    ident = (vuln.get("packageIdentifier") or "").strip()
    fixed = vuln.get("fixedVersion")
    fixed = None if (fixed or "").strip().lower() in NO_FIX else fixed.strip()
    finding = {
        "id": vuln["id"],
        "advisory": vuln.get("name") or f"Vanta finding {vuln['id']}",
        "severity": (vuln.get("severity") or "MEDIUM").upper(),
        "cvss": vuln.get("cvssSeverityScore"),
        "fixed_version": fixed,
        "sla": (vuln.get("remediateByDate") or "")[:10] or None,
        "detected": (vuln.get("firstDetectedDate") or "")[:10] or None,
        "url": vuln.get("externalURL"),
        "advisory_url": advisory_url(vuln),
        "summary": first_sentence(vuln.get("description")),
    }
    dependabot = DEPENDABOT_RE.match(vuln.get("externalURL") or "")
    m = PACKAGE_RE.match(ident)
    if dependabot and m:
        finding.update(kind="dependency", target=dependabot["repo"], repo=dependabot["repo"],
                       ecosystem=m["eco"], package=m["pkg"], affected=(m["range"] or "").strip() or None)
        return finding
    image = asset.get("name") or vuln.get("externalId") or "unknown"
    os_pkg = OS_PACKAGE_RE.match(ident)
    container = asset.get("assetType") == "CONTAINER_REPOSITORY" or bool(os_pkg)
    repo = dependabot["repo"] if dependabot and not container else (config.get("images", {}).get(image) or {}).get("repo")
    finding.update(kind="container" if container else "dependency",
                   target=dependabot["repo"] if dependabot and not container else image, repo=repo,
                   ecosystem="os" if os_pkg else (m["eco"] if m else "unknown"),
                   package=os_pkg["pkg"] if os_pkg else (m["pkg"] if m else ident or "unknown"),
                   affected=os_pkg["ver"] if os_pkg else (m["range"] if m else None))
    return finding


def cmd_fetch(args) -> int:
    config = load_config(args.config)
    bearer = token()
    vulns = get_all("/v1/vulnerabilities", bearer)
    assets = {a["id"]: a for a in get_all("/v1/vulnerable-assets", bearer)}
    findings = [normalise(v, assets, config) for v in vulns if not v.get("deactivateMetadata")]
    output = {"observation_id": uuid.uuid4().hex, "findings": findings} if args.with_observation else findings
    text = json.dumps(output, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n")
        print(f"{len(findings)} findings written to {args.out}", file=sys.stderr)
    else:
        print(text)
    return 0


# ---------------------------------------------------------------- plan

def load_config(path: str | None) -> dict:
    p = Path(path) if path else DEFAULT_CONFIG
    try:
        return json.loads(p.read_text())
    except FileNotFoundError:
        if path:
            raise SystemExit(f"error: config not found: {path}")
        return {}
    except ValueError as exc:
        raise SystemExit(f"error: invalid config {p}: {exc}")


def short(repo: str) -> str:
    return repo.split("/")[-1]


def place(g: dict) -> str:
    """Where a dependency group lives: the repo's short name, or the Vanta asset name when the repo is unknown."""
    return short(g["repo"]) if g["repo"] else g["target"]


def group_key(f: dict) -> str:
    """Keeps the package's spelling (Go module paths are case-sensitive); compare keys with same_key()."""
    if f["kind"] == "container":
        return f"container:{f['repo'] or f['target']}:{f['package']}"
    return f"dependency:{f['repo'] or f['target']}:{f['ecosystem']}:{f['package']}"


def same_key(a: str, b: str) -> bool:
    return a.lower() == b.lower()


def group_findings(findings: list[dict]) -> list[dict]:
    buckets: dict[str, list[dict]] = {}
    for f in findings:
        buckets.setdefault(group_key(f).lower(), []).append(f)
    groups = []
    for items in buckets.values():
        first = items[0]
        key = group_key(first)
        severity = max((f["severity"] for f in items), key=lambda s: SEVERITY_RANK.get(s, 0))
        fixes = [f["fixed_version"] for f in items if f["fixed_version"]]
        unfixed = [f for f in items if not f["fixed_version"]]
        if first["kind"] == "container":
            kind = "assess-container"
        elif fixes:
            kind = "remediate"
        else:
            kind = "track-upstream"
        advisories: dict[tuple, dict] = {}
        for f in items:  # one row per advisory and affected range: an advisory can span several version lines
            a = advisories.setdefault((f["advisory"], f["affected"]), {"id": f["advisory"], "url": f["advisory_url"], "cvss": f["cvss"],
                                                     "fixed_version": f["fixed_version"], "affected": f["affected"],
                                                     "summary": f["summary"], "findings": []})
            if f["url"] and f["url"] not in a["findings"]:
                a["findings"].append(f["url"])
        slas = sorted(f["sla"] for f in items if f["sla"])
        groups.append({
            "key": key, "kind": kind, "target": first["target"], "repo": first["repo"],
            "ecosystem": first["ecosystem"], "package": first["package"], "severity": severity,
            "priority": PRIORITY.get(severity, 3), "sla": slas[0] if slas else None,
            "targets": max_per_line(fixes), "unfixed_advisories": sorted({f["advisory"] for f in unfixed}),
            "advisories": sorted(advisories.values(), key=lambda a: -(a["cvss"] or 0)),
            "finding_count": len(items),
            "images": sorted({f["target"] for f in items}) if first["kind"] == "container" else [],
        })
        groups[-1]["advisory_digest"] = advisory_digest(groups[-1])
    groups.sort(key=lambda g: (g["priority"], g["sla"] or "9999", g["key"]))
    for g in groups:
        g["title"] = render_title(g)
        g["description"] = render_description(g)
    return groups


BLOCK_SCHEMA = 1
# Characters escaped as \uXXXX inside the advisory block's JSON strings, so no value can end the generated span
# ("Vanta key:", "Advisory set:") or the fence (```), or be rewritten as Markdown by Linear.
BLOCK_ESCAPE = re.compile(r"[:`|<>&*_\[\]~#]")


def advisory_digest(g: dict) -> str:
    """Fingerprint of what remediation reads from the generated section: the advisory block's schema, the group's
    key and targets, each advisory's id, affected range and fix (not CVSS or alert links), and the affected images.
    vanta-remediate's checks.py recomputes it from the block, so the payload and algorithm must stay identical."""
    rows = sorted([a["id"] or "", a["affected"] or "", a["fixed_version"] or ""] for a in g["advisories"])
    payload = {"schema": BLOCK_SCHEMA, "key": g["key"], "targets": list(g["targets"]), "images": sorted(g["images"]),
               "rows": rows}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12]


def block_json(value) -> str:
    """JSON with every string value escaped by BLOCK_ESCAPE; json.loads reads it back unchanged."""
    if isinstance(value, str):
        return BLOCK_ESCAPE.sub(lambda m: f"\\u{ord(m.group()):04x}", json.dumps(value))
    if isinstance(value, list):
        return "[" + ", ".join(block_json(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(k)}: {block_json(v)}" for k, v in value.items()) + "}"
    return json.dumps(value)


def advisory_block(g: dict) -> list[str]:
    """The machine-readable advisory block remediation reads: a fenced JSON object, one advisory per line."""
    container = g["kind"] == "assess-container"
    head = {"schema": BLOCK_SCHEMA, "kind": "container" if container else "dependency", "key": g["key"],
            "repo": g["repo"], "asset": None if container or g["repo"] else g["target"],
            "ecosystem": g["ecosystem"], "package": g["package"], "targets": list(g["targets"]),
            "images": sorted(g["images"])}
    advisories = [{"id": a["id"], "affected": a["affected"], "fixed_version": a["fixed_version"]}
                  for a in g["advisories"]]
    body = block_json(head)[:-1] + ', "advisories": [\n'
    body += ",\n".join("  " + block_json(a) for a in advisories) + "\n]}"
    return ["```json", *body.split("\n"), "```"]


SPAN_MARKERS = re.compile(r"(Vanta key|Advisory set):")


def cell(text: str) -> str:
    """A Markdown table cell: | would split the cell, even inside a code span; a newline would end the row."""
    return " ".join(text.split("\n")).replace("|", "\\|")


def display_only(text: str) -> str:
    """Human-facing text above the advisory block: a value spelling "Vanta key:" or "Advisory set:" would end the
    generated span early or forge its digest, so its colon becomes U+2236 (display only; the block keeps the value)."""
    return SPAN_MARKERS.sub(lambda m: m.group(1) + "\u2236", text)


def generated_span(description: str) -> str | None:
    """The generated section: from the first "## Vulnerability" to the end of the first "Vanta key:" line after it.
    None when that line is not whole ("Vanta key: `<key>`"): a description cut inside it would be patched as if the
    cut were its end, leaving the rest of the original line behind."""
    start = description.find("## Vulnerability")
    if start < 0:
        return None
    key = description.find("Vanta key:", start)
    if key < 0:
        return None
    end = description.find("\n", key)
    end = end if end >= 0 else len(description)
    return description[start:end] if KEY_LINE_RE.match(description, key, end) else None


BLOCK_RE = re.compile(r"^```json\n(.*?)\n```$", re.S | re.M)


def valid_block(block) -> bool:
    """Match vanta-remediate's schema and identity checks before trusting a saved block."""
    def string(value):
        return isinstance(value, str) and bool(value)

    def optional(value):
        return value is None or string(value)

    if not isinstance(block, dict) or block.get("schema") != BLOCK_SCHEMA:
        return False
    if block.get("kind") not in ("dependency", "container"):
        return False
    if not all(string(block.get(k)) for k in ("key", "ecosystem", "package")):
        return False
    if not all(k in block and optional(block[k]) for k in ("repo", "asset")):
        return False
    if not all(isinstance(block.get(k), list) and all(string(v) for v in block[k]) for k in ("targets", "images")):
        return False
    advisories = block.get("advisories")
    if not isinstance(advisories, list) or not advisories:
        return False
    for advisory in advisories:
        if not isinstance(advisory, dict) or set(advisory) != {"id", "affected", "fixed_version"}:
            return False
        if not string(advisory["id"]) or not optional(advisory["affected"]) or not optional(advisory["fixed_version"]):
            return False
    if block["kind"] == "dependency":
        return block["key"] == f"dependency:{block.get('repo') or block.get('asset')}:{block['ecosystem']}:{block['package']}"
    if block.get("repo"):
        return block["key"] == f"container:{block['repo']}:{block['package']}"
    return any(block["key"] == f"container:{image}:{block['package']}" for image in block["images"])


def trusted_block(description: str) -> dict | None:
    """The generated section's advisory block, or None when it has no readable block or the block
    fails its integrity check: its recomputed digest must equal the section's "Advisory set:" value, as
    vanta-remediate's checks.py requires. An image added to the block by hand is never carried forward."""
    span = generated_span(description) or ""
    blocks, d, key = BLOCK_RE.findall(span), DIGEST_LINE_RE.search(span), KEY_LINE_RE.search(span)
    if len(blocks) != 1 or not d or not key:
        return None
    try:
        block = json.loads(blocks[0])
        if not valid_block(block) or block["key"] != key.group(1):
            return None
        sealed = {"key": block["key"], "targets": block["targets"], "images": block["images"],
                  "advisories": [{"id": a["id"], "affected": a["affected"], "fixed_version": a["fixed_version"]}
                                 for a in block["advisories"]]}
        if advisory_digest(sealed) != d.group(1):
            return None
    except ValueError:
        return None
    return block


def risk_signature(block: dict) -> tuple:
    """The accepted advisory set and targets, independent of image scan coverage and display order."""
    rows = sorted((a["id"] or "", a["affected"] or "", a["fixed_version"] or "") for a in block["advisories"])
    return tuple(sorted(block["targets"])), tuple(rows)


def as_tracked(g: dict, issue: dict) -> tuple[dict, list[str]]:
    """The group as the issue should record it, and the images it lists that Vanta did not report this run.

    Vanta alternates between the images it reports, so an image dropping out is a scanning signal, never a rewrite:
    a container group keeps previously listed images unless the config explicitly maps them to another repo. Its
    digest and description cover that union, so a dropped image leaves the issue current, and an added image, explicit remapping, or
    a changed advisory set makes it stale. Any other group, or an issue with no readable block, is the group as is."""
    old = issue["block_images"] if g["kind"] == "assess-container" and issue.get("described") else None
    retained = set(old or ()) - set(g.get("remapped_images", []))
    dropped = sorted(retained - set(g["images"]))
    if not dropped:
        return g, []
    tracked = {**g, "images": sorted(set(g["images"]) | retained)}
    tracked["advisory_digest"] = advisory_digest(tracked)
    tracked["description"] = render_description(tracked)
    return tracked, dropped


def description_patch(description: str, section: str) -> list[dict]:
    """save_issue patch that swaps the generated section in, or prepends it to an issue filed before this format."""
    span = generated_span(description)
    if span is not None:
        return [{"op": "replace", "old_string": span, "new_string": section}]
    return [{"op": "prepend", "text": section + ("\n\n---\n\n" if description.strip() else "")}]


def where(g: dict) -> str:
    if g["kind"] == "assess-container":
        return " + ".join(g["images"]) + (" images" if len(g["images"]) > 1 else " image")
    return place(g)


def render_title(g: dict) -> str:
    if g["kind"] == "remediate":
        return f"[Vanta] Remediate {g['package']} to {' / '.join(g['targets'])} ({where(g)})"
    if g["kind"] == "track-upstream":
        return f"[Vanta] Track upstream fix for {g['package']} ({where(g)})"
    unique = list(dict.fromkeys(a["id"] for a in g["advisories"]))
    ids = ", ".join(unique[:3]) + (" …" if len(unique) > 3 else "")
    return f"[Vanta] Assess {g['package']} {ids} ({where(g)})"


def render_description(g: dict) -> str:
    sev = g["severity"].title()
    lines = ["## Vulnerability", ""]
    if g["kind"] == "assess-container":
        lines += [f"**Package:** `{g['package']}` {g['advisories'][0]['affected'] or ''} (OS package)".rstrip(),
                  "**Images:** " + ", ".join(f"`{i}`" for i in g["images"])
                  + (f", built from `{g['repo']}`" if g["repo"] else ", source repo unknown")]
    else:
        lines += [f"**Package:** `{g['package']}` ({g['ecosystem']})",
                  f"**Repo:** `{g['repo']}`" if g["repo"] else f"**Asset:** `{g['target']}` (source repo unknown)"]
    if g["targets"]:
        lines.append("**Fix version:** " + " / ".join(f"`>= {t}`" for t in g["targets"]))
    else:
        lines.append("**Fix version:** none available from Vanta")
    lines += [f"**Severity:** {sev}" + (f", Vanta SLA {g['sla']}" if g["sla"] else ""), "",
              "### Advisories", "", "| Advisory | CVSS | Affected | Fixed in | Vanta findings |", "| -- | -- | -- | -- | -- |"]
    for a in g["advisories"]:
        ghsa = re.search(r"GHSA(-[0-9a-z]{4}){3}", a["url"] or "")
        label = cell(f"{a['id']} / {ghsa.group()}" if ghsa and ghsa.group() != a["id"] else a["id"])
        link = f"[{label}](<{a['url']}>)" if a["url"] else label
        finds = " ".join(f"[{i + 1}](<{u}>)" for i, u in enumerate(a["findings"])) or "n/a"
        affected = f"`{cell(a['affected'])}`" if a["affected"] else "n/a"
        lines.append(f"| {link} | {a['cvss'] if a['cvss'] is not None else 'n/a'} | {affected} | "
                     f"{cell(a['fixed_version'] or 'none')} | {finds} |")
    lines += ["", "## Action", ""]
    if g["kind"] == "remediate":
        lines.append(f"Bump `{g['package']}` to " + " / ".join(f"`>= {t}`" for t in g["targets"])
                     + " in every lockfile location that resolves a vulnerable version.")
        if g["unfixed_advisories"]:
            lines += ["", "Advisories with no fixed version yet: " + ", ".join(cell(i) for i in g["unfixed_advisories"]) + "."]
    elif g["kind"] == "track-upstream":
        lines.append(f"No patched `{g['package']}` release exists. Watch the advisory for a fix, check whether the "
                     "vulnerable code path is reachable, and remove the dependency path or record a risk acceptance in "
                     "Vanta if no fix lands before the SLA.")
    else:
        lines.append("Check whether the distribution has a fixed or staged package version, whether the vulnerable "
                     "code is present and reachable in this image, and whether a base-image refresh or Dockerfile "
                     "change clears it. Record a not-affected determination in Vanta where the code is absent.")
    lines += ["", "The table above is for reading; vanta-remediate reads the advisory block below."]
    tail = ["", *advisory_block(g), "", f"Advisory set: `{g['advisory_digest']}`", f"Vanta key: `{g['key']}`"]
    return display_only("\n".join(lines)) + "\n" + "\n".join(tail)


def issue_fields(issue: dict) -> tuple[str, str, str, str, str]:
    """(id, title, state name, state class, description); class is open, done or canceled."""
    ident = issue.get("_ident") or issue.get("identifier") or issue.get("id") or ""
    state = issue.get("status") or issue.get("state") or ""
    stype = issue.get("statusType") or ""
    if isinstance(state, dict):
        stype = stype or state.get("type") or ""
        state = state.get("name") or state.get("type") or ""
    name, stype = str(state).lower(), str(stype).lower()
    if stype == "completed" or (not stype and name in DONE_STATES):
        cls = "done"
    elif stype == "canceled" or (not stype and name in CANCELED_STATES):
        cls = "canceled"
    else:
        cls = "open"
    return ident, issue.get("title") or "", str(state), cls, issue.get("description") or ""


def parse_issue(title: str, description: str, fetched: bool = False) -> dict | None:
    """Recover (kind, package, where, version) from a Vanta issue, or None if it is not a package issue.

    described is True once the plan has seen the issue's description: one with a whole generated section, or any
    from get_issue. A list result may truncate the description before its "Vanta key:" line; judged as seen, its
    missing span would prepend a second section above the existing one."""
    parsed = _parse_issue(title, description)
    if parsed is not None:
        span = generated_span(description) or ""
        d = DIGEST_LINE_RE.search(span)
        block = trusted_block(description) if span else None
        parsed.update(described=fetched or bool(span), digest=d.group(1) if d else None, description=description,
                      block_images=block["images"] if block else None, risk=risk_signature(block) if block else None,
                      tampered=bool(span) and block is None)
    return parsed


def _parse_issue(title: str, description: str) -> dict | None:
    m = KEY_LINE_RE.search(description)
    if m:
        parts = m.group(1).split(":")
        if parts[0] == "container" and len(parts) >= 3:
            return {"key": m.group(1), "package": parts[2], "where": {short(parts[1])}, "versions": parse_versions(title)}
        if parts[0] == "dependency" and len(parts) >= 4:
            return {"key": m.group(1), "package": parts[3], "where": {short(parts[1])}, "versions": parse_versions(title)}
    for kind, rx in TITLE_RES:
        t = rx.match(title)
        if not t:
            continue
        return {"key": None, "package": t["pkg"].lower(), "where": parse_where(t["where"]), "versions": parse_versions(title)}
    return None


def parse_where(text: str) -> set[str]:
    """'stack' -> {'stack'}; 'zerokms + cts images' -> {'zerokms', 'cts'}."""
    text = re.sub(r"\s+images?$", "", text.strip().lower())
    return {w for w in re.split(r"\s*(?:\+|,|&|\band\b)\s*", text) if w}


def parse_versions(title: str) -> list[str]:
    m = re.search(r" to (?:>=\s*)?(.+?) \(", title)
    if not m:
        return []
    return [v.strip().lstrip(">= ") for v in m.group(1).split("/") if re.match(r"\s*(>=\s*)?v?\d", v)]


def covers(have: list[str], need: list[str]) -> bool:
    """True when every needed version is met by an existing target on the same major line."""
    for n in need:
        same = [h for h in have if major_line(h) == major_line(n)]
        if not same or max(version_key(h) for h in same) < version_key(n):
            return False
    return True


def matches(g: dict, parsed: dict) -> bool:
    if parsed["key"]:
        if same_key(parsed["key"], g["key"]):
            return True
        # An image added to the config's images map moves its group from container:<image>:<pkg> to
        # container:<repo>:<pkg>; the issue keyed by the image still tracks it, even when Vanta reports only
        # another image built from that repo this run.
        return (g["kind"] == "assess-container" and parsed["key"].lower().startswith("container:")
                and parsed["package"].lower() == g["package"].lower()
                and bool(parsed["where"] & {i.lower() for i in g["images"] + g.get("source_images", [])}))
    if parsed["package"] != g["package"].lower():
        return False
    if g["kind"] == "assess-container":
        # Any image built from the group's source repo counts: Vanta alternates between the images it reports.
        places = ({i.lower() for i in g["images"] + g.get("source_images", [])}
                  | ({short(g["repo"]).lower()} if g["repo"] else set()))
        return bool(parsed["where"] & places)
    return place(g).lower() in parsed["where"]


LIST_FIELDS = ("id", "title", "status", "statusType", "completedAt", "canceledAt", "priority", "dueDate")
ISSUE_FIELDS = ("id", "title", "description", "status", "statusType")
GENERATED_PARTS = ("**Package:", "**Repo:", "**Asset:", "**Images:", "**Fix version:", "**Severity:",
                   "### Advisories", "```json", "Advisory set:", "Vanta key:")


def truncated(description: str) -> bool:
    """True when a description starts triage's generated section but stops before its "Vanta key:" line. A legacy
    "## Vulnerability" heading written by hand carries none of the section's parts, so it is not truncated."""
    start = description.find("## Vulnerability")
    if start < 0 or generated_span(description) is not None:
        return False
    return any(part in description[start:] for part in GENERATED_PARTS)


def load_issues(data) -> tuple[str, list[dict]]:
    """("list", issues) for a list_issues page, ("issue", [issue]) for a get_issue result (a bare issue or
    {"issue": {...}}), as the connector returned them. Host-saved tool results, a list of
    {"type": "text", "text": "<json>"} blocks, are unwrapped first. Anything else raises ValueError saying why:
    a page must be an object with an "issues" array and a boolean "hasNextPage", every issue carrying every field
    step 2 requests (null when empty); a get_issue result must carry its description.
    Damaged generated sections are reported by plan."""
    if isinstance(data, list) and data and all(isinstance(b, dict) and b.get("type") == "text" for b in data):
        try:
            data = json.loads("".join(b.get("text") or "" for b in data))
        except ValueError:
            raise ValueError("host-saved text blocks do not hold JSON")
    if isinstance(data, list):
        raise ValueError("a bare array is not a list_issues result; save the response as returned")
    if not isinstance(data, dict):
        raise ValueError("not a Linear issue list or issue")
    if isinstance(data.get("issue"), dict):
        data = data["issue"]
    if "issues" in data:
        if not isinstance(data["issues"], list) or not all(isinstance(i, dict) for i in data["issues"]):
            raise ValueError('"issues" is not an array of issues')
        if not isinstance(data.get("hasNextPage"), bool):
            raise ValueError('no boolean "hasNextPage": not a list_issues result as returned')
        for issue in data["issues"]:
            missing = [f for f in LIST_FIELDS if f not in issue]
            if missing:
                raise ValueError(f"issue {issue.get('id', '?')} lacks requested field(s) {', '.join(missing)}")
        return "list", data["issues"]
    if (data.get("id") or data.get("identifier")) and "title" in data:
        missing = [f for f in ISSUE_FIELDS if f not in data]
        if missing:
            raise ValueError(f"get_issue result lacks field(s) {', '.join(missing)}")
        return "issue", [data]
    raise ValueError("not a Linear issue list or issue")


UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def aliases(issue: dict) -> list[str]:
    return [str(issue[k]) for k in ("identifier", "id", "uuid") if issue.get(k)]


def merge_issues(listed: list[dict], fetched: list[dict]) -> list[dict]:
    """One record per Linear issue. Records sharing any alias (id, identifier or uuid) are the same issue: the
    connector may key one response by the CIP identifier and another by the uuid. Listed records merge in order;
    a get_issue result is the whole issue, so its description (even an empty one) wins over a list's. Each record's
    "_ident" is the issue's identifier (CIP-123) when any record carries one, else its first id."""
    records = [(i, False) for i in listed] + [(i, True) for i in fetched]
    parent = list(range(len(records)))

    def root(n: int) -> int:
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    seen: dict[str, int] = {}
    for n, (issue, _) in enumerate(records):
        for a in aliases(issue):
            if a in seen:
                parent[root(n)] = root(seen[a])
            else:
                seen[a] = n
    components: dict[int, list[int]] = {}
    for n in range(len(records)):
        components.setdefault(root(n), []).append(n)
    out = []
    for members in sorted(components.values()):
        merged: dict = {}
        names: list[str] = []
        for n in members:
            issue, is_fetched = records[n]
            if not is_fetched:
                merged.update({k: v for k, v in issue.items() if v not in (None, "")} if merged else dict(issue))
        for n in members:
            issue, is_fetched = records[n]
            if is_fetched:
                merged.update({k: v for k, v in issue.items() if v not in (None, "")})
                merged.update(description=issue.get("description") or "", _fetched=True)
        for n in members:
            names += aliases(records[n][0])
        merged["_ident"] = next((a for a in names if not UUID_RE.match(a)), names[0] if names else "")
        out.append(merged)
    return out


PRIORITY_NAMES = {0: "No priority", 1: "Urgent", 2: "High", 3: "Medium", 4: "Low"}


def urgency(issue: dict) -> dict:
    """The issue's Linear priority (1-4, 0 for none) and due date, for each the plan was given."""
    out = {}
    if "priority" in issue:
        p = issue["priority"]
        p = p.get("value") if isinstance(p, dict) else p
        out["priority"] = p if isinstance(p, int) and 0 <= p <= 4 else 0
    if "dueDate" in issue:
        out["dueDate"] = (issue["dueDate"] or "")[:10] or None
    return out


def realign(g: dict, issue: dict) -> dict | None:
    """A realign action making the issue's priority or due date as strict as Vanta's, or None. Never relaxes either:
    a more urgent priority or an earlier due date set by a human stays."""
    have, out, why = issue["urgency"], {}, []
    if "priority" in have and (have["priority"] == 0 or have["priority"] > g["priority"]):
        out["priority"] = g["priority"]
        why.append(f"priority {PRIORITY_NAMES[have['priority']]} -> {PRIORITY_NAMES[g['priority']]} "
                   f"(Vanta severity {g['severity']})")
    if "dueDate" in have and g["sla"] and (have["dueDate"] is None or have["dueDate"] > g["sla"]):
        out["dueDate"] = g["sla"]
        why.append(f"due date {have['dueDate'] or 'none'} -> {g['sla']} (Vanta SLA {g['sla']})")
    if not out:
        return None
    return {"action": "realign", "key": g["key"], "issue": issue["id"], **out,
            "reason": "; ".join(why) + ". Realigned to Vanta, never relaxed: a stricter value set by hand stays"}


def retitle(g: dict, issue: dict) -> tuple[str, str | None]:
    """The title an issue should carry for its group, and why it changes (None when it keeps its own title)."""
    if g["kind"] == "remediate" and issue["title"].startswith("[Vanta] Track upstream fix"):
        return g["title"], f"a fix is now available: {' / '.join(g['targets'])}"
    if g["kind"] == "remediate" and not covers(issue["versions"], g["targets"]):
        return g["title"], (f"issue targets {' / '.join(issue['versions']) or 'no version'}; "
                            f"Vanta now requires {' / '.join(g['targets'])}")
    return issue["title"], None


def cmd_plan(args) -> int:
    try:
        snapshot = Path(args.findings).read_bytes()
        data = json.loads(snapshot)
        observation_id = None
        if isinstance(data, list):
            findings = data
        elif (isinstance(data, dict) and isinstance(data.get("findings"), list)
              and isinstance(data.get("observation_id"), str) and data["observation_id"].strip()):
            observation_id = data["observation_id"]
            findings = data["findings"]
        else:
            raise ValueError(f"{args.findings}: expected a findings export or a legacy findings array")
        coverage = json.loads(Path(args.scan_coverage).read_text()) if args.scan_coverage else None
        listed, fetched = [], []
        for path in args.issues:
            try:
                kind, items = load_issues(json.loads(Path(path).read_text()))
            except ValueError as exc:
                print(f"error: {path}: {exc}. Redo the fetch and save the response as returned; never repair it "
                      "by hand.", file=sys.stderr)
                return 2
            (fetched if kind == "issue" else listed).extend(items)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    config = load_config(args.config)
    for f in findings:  # re-apply the image map so config edits take effect without a re-fetch
        if f.get("kind") == "container":
            mapped = (config.get("images", {}).get(f["target"]) or {}).get("repo")
            if mapped:
                f["repo"] = mapped
    groups = group_findings(findings)
    for g in groups:
        if g["kind"] == "assess-container" and g["repo"]:
            g["source_images"] = sorted(i for i, v in config.get("images", {}).items() if (v or {}).get("repo") == g["repo"])
            g["remapped_images"] = sorted(i for i, v in config.get("images", {}).items()
                                          if (v or {}).get("repo") and v["repo"].lower() != g["repo"].lower())
    issues = merge_issues(listed, fetched)

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    covered_images = set()
    if (observation_id and isinstance(coverage, dict) and coverage.get("date") == today.isoformat()
            and coverage.get("findings_sha256") == hashlib.sha256(snapshot).hexdigest()):
        images = coverage.get("images")
        if isinstance(images, list) and all(isinstance(image, str) and image for image in images):
            covered_images = set(images)
    open_issues, recent_done, recent_canceled, unparsed, damaged = [], [], [], [], []
    for issue in issues:
        ident, title, state, cls, desc = issue_fields(issue)
        if not title.startswith("[Vanta]"):
            continue
        if issue.get("_fetched") and truncated(desc):
            damaged.append({"id": ident, "title": title, "state": state,
                            "parsed": parse_issue(title, desc, True)})
            continue
        if cls == "canceled":
            # Cancelling is a human decision to accept the risk; marking a duplicate is not.
            canceled = (issue.get("canceledAt") or "")[:10]
            if canceled and state.lower() != "duplicate" and (today - dt.date.fromisoformat(canceled)).days <= args.reopen_days:
                parsed = parse_issue(title, desc, issue.get("_fetched", False))
                if parsed:
                    recent_canceled.append({"id": ident, "title": title, "state": state, "canceled": canceled, **parsed})
            continue
        if cls == "done":
            done = (issue.get("completedAt") or "")[:10]
            age = (today - dt.date.fromisoformat(done)).days if done else None
            if age is not None and age <= max(args.rescan_days, args.reopen_days):
                parsed = parse_issue(title, desc, issue.get("_fetched", False))
                if parsed:
                    recent_done.append({"id": ident, "title": title, "state": state, "completed": done, "age": age,
                                        "urgency": urgency(issue), **parsed})
            continue
        parsed = parse_issue(title, desc, issue.get("_fetched", False))
        if parsed is None:
            unparsed.append({"id": ident, "title": title, "state": state})
        else:
            open_issues.append({"id": ident, "title": title, "state": state, "urgency": urgency(issue), **parsed})

    # Each open issue serves one group. Claim in rounds so a weak title match never takes an issue
    # that another group fits better: key line first, then titles whose versions cover the targets, then any match.
    fits = {g["key"]: [i for i in open_issues if matches(g, i)] for g in groups}
    claimed: dict[str, dict] = {}
    owner: dict[str, str] = {}
    rounds = (lambda g, i: bool(i["key"]),
              lambda g, i: g["kind"] != "remediate" or covers(i["versions"], g["targets"]),
              lambda g, i: True)
    for ok in rounds:
        for g in groups:
            if g["key"] in claimed:
                continue
            pick = next((i for i in fits[g["key"]] if i["id"] not in owner and ok(g, i)), None)
            if pick:
                claimed[g["key"]], owner[pick["id"]] = pick, g["key"]
    # An unclaimed issue that fits any group is a duplicate of the first group it fits, never a resolve.
    dup_of = {}
    for g in groups:
        for i in fits[g["key"]]:
            if i["id"] not in owner:
                dup_of.setdefault(i["id"], g["key"])
    actions = [{"action": "damaged", "issue": i["id"], "title": i["title"], "state": i["state"],
                "reason": "fetched description has a damaged generated section without a complete Vanta key; "
                          "preserved for human repair, with matching groups withheld"} for i in damaged]
    used = set(owner)
    for g in groups:
        chosen, settled = claimed.get(g["key"]), None
        g["match"] = {"id": chosen["id"], "title": chosen["title"], "state": chosen["state"]} if chosen else None
        if any(i["parsed"] and matches(g, i["parsed"]) for i in damaged):
            used.update(i["id"] for i in fits[g["key"]])
            continue
        # Only the same sealed advisory set and targets inherit the cancellation.
        canceled = [i for i in recent_canceled if matches(g, i)]
        accepted = next((i for i in canceled if i["described"] and i["key"]
                         and i["risk"] == risk_signature(g)), None)
        pending = next((i for i in canceled if not i["described"]), None)
        if accepted or pending:
            i = accepted or pending
            used.update(match["id"] for match in fits[g["key"]])
            actions.append({"action": "canceled", "key": g["key"], "issue": i["id"],
                            "reason": f"{i['id']} was cancelled {i['canceled']}; Vanta still reports "
                                      f"{g['finding_count']} open finding(s) for it. Not refiled: cancelling "
                                      "accepts these advisories and targets"})
            if not accepted:
                actions[-1]["fetch_description"] = True
            continue
        dups = [i["id"] for i in fits[g["key"]] if dup_of.get(i["id"]) == g["key"]]
        if dups:
            g["duplicates"] = dups
            used.update(dups)
        ambiguous = sorted(o["key"] for o in groups if chosen and not chosen["key"] and chosen in fits[o["key"]])
        if chosen is None:
            # A recently closed issue holds the group back only if it tracked exactly these advisories.
            closed = [i for i in recent_done if i["age"] <= args.rescan_days and matches(g, i)
                      and (g["kind"] != "remediate" or covers(i["versions"], g["targets"]))]
            same = next((i for i in closed if i["described"] and not i["tampered"]
                         and i["digest"] == as_tracked(g, i)[0]["advisory_digest"]),
                        None)
            unseen = next((i for i in closed if not i["described"]), None)
            # Otherwise a Done issue from the reopen window whose Vanta key line names this group is reopened, the most
            # recently closed first. One seen only by title is fetched first: only its key line can settle the match.
            window = sorted((i for i in recent_done if i["age"] <= args.reopen_days and matches(g, i)),
                            key=lambda i: i["age"])
            keyed = next((i for i in window if i["described"] and i["key"]), None)
            if same or unseen:
                i = same or unseen
                actions.append({"action": "await-rescan", "key": g["key"], "issue": i["id"],
                                "reason": f"{i['id']} closed {i['completed']} with the same advisories; "
                                          "Vanta has not rescanned yet"})
                if not same:
                    actions[-1]["fetch_description"] = True
            elif keyed or any(not i["described"] for i in window):
                i = keyed or next(i for i in window if not i["described"])
                tg, _ = as_tracked(g, i)
                title, _ = retitle(g, i)
                actions.append({"action": "reopen", "key": g["key"], "issue": i["id"], "title": title,
                                "reason": f"{i['id']} was closed {i['completed']}, but Vanta reports "
                                          f"{g['finding_count']} open finding(s) for it again"})
                if not i["described"]:
                    actions[-1]["fetch_description"] = True
                else:
                    if (i["tampered"] or i["digest"] != tg["advisory_digest"]
                            or not same_key(i["key"], g["key"])):
                        actions[-1]["patch"] = description_patch(i["description"], tg["description"])
                    settled = i
            else:
                actions.append({"action": "create", "key": g["key"], "title": g["title"],
                                "reason": f"{g['finding_count']} open finding(s), no open Linear issue"})
                previous = sorted({i["id"] for i in canceled if i["described"] and i["key"]})
                if previous:
                    actions[-1]["relatedTo"] = previous
                    actions[-1]["reason"] += "; prior cancellation does not cover the current advisories and targets"
        else:
            tg, dropped = as_tracked(g, chosen)
            title, why = retitle(g, chosen)
            if why:
                action = {"action": "retarget", "title": title, "reason": why}
            elif chosen["described"] and chosen["key"] and not same_key(chosen["key"], g["key"]):
                action = {"action": "refresh", "title": chosen["title"],
                          "reason": f"the image's source repo is now known; Vanta key is now {g['key']}"}
            elif chosen["described"] and chosen["tampered"]:
                action = {"action": "refresh", "title": chosen["title"],
                          "reason": "the advisory block fails its integrity check (edited by hand?), so "
                                    "vanta-remediate refuses it; rewritten from Vanta's findings"}
            elif chosen["described"] and chosen["digest"] != tg["advisory_digest"]:
                action = {"action": "refresh", "title": chosen["title"],
                          "reason": "Vanta's advisories" + (" or affected images" if g["images"] else "")
                                    + f" changed; the target {' / '.join(g['targets']) or '(none)'} did not"}
            elif dropped:
                action = {"action": "keep", "images_dropped": dropped,
                          "reason": f"tracked ({chosen['state']}); Vanta did not report {', '.join(dropped)} this run, "
                                    "a scanning signal, not a change: the issue is not rewritten"}
            else:
                action = {"action": "keep", "reason": f"tracked ({chosen['state']})"}
            actions.append({"action": action.pop("action"), "key": g["key"], "issue": chosen["id"], **action})
            if not chosen["described"]:
                actions[-1]["fetch_description"] = True
            elif actions[-1]["action"] in ("retarget", "refresh"):
                actions[-1]["patch"] = description_patch(chosen["description"], tg["description"])
        if chosen and len(ambiguous) > 1:
            actions[-1]["ambiguous"] = ambiguous
        # Realign only an issue the plan has settled on: one awaiting its description or its key line may move.
        if chosen and not actions[-1].get("fetch_description") and not actions[-1].get("ambiguous"):
            settled = chosen
        if settled and (alignment := realign(g, settled)):
            actions.append(alignment)
    # A cancellation must not hide an open issue's ambiguous title match from the fetch loop.
    for issue in open_issues:
        ambiguous = [g["key"] for g in groups if issue in fits[g["key"]]]
        if (not issue["described"] and not issue["key"] and len(ambiguous) > 1
                and not any(a.get("issue") == issue["id"] and (a.get("fetch_description") or a.get("ambiguous"))
                            for a in actions)):
            actions.append({"action": "keep", "issue": issue["id"], "ambiguous": ambiguous,
                            "fetch_description": True, "reason": "fetch the key before assigning this shared title"})
    stale = []
    for issue in open_issues:
        if issue["id"] in used:
            continue
        key = issue["key"] or ""
        if key.startswith("container:") or TITLE_RES[2][1].match(issue["title"]):
            verified_images = issue["block_images"]
            affected = sorted(verified_images or [])
            missing = sorted(set(affected) - covered_images) if verified_images else affected
            if not verified_images or missing:
                reason = ("missing current scan evidence for " + ", ".join(missing)
                          if verified_images else "affected image list is unverified and scan coverage is unknown")
                actions.append({"action": "scan-review", "issue": issue["id"], "title": issue["title"],
                                "state": issue["state"], "images": affected, "images_missing_coverage": missing,
                                "reason": reason})
                if not issue["described"]:
                    actions[-1]["fetch_description"] = True
                continue
        stale.append(issue)
    # A partial Vanta response looks exactly like everything being fixed, so a mass resolve is withheld.
    guard = None
    if not findings and open_issues:
        guard = f"Vanta returned zero findings while {len(open_issues)} package issue(s) are open"
    elif len(stale) > 5 and len(stale) > len(open_issues) / 2:
        guard = f"{len(stale)} of {len(open_issues)} open package issues would be resolved"
    for i in stale:
        actions.append({"action": "guard" if guard else "resolve", "issue": i["id"], "title": i["title"],
                        "state": i["state"], "reason": "no active Vanta finding matches this issue"
                                                       + (f"; resolve withheld: {guard}" if guard else "")})
    json.dump({"generated": today.isoformat(), "groups": groups, "actions": actions, "unparsed": unparsed,
               "guard": guard}, sys.stdout, indent=2)
    print()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--out")
    f.add_argument("--with-observation", action="store_true", help="include a unique observation ID with the findings")
    f.add_argument("--config")
    p = sub.add_parser("plan")
    p.add_argument("--findings", required=True)
    p.add_argument("--scan-coverage", help="JSON attestation of current complete image scans for this findings file")
    p.add_argument("--issues", required=True, nargs="+")
    p.add_argument("--config")
    p.add_argument("--today", help="YYYY-MM-DD; defaults to the current date")
    p.add_argument("--rescan-days", type=int, default=7)
    p.add_argument("--reopen-days", type=int, default=14)
    args = parser.parse_args(argv)
    return cmd_fetch(args) if args.cmd == "fetch" else cmd_plan(args)


if __name__ == "__main__":
    sys.exit(main())
