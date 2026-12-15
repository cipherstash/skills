"""Classify pending pull requests from one host's open pull request records."""
import argparse
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
import json
import sys


def branch(ref):
    return ref["repo"]["full_name"].lower(), ref["ref"]


def classify(records, pending):
    heads = defaultdict(set)
    stacks = defaultdict(list)
    bases = {}
    dependencies = {}
    status = {}
    for record in records:
        repo, _ = branch(record["base"])
        key = f"{repo}#{record['number']}"
        if key in bases:
            raise ValueError(f"duplicate record for {key}")
        bases[key] = branch(record["base"])
        dependencies[key] = set()
        if record["head"]["repo"]:
            heads[branch(record["head"])].add(key)
        else:
            status[key] = "headGone"
            dependencies[key].add(key)
        stack = record.get("stack")
        if stack is not None:
            stacks[repo, stack["number"]].append((stack["position"], key))

    for key, base in bases.items():
        parents = heads[base]
        dependencies[key].update(parents if len(parents) <= 1 else {key})
    for members in stacks.values():
        for position, key in members:
            for other, parent in members:
                if other < position or (other == position and parent != key):
                    dependencies[key].add(parent)

    # A missing head or ambiguous dependency creates a self-cycle. graphlib still yields every
    # node outside cycles and their descendants, parents first.
    graph = TopologicalSorter(dependencies)
    try:
        graph.prepare()
    except CycleError:
        pass
    result = {"ready": [], "waiting": [], "blocked": [], "headGone": []}
    while graph.is_active():
        batch = graph.get_ready()
        for key in batch:
            waits = any(p in pending or status[p] == "waiting" for p in dependencies[key])
            status[key] = "waiting" if waits else "ready"
        graph.done(*batch)
    for key in sorted(pending):
        result[status.get(key, "blocked")].append(key)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__ + " Read a JSON array on stdin.")
    parser.add_argument("pending", nargs="+", type=str.lower, metavar="OWNER/REPO#NUMBER")
    args = parser.parse_args()
    try:
        json.dump(classify(json.load(sys.stdin), set(args.pending)), sys.stdout)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        parser.error(f"invalid PR records: {error}")
