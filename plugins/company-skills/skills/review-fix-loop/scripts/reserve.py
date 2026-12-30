"""Reserve one audited fix round under the original run's cap."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile


def save(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(data, out)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def reserve(args):
    root = args.original.resolve(strict=True)
    with (root / "allowance.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        registry = root / "allowance.json"
        history = [] if not registry.exists() else json.loads(registry.read_text())
        if not isinstance(history, list) or args.round != len(history) + 1:
            raise ValueError("stale round or invalid registry")
        expected = {root.name: [], args.run: []}
        for number, entry in enumerate(history, 1):
            expected.setdefault(entry["run"], []).append({"round": number, "ids": entry["ids"]})

        original = json.loads((root / "checkpoint.json").read_text())
        cap = original["cap"]
        if type(cap) is not int or args.round > cap or not original["target"]:
            raise ValueError("invalid target or exhausted allowance")
        for run, reservations in expected.items():
            if run in (".", "..") or not re.fullmatch(r"[A-Za-z0-9_.-]+", run):
                raise ValueError("invalid run id")
            path = root.parent / run / "checkpoint.json"
            if path.resolve() != path:
                raise ValueError("unexpected checkpoint path")
            data = json.loads(path.read_text())
            if (data["target"] != original["target"] or data["original"] != root.name
                    or data["run"] != run or data["cap"] != cap or data["reservations"] != reservations):
                raise ValueError(f"inconsistent checkpoint for {run}")
            if run == args.run:
                current, checkpoint = data, path

        # A crash between writes leaves a detectable gap, never a reusable round.
        history.append({"run": args.run, "ids": args.ids})
        save(registry, history)
        # Preserve predecessorRunId as history. Only the original run owns the cap.
        current["reservations"].append({"round": args.round, "ids": args.ids})
        save(checkpoint, current)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("run")
    parser.add_argument("round", type=int)
    parser.add_argument("ids", nargs="+")
    try:
        reserve(parser.parse_args())
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"reservation refused: {error}\n")
