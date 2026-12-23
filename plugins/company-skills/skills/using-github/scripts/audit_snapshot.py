"""Local review helpers. Read a JSON request on stdin and write JSON to stdout."""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from read import is_bot


RESULT_FIELDS = ("verdict", "scope", "citations", "evidence")


def claim(entry):
    """Return an entry's claim fields: no checked results, and its sources in sorted order, since order is not a
    change to the claim."""
    fields = {field: value for field, value in entry.items() if field not in RESULT_FIELDS}
    sources = fields.get("sources")
    if isinstance(sources, list) and all(isinstance(source, str) for source in sources):
        fields["sources"] = sorted(sources)
    return fields


def same_claim(old, new):
    """Whether two findings entries make the same claim, as claim() says."""
    if isinstance(old, dict) and isinstance(new, dict):
        return claim(old) == claim(new)
    return old == new


def plan(previous, current, attempted):
    findings = current["findings"]
    keys = ("pr", "head", "base", "mergeBase", "feedback")
    if not isinstance(attempted, list) or not all(isinstance(key, str) for key in attempted):
        return list(findings)
    if any(not current.get(key) or previous.get(key) != current[key] for key in keys):
        return list(findings)
    before = previous.get("findings")
    if not findings or not isinstance(before, dict):
        return list(findings)
    # A changed claim invalidates only its own result.
    return [key for key in findings if key in attempted or key not in before or not same_claim(before[key], findings[key])]


def assignment_source(pr, url, source):
    """Whether the direct REST response identifies this comment on this PR."""
    return (isinstance(source, dict) and source.get("html_url") == url
            and url.startswith(pr + "#") and bool(url.partition("#")[2])
            and isinstance(source.get("body"), str))


def trusted_assignment_author(actor, permissions, automated_reviewers):
    """Apply the fix loop's author policy to the author returned by REST."""
    login = (actor or {}).get("login")
    if not login or login.lower() == "github-actions[bot]":
        return False
    return (login in automated_reviewers
            or (not is_bot(actor) and permissions.get(login) in ("admin", "write")))


def assignments(findings, sources, pr, permissions, automated_reviewers):
    reviewers = set(automated_reviewers)
    result = {}
    for finding, urls in findings.items():
        if not all(assignment_source(pr, url, sources.get(url)) for url in urls):
            continue
        verified = [
            {"url": url, "body": sources[url]["body"]} for url in urls
            if trusted_assignment_author(sources[url].get("user"), permissions, reviewers)
        ]
        if verified:
            result[finding] = verified
    return result


def author_permission(feedback, item):
    return feedback.get("authors", {}).get(item["author"], {}).get("permission")


def trusted_person(feedback, item):
    return not item["bot"] and author_permission(feedback, item) in ("admin", "write")


def resolved_reply_sources(feedback, thread_id, reply_urls):
    if type(thread_id) is not int:
        raise ValueError("Thread ID must be an integer")
    thread = next((thread for thread in feedback["threads"] if thread["id"] == thread_id), None)
    if thread is None:
        raise ValueError(f"Thread {thread_id} is missing from feedback")
    if not thread["resolved"]:
        raise ValueError(f"Thread {thread_id} is unresolved")
    requested = set(reply_urls)
    comments = thread["comments"]
    unknown = requested.difference(comment["url"] for comment in comments)
    if unknown:
        raise ValueError(f"Unknown reply URL for thread {thread_id}: {', '.join(sorted(unknown))}")
    return {
        reply["url"]: {
            **reply, "thread": thread_id, "permission": author_permission(feedback, reply),
            "trustedPerson": trusted_person(feedback, reply),
        }
        for reply in comments[1:] if reply["url"] in requested
    }


def feedback_time(item):
    return item.get("createdAt") or item.get("submittedAt")


def question_answers(feedback, question_url, answer_urls, automated_reviewers=()):
    reviewers = {login.lower() for login in automated_reviewers}
    requested = set(answer_urls)
    groups = [thread["comments"] for thread in feedback["threads"]]
    groups.append(feedback["reviews"] + feedback["comments"])
    for items in groups:
        question = next((item for item in items if item["url"] == question_url), None)
        if question is None:
            continue
        posted = feedback_time(question)
        answers = [
            item["url"] for item in items
            if item["url"] in requested and posted and feedback_time(item)
            and feedback_time(item) > posted and trusted_person(feedback, item)
            and item["author"].lower() not in reviewers
        ]
        return {"status": "has-trusted-answer" if answers else "needs-decision", "answers": answers}
    raise ValueError("Question URL is missing from feedback")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit 0 on success or 2 for invalid arguments or input.",
    )
    operations = {
        "plan": plan, "assignments": assignments, "resolved-reply-sources": resolved_reply_sources, "question-answers": question_answers,
    }
    parser.add_argument("operation", choices=operations, help=(
        "plan accepts previous and current snapshot objects plus attempted finding IDs. "
        "Snapshots contain pr, head, base, mergeBase, feedback and findings, and may hold "
        "results; plan ignores results, any verdict, scope, citations or evidence "
        "inside a findings entry, and the order of an entry's sources list; "
        "it lists only the findings whose claim changed, new findings and attempted ones. "
        "assignments accepts findings (IDs to URL lists), sources (URLs to direct REST "
        "records), pr (canonical PR URL), permissions (logins to GitHub permission strings), "
        "and automated_reviewers (logins configured at the base commit). "
        "resolved-reply-sources accepts feedback, thread_id and reply_urls for a collated claim. "
        "question-answers accepts feedback, question_url, answer_urls identified by the audit, and automated_reviewers."))
    operation = operations[parser.parse_args().operation]
    try:
        result = operation(**json.load(sys.stdin))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.exit(2, f"Invalid snapshot request: {exc}\n")
    print(json.dumps(result))
