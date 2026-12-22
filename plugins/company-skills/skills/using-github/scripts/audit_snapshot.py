"""Local review helpers. Read a JSON request on stdin and write JSON to stdout."""
import argparse
import json
import sys


RESULT_FIELDS = ("verdict", "scope", "citations", "evidence")


def claim(entry):
    """Return an entry's claim fields: no checked results, and its sources in sorted order, since order is not a
    change to the claim."""
    fields = {field: value for field, value in entry.items() if field not in RESULT_FIELDS}
    sources = fields.get("sources")
    if isinstance(sources, list) and all(isinstance(source, str) for source in sources):
        fields["sources"] = sorted(sources)
    return fields


def claims(findings):
    """Return findings reduced to their claims, as claim() says."""
    if not isinstance(findings, dict):
        return findings
    return {key: claim(entry) if isinstance(entry, dict) else entry for key, entry in findings.items()}


def plan(previous, current, attempted):
    findings = current["findings"]
    keys = ("pr", "head", "base", "mergeBase", "feedback")
    if not isinstance(attempted, list) or not all(isinstance(key, str) for key in attempted):
        return list(findings)
    if any(not current.get(key) or previous.get(key) != current[key] for key in keys):
        return list(findings)
    if not findings or claims(previous.get("findings")) != claims(findings):
        return list(findings)
    return [key for key in findings if key in attempted]


def assignments(findings, sources, trusted):
    allowed = set(trusted)
    result = {}
    for finding, urls in findings.items():
        if not all(isinstance(sources.get(url), dict)
                   and sources[url].get("url") == url
                   and isinstance(sources[url].get("body"), str) for url in urls):
            continue
        verified = [sources[url] for url in urls if url in allowed]
        if verified:
            result[finding] = verified
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit 0 on success or 2 for invalid arguments or input.",
    )
    operations = {"plan": plan, "assignments": assignments}
    parser.add_argument("operation", choices=operations, help=(
        "plan accepts previous and current snapshot objects plus attempted finding IDs. "
        "Snapshots contain pr, head, base, mergeBase, feedback and findings, and may hold "
        "results; plan ignores results, any verdict, scope, citations or evidence "
        "inside a findings entry, and the order of an entry's sources. "
        "assignments accepts findings (IDs to URL lists), sources (URLs to url/body "
        "objects) and trusted (verified URLs)."))
    operation = operations[parser.parse_args().operation]
    try:
        result = operation(**json.load(sys.stdin))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.exit(2, f"Invalid snapshot request: {exc}\n")
    print(json.dumps(result))
