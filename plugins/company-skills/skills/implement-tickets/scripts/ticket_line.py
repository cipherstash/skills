#!/usr/bin/env python3
"""Work out an implement-tickets run's line, bases and stack from its progress file.

Usage: python3 ticket_line.py <command> <progress file>

Commands, each printing one JSON object on stdout. None writes the progress file: the session saves what it needs.

  layout    Reads `settings` and `plan`. Prints the run's layout, which the session saves as `layout`:
            line           the tickets to build, bottom first: blockers first, then ticket number
            skipped        [{ticket, why}]: closed, or without the ready-for-agent label when no tickets were named
            featurePr      whether to open or reuse a feature PR; reuseBranch is its existing branch, or null
            featureFirst   merge the tickets onto the feature branch before merging its separate PR
            base           the branch an unblocked ticket builds on when there is no feature PR
            bottomTicket   the ticket whose PR is the bottom one and carries every closing line, or null
            bottomPr       the bottom PR of an existing ticket stack, or null
            members        an existing ticket stack's members, bottom first
            stackSize      how many PRs the complete line has
            issueNumbers   the spec and ticket numbers to reference until their acceptance criteria are verified
            blockers       {ticket: {state, openPrBranch}} for the blockers outside the run
            decisions      what to add to the ledger
  frontier  Reads `plan`, `layout`, `feature` and `tickets`. Prints {ready, waiting, notBuilt}. `ready` lists the tickets
            to build now as {ticket, base, continue, decision}: `continue` is the ticket's own open PR {pr, branch},
            or null. `notBuilt` gives {ticket, why} for each ticket whose blocker rules it out.
  entries   Reads the same keys. Prints {complete, missing, entries}: the line as {place, ticket, pr, branch, base,
            stackBase}, bottom first. `stackBase` is the branch the entry must end on.
  merge     Reads those and `stack`. Prints {merge, why}: "stack" when GitHub's read-back holds the complete line,
            "single" for one PR into the default branch, "feature-first" for tickets landing on the separate
            feature branch, or "hold" with each reason in `why`.
  changed   Reads `layout`, `feature`, `tickets` and `stack`. Prints {changed}: each PR whose head after the Stack step is neither
            the one its fix loop finished on nor one verified since, as {ticket, pr, branch, from, to}. `ticket` is null for a PR outside the run.

The progress file's keys:
  settings  {spec, tickets, base, featureBranch (false or "first"), plan}; a setting that was not given is left out
  plan      the Plan brief's return
  layout    this script's `layout` output
  feature   {number, branch}, once the feature PR is open
  tickets   {"<number>": {status, branch, pr, base, fixed, verified}}; status is building, open or not built
  stack     {number, action, rebases, members, bottomClosuresVerified, separateFeature}, the Stack brief's return, and `verified`,
            {"<pr>": <sha>}, for the PRs that belong to no ticket of the run
Every commit is a full 40-character sha. Other keys are ignored.

Exit status: 0 on success. 1 with the reason on stderr when the run must stop before it writes anything, such as a
dependency cycle. 2 with a message on stderr for a bad command line, a file that cannot be read, or a missing key.
Standard library only: no network, no Git.
"""

from __future__ import annotations

import json
import sys


class Stop(Exception):
    """The run must stop, with this reason."""


class BadInput(Exception):
    """The file lacks what the command needs."""


def need(data: dict, key: str, step: str):
    value = data.get(key)
    if not value:
        raise BadInput(f"the progress file has no `{key}`: {step}")
    return value


def same(a, b) -> bool:
    return bool(a) and bool(b) and str(a).strip().lower() == str(b).strip().lower()


def own_open_pr(plan: dict, ticket: dict):
    """The ticket's open pull request from this repository, or None for a merged one or a fork's."""
    pr = ticket.get("openPr")
    return pr if pr and not pr.get("merged") and same(pr.get("headRepo"), plan["repo"]) else None


def build_line(tickets: dict[int, dict]) -> list[int]:
    """Blockers first, ties broken by ticket number (ADR 0015). Stops on a cycle."""
    line: list[int] = []
    left = set(tickets)
    while left:
        free = sorted(n for n in left if not left & set(tickets[n]["blockedBy"]))
        if not free:
            stuck = ", ".join(f"#{n}" for n in sorted(left))
            raise Stop(f"The tickets have a dependency cycle, among {stuck}. Nothing was built.")
        line.append(free[0])
        left.remove(free[0])
    return line


def check_members(stack: dict, trunk: str) -> list[dict]:
    """The existing ticket stack's members, when they are one unbroken line that matches the request."""
    members = stack.get("members") or []
    bases = [trunk, *(m["branch"] for m in members)]
    ok = (
        members
        and (members[0]["number"], members[0]["branch"]) == (stack["bottomPr"], stack["bottomBranch"])
        and len({m["number"] for m in members}) == len({m["branch"] for m in members}) == len(members)
        and all(m["base"] == base for m, base in zip(members, bases))
    )
    if not ok:
        raise Stop(f"The requested layout or membership does not match the existing stack on PR #{stack['bottomPr']}. "
                   "Nothing was built.")
    return members


def layout(data: dict) -> dict:
    settings = need(data, "settings", "save the run's settings first")
    plan = need(data, "plan", "run the Plan step first")
    default = plan["defaultBranch"]
    if settings.get("base") and settings.get("featureBranch") is False:
        raise Stop(f"The request gives base {settings['base']}, which names a feature branch to reuse, and "
                   "feature-branch off, which builds with none. Give one or the other.")
    if not settings.get("plan") and not same(plan["repo"], plan.get("workingRepo")):
        raise Stop(f"The run builds in {plan['repo']}, but the working directory is a clone of "
                   f"{plan.get('workingRepo')}. Start it from a clone of {plan['repo']}. Nothing was built.")

    decisions, skipped, scope = [], [], {}
    for ticket in plan["tickets"]:
        if ticket["state"] != "open":
            skipped.append({"ticket": ticket["number"], "why": f"it is {ticket['state']}"})
        elif not settings.get("tickets") and "ready-for-agent" not in ticket["labels"]:
            skipped.append({"ticket": ticket["number"], "why": "it is not labelled ready-for-agent"})
        else:
            scope[ticket["number"]] = ticket
    line = build_line(scope)

    # A blocker outside the run that Plan left out of blockerStates takes its state from its own ticket entry.
    blockers = {b["number"]: {"state": b["state"], "openPrBranch": b.get("openPrBranch")}
                for b in plan.get("blockerStates") or []}
    wanted = {b for ticket in scope.values() for b in ticket["blockedBy"]}
    for ticket in plan["tickets"]:
        number = ticket["number"]
        if number in wanted and number not in scope and number not in blockers:
            pr = own_open_pr(plan, ticket)
            blockers[number] = {"state": ticket["state"], "openPrBranch": pr["branch"] if pr else None}
            decisions.append(f"Took the state of blocker #{number} ({ticket['state']}) from the plan's ticket list: "
                             "blockerStates had no entry for it.")

    stack = plan.get("existingStack") or {"kind": "unknown"}
    kind = stack.get("kind")
    if kind not in ("none", "feature", "feature-first", "ticket") or (kind != "none" and not (stack.get("bottomBranch") and stack.get("bottomPr"))):
        raise Stop("The existing spec stack could not be verified. Nothing was built.")
    if kind == "feature" and (settings.get("featureBranch") is False
                              or settings.get("base") not in (None, stack["bottomBranch"])):
        raise Stop(f"The spec already uses feature PR #{stack['bottomPr']} on {stack['bottomBranch']}. Nothing was built.")
    requested = settings.get("featureBranch")
    separate = stack.get("feature") or {}
    first = requested == "first" or kind == "feature-first"
    if kind == "feature-first":
        if (requested is False or not separate.get("number") or not separate.get("branch")
                or separate["branch"] == default or separate.get("base") != default
                or settings.get("base") not in (None, separate["branch"])):
            raise Stop("The requested layout does not match the verified separate feature PR. Nothing was built.")
    if kind == "ticket" and (settings.get("base") or first):
        raise Stop("The requested layout does not match the existing ticket stack. Nothing was built.")
    if kind == "feature" and first and stack.get("standalone") is not True:
        raise Stop("The feature PR already belongs to a stack or its membership is unknown. Nothing was built.")
    reuse = settings.get("base") or (stack["bottomBranch"] if kind == "feature" else separate.get("branch"))
    if first and reuse == default:
        raise Stop("A separate feature branch must differ from the default branch.")
    members = check_members(stack, separate["branch"] if first else default) if kind in ("ticket", "feature-first") else []
    if kind == "feature":
        if stack.get("standalone") is True:
            if stack.get("members"):
                raise Stop("A standalone feature PR cannot have stack members.")
        else:
            members = check_members(stack, default)
    if first and members and any(m["number"] == separate["number"] or m["branch"] == separate["branch"] for m in members):
        raise Stop("The feature PR must be outside the ticket stack.")
    feature = bool(line) and (first or bool(reuse) or (kind == "none" and len(line) > 1 and requested is not False))
    placed = {m["number"] for m in members}
    new = [n for n in line if (own_open_pr(plan, scope[n]) or {}).get("number") not in placed]
    spec = (plan.get("spec") or {}).get("number") or settings.get("spec")
    return {
        "line": line,
        "skipped": skipped,
        "featurePr": feature,
        "featureFirst": first,
        "reuseBranch": reuse if feature else None,
        "base": members[-1]["branch"] if members else default,
        "bottomTicket": line[0] if line and not feature and not members else None,
        "bottomPr": stack["bottomPr"] if members else None,
        "members": members,
        "stackSize": len(members) + len(new) + (1 if feature and not first and not members else 0),
        "issueNumbers": list(dict.fromkeys(([spec] if spec else []) + line)),
        "blockers": {str(n): state for n, state in blockers.items()},
        "decisions": decisions,
    }


def load_run(data: dict):
    """The plan's tickets by number, the layout, the feature PR or None, and the tickets' progress."""
    plan = need(data, "plan", "run the Plan step first")
    lay = need(data, "layout", "run `layout` first and save its output")
    feature = data.get("feature")
    if lay["featurePr"] and not feature:
        raise Stop("The layout has a feature PR and none is open yet. Open it before any build.")
    return {t["number"]: t for t in plan["tickets"]}, lay, feature, data.get("tickets") or {}


def frontier(data: dict) -> dict:
    plan = data.get("plan")
    tickets, lay, feature, done = load_run(data)
    line = lay["line"]
    members = {m["number"]: m for m in lay["members"]}
    failed = {n for n in line if done.get(str(n), {}).get("status") == "not built"}
    ready, waiting, not_built = [], [], []
    for n in line:
        if done.get(str(n)):
            continue
        base, why, wait = None, None, False
        # The blocker that comes last in the line gives the base, so no branch merges another in. A blocker outside
        # the run sits below the line.
        for b in sorted(tickets[n]["blockedBy"], key=lambda b: line.index(b) if b in line else -1):
            if b in line:
                if b in failed:
                    why = why or f"blocker #{b} did not get a PR in this run"
                elif done.get(str(b), {}).get("pr"):
                    base = done[str(b)]["branch"]
                else:
                    wait = True
                continue
            state = lay["blockers"].get(str(b))
            if not state:
                why = why or f"the plan has no state for blocker #{b}, which is outside this run"
            elif state["state"] == "open":
                if state["openPrBranch"]:
                    base = state["openPrBranch"]
                else:
                    why = why or f"blocker #{b} is open, outside this run, and has no PR"
        if why:
            failed.add(n)
            not_built.append({"ticket": n, "why": why})
            continue
        if wait:
            waiting.append(n)
            continue
        pr, decision = tickets[n].get("openPr"), None
        if pr and not pr.get("merged"):
            if feature and (pr["number"] == feature["number"] or pr["branch"] == feature["branch"]):
                decision = f"The plan matched the feature PR #{pr['number']} to ticket #{n}, so that PR was not continued."
            elif not own_open_pr(plan, tickets[n]):
                decision = f"Did not continue PR #{pr['number']}: its branch is in {pr.get('headRepo') or 'a repository the plan did not report'}."
        mine = own_open_pr(plan, tickets[n]) if not decision else None
        if mine and mine["number"] in members:
            base = members[mine["number"]]["base"]
        ready.append({
            "ticket": n,
            "base": base or (feature["branch"] if feature and not members else lay["base"]),
            "continue": {"pr": mine["number"], "branch": mine["branch"]} if mine else None,
            "decision": decision,
        })
    return {"ready": ready, "waiting": waiting, "notBuilt": not_built}


def entries(data: dict) -> dict:
    plan = data.get("plan")
    _, lay, feature, done = load_run(data)
    numbers = {done[str(n)]["pr"]: n for n in lay["line"] if done.get(str(n), {}).get("pr")}
    out = [{"ticket": numbers.get(m["number"]), "pr": m["number"], "branch": m["branch"], "base": m["base"],
            "stackBase": m["base"]} for m in lay["members"]]
    if feature and not lay.get("featureFirst") and not out:
        out.append({"ticket": None, "pr": feature["number"], "branch": feature["branch"],
                    "base": plan["defaultBranch"], "stackBase": plan["defaultBranch"]})
    missing = []
    for n in lay["line"]:
        ticket = done.get(str(n), {})
        if not ticket.get("pr") or not ticket.get("branch"):
            missing.append(n)
        elif ticket["pr"] not in {e["pr"] for e in out}:
            out.append({"ticket": n, "pr": ticket["pr"], "branch": ticket["branch"], "base": ticket.get("base"),
                        "stackBase": out[-1]["branch"] if out else (feature["branch"] if feature else ticket.get("base"))})
    return {
        "complete": not missing and len(out) == lay["stackSize"],
        "missing": missing,
        "entries": [{"place": i, **e} for i, e in enumerate(out, 1)],
    }


def merge(data: dict) -> dict:
    default = need(data, "plan", "run the Plan step first")["defaultBranch"]
    lined, lay = entries(data), data["layout"]
    expected = lined["entries"]
    if lined["missing"]:
        return {"merge": "hold", "why": [f"Ticket #{n} has no pull request." for n in lined["missing"]]}
    if not lined["complete"]:
        return {"merge": "hold", "why": [f"The line has {len(expected)} pull requests, and the plan has {lay['stackSize']}."]}
    if not expected:
        return {"merge": "hold", "why": ["No ticket pull requests are in scope."]}
    holds = [f"PR #{entry['pr']} needs verification at {entry['to']}." for entry in changed(data)["changed"]]
    first = lay.get("featureFirst", False)
    feature = data.get("feature") or {}
    trunk = feature["branch"] if first else default
    stack = data.get("stack") or {}
    if first and stack.get("separateFeature") != {"number": feature["number"], "branch": trunk, "base": default}:
        holds.append("The separate feature PR into the default branch is not verified.")
    if stack.get("bottomClosuresVerified") is not True:
        closing_pr = feature["number"] if first else expected[0]["pr"]
        holds.append(f"The issue lines on PR #{closing_pr} into the default branch are not verified.")
    if lay["stackSize"] == 1:
        if first and stack.get("singleTicket") != {"number": expected[0]["pr"], "branch": expected[0]["branch"], "base": trunk}:
            holds.append(f"The ticket PR #{expected[0]['pr']} into {trunk} is not verified.")
        if holds:
            return {"merge": "hold", "why": holds}
        if expected[0]["base"] == trunk:
            return {"merge": "feature-first" if first else "single", "why": []}
        return {"merge": "hold", "why": [f"PR #{expected[0]['pr']} targets {expected[0]['base']}, not {trunk}."]}

    why = []
    members = stack.get("members") or []
    if not stack.get("number") or stack.get("action") == "refused":
        why.append("GitHub has no verified stack for this line.")
    for rebase in stack.get("rebases") or []:
        if rebase["result"] not in ("rebased", "up to date"):
            why.append(f"The rebase of {rebase['branch']} ended as {rebase['result']}.")
    below = trunk
    for place, m in enumerate(members, 1):
        if (m.get("stackNumber"), m.get("size"), m.get("position")) != (stack.get("number"), len(members), place):
            why.append(f"GitHub does not report PR #{m['number']} at place {place} of {len(members)} in the stack.")
        if not m.get("branch") or m.get("base") != below:
            why.append(f"PR #{m['number']} targets {m.get('base')}, not {below}.")
        below = m.get("branch")
    if first and any(m["number"] == feature["number"] or m.get("branch") == trunk for m in members):
        why.append("The separate feature PR appears in the ticket stack.")
    wanted = [(e["pr"], e["branch"]) for e in expected]
    if [(m["number"], m.get("branch")) for m in members] != wanted:
        why.append("The stack GitHub reports differs from the planned membership or order.")
    why += holds
    return {"merge": "hold" if why else ("feature-first" if first else "stack"), "why": why}


def changed(data: dict) -> dict:
    stack = data.get("stack") or {}
    by_branch = {e["branch"]: e for e in entries(data)["entries"]}
    # The read-back names the members outside the run, which `entries` may not hold.
    for m in stack.get("members") or []:
        by_branch.setdefault(m["branch"], {"ticket": None, "pr": m["number"]})
    out = []
    for rebase in stack.get("rebases") or []:
        head = rebase.get("headSha")
        entry = by_branch.get(rebase["branch"], {"ticket": None, "pr": None})
        ticket = (data.get("tickets") or {}).get(str(entry["ticket"]), {})
        # A resumed Stack step finds the branch it rebased earlier up to date, at a head nobody has verified.
        if not head or not (rebase["result"] == "rebased" or (rebase["result"] == "up to date" and ticket.get("fixed"))):
            continue
        verified = ticket.get("verified") or (stack.get("verified") or {}).get(str(entry["pr"]))
        if head not in (ticket.get("fixed"), verified):
            out.append({"ticket": entry["ticket"], "pr": entry["pr"], "branch": rebase["branch"],
                        "from": ticket.get("fixed"), "to": head})
    return {"changed": out}


COMMANDS = {"layout": layout, "frontier": frontier, "entries": entries, "merge": merge, "changed": changed}


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in COMMANDS:
        print(f"usage: ticket_line.py <{'|'.join(COMMANDS)}> <progress file>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as file:
            data = json.load(file)
        out = COMMANDS[argv[0]](data)
    except Stop as stop:
        print(stop, file=sys.stderr)
        return 1
    except (OSError, ValueError, BadInput) as error:
        print(f"ticket_line.py: {error}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        print(f"ticket_line.py: the progress file is not in the expected shape: {error!r}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
