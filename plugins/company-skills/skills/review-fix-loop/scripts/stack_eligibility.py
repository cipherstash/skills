"""Check classified lower PR outcomes and fresh commit observations on one host."""
import argparse
import json
import re
import sys


ALLOWED = {
    "pre-existing", "ci-unrelated", "ci-untrusted", "ci-missing", "ci-incomplete",
    "ci-inapplicable", "ci-running", "review-pending", "review-timeout", "review-eligibility-unknown",
}


def matches(commit, observed):
    return isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit) and commit == observed


def blocker(row):
    if not isinstance(row, dict) or not matches(row.get("audited"), row.get("head")):
        return "missing or changed audited head"
    result, reasons = row.get("result"), row.get("reasons")
    if result == "complete" and reasons == []:
        return None
    if result != "partial" or not isinstance(reasons, list) or not reasons:
        return "unknown or inconsistent result"
    if any(not isinstance(reason, str) or reason not in ALLOWED for reason in reasons):
        return f"blocking reasons: {reasons}"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("requested", nargs="+", type=str.lower, help="every requested lower PR ID")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--direct", type=str.lower, help="requested PR ID supplying the upper base")
    source.add_argument("--branch", help="fresh base branch SHA across an unrequested PR")
    args = parser.parse_args()
    try:
        facts = json.load(sys.stdin)
        rows = facts["lower"]
        lower = {key.lower(): row for key, row in rows.items()}
        if len(lower) != len(rows) or set(lower) != set(args.requested):
            parser.error("supply exactly the requested lower PRs")
        if args.direct is not None and args.direct not in lower:
            parser.error("unknown direct PR")
        base = facts["base"]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        parser.error(f"invalid stack facts: {error}")

    blocked, running = {}, []
    for key, row in lower.items():
        reason = blocker(row)
        if reason:
            blocked[key] = reason
        elif key == args.direct and not matches(base, row["head"]):
            blocked[key] = "upper base differs from direct head"
        elif "ci-running" in row["reasons"]:
            running.append(key)
    if args.branch is not None and not matches(base, args.branch):
        blocked["base"] = "upper base differs from fresh branch"
    print(json.dumps({"blocked": blocked, "running": running}))
    return int(bool(blocked))


if __name__ == "__main__":
    sys.exit(main())
