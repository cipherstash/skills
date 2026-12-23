"""Cross-check observer handoff against CLI events, retaining the original markers."""
import json
from pathlib import Path

from handoff import read_markers


def measure(folder):
    points, _ = read_markers(Path(folder)/"trace.jsonl")
    result = dict(observer_command=None, completion_to_return=None,
                  return_to_next_action=None, return_to_dispatch=None)
    if len(points["ci-complete"]) != 1 or points["ci-complete"][0] is None:
        return result
    complete = points["ci-complete"][0]
    dispatch = points["resolver-dispatch"]
    active = set()
    returned = None
    with (Path(folder)/"transcript.jsonl").open() as stream:
        for line in stream:
            stamp, event = json.loads(line)
            item = event.get("item", {})
            kind = item.get("type")
            if stamp < complete:
                if kind == "command_execution":
                    if event["type"] == "item.started":
                        active.add(item["id"])
                    elif event["type"] == "item.completed":
                        active.discard(item["id"])
                continue
            if len(active) != 1:
                return result
            if event["type"] == "item.completed" and item.get("id") in active:
                returned = stamp
                result["observer_command"] = item["id"]
                result["completion_to_return"] = (stamp-complete)/1e9
                if len(dispatch) == 1 and dispatch[0] is not None and dispatch[0] >= returned:
                    result["return_to_dispatch"] = (dispatch[0]-returned)/1e9
            elif returned is not None and event["type"] == "item.started" and kind in (
                    "tool_call", "sub_agent_activity", "command_execution"):
                result["return_to_next_action"] = (stamp-returned)/1e9
                break
    return result
