"""Local review helpers. Read a JSON request on stdin and write JSON to stdout."""
import json
import sys


def plan(previous, current, attempted):
    findings = current["findings"]
    keys = ("pr", "head", "base", "mergeBase", "feedback", "findings")
    if not isinstance(attempted, list) or not all(isinstance(key, str) for key in attempted):
        return list(findings)
    if any(not current.get(key) or previous.get(key) != current[key] for key in keys):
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
    request = json.load(sys.stdin)
    operation = {"plan": plan, "assignments": assignments}[sys.argv[1]]
    print(json.dumps(operation(**request)))
