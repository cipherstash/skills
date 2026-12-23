"""Run the twelve #503 trials serially. Only the two disposable PRs may be reset."""
import argparse
import fcntl
import json
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
REPO = 'cipherstash/skills'
URL = 'https://github.com/' + REPO
REMOTE = 'git@github.com:' + REPO + '.git'
SHA = re.compile(r'[0-9a-f]{40}')
REVS = {'baseline': '067bf707ead4ab70262f5f80c85b7c174dbfe784',
        'candidate': '1c397e8e359ecb70a6e24ba549d95359e70c31c4'}
FIXTURES = {
    515: ('bench/503-fixture-1-770f3bc', 'f26ec59d3e8cdb5fc50153e378e65e45532f3ea6',
          ['F5B6o']),
    516: ('bench/503-fixture-3-770f3bc', '12c1e43168609f325e018e7a8ba15e03db3c9a97',
          ['F5B-J','F5B-S','F5B-W']),
}


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def api(path, *args):
    return json.loads(command('gh','api',path,'--hostname','github.com',*args))


def threads(pr):
    query = '''query {repository(owner:"cipherstash",name:"skills"){pullRequest(number:%d){
    reviewThreads(first:100){pageInfo{hasNextPage} nodes{id isResolved}}}}}''' % pr
    data = api('graphql','-f','query='+query)['data']['repository']['pullRequest']['reviewThreads']
    if data['pageInfo']['hasNextPage']:
        raise ValueError('unexpected thread volume')
    return {r['id'] for r in data['nodes'] if not r['isResolved']}


def head(pr):
    data = api(f'repos/{REPO}/pulls/{pr}')
    h = data['head']
    if data['state'] != 'open' or h['repo']['full_name'] != REPO or h['ref'] != FIXTURES[pr][0]:
        raise ValueError('fixture changed')
    return h['sha']


def fixture_state(pr, expected):
    _, seed, codes = FIXTURES[pr]
    ids = {'PRRT_kwDOUksfi87' + code for code in codes}
    tip = head(pr)
    open_ids = threads(pr)
    if tip != expected or open_ids - ids:
        raise ValueError(f'PR #{pr} has an unexpected head or open review threads')
    return tip == seed and open_ids == ids, ids - open_ids


def run(root, pr, arm, pair, expected, interval=None):
    name = f'{pr}-{arm}-{pair}'
    print(name, flush=True)
    output = root/name
    checkout = root/('checkout-'+name)
    branch, seed, _ = FIXTURES[pr]
    fixture_state(pr, expected)
    command('git', 'init', '--quiet', checkout)
    git = ('git', '-C', checkout)
    command(*git, 'remote', 'add', 'origin', REMOTE)
    ref = 'refs/heads/' + branch
    tracking_ref = 'refs/remotes/origin/' + branch
    command(*git, 'fetch', '--quiet', 'origin', f'{ref}:{tracking_ref}', seed)
    if command(*git, 'rev-parse', tracking_ref) != expected:
        raise ValueError(f'PR #{pr} moved while preparing the checkout')
    command(*git, 'switch', '-c', branch, seed)
    command(*git, 'branch', '--set-upstream-to', 'origin/' + branch)
    _, missing = fixture_state(pr, expected)
    if expected != seed:
        command(*git, 'push', '--force-with-lease=' + ref + ':' + expected, 'origin', seed + ':' + ref)
    for tid in sorted(missing):
        fixture_state(pr, seed)
        result = api('graphql', '-f', 'query=mutation {unresolveReviewThread(input:{threadId:"'+tid+'"}){thread{id}}}')
        if result['data']['unresolveReviewThread']['thread']['id'] != tid:
            raise ValueError(f'could not reopen review thread {tid}')
    if not fixture_state(pr, seed)[0]:
        raise ValueError('seed mismatch')
    extra = ["--interval", str(interval)] if interval else []
    subprocess.run([sys.executable,HERE/'trial.py',*extra,'--checkout',checkout,'--output',output,
                    '--skills',root/arm/'plugins/company-skills/skills','--pr',URL+'/pull/'+str(pr)],check=True)
    return verify(output, pr, interval)


def verify(output, pr, interval=None):
    seed = FIXTURES[pr][1]
    tip = head(pr)
    if tip == seed or threads(pr):
        raise ValueError('incomplete fixture')
    checks = api(f'repos/{REPO}/commits/{tip}/check-runs')['check_runs']
    passed = {c['name'] for c in checks if c['conclusion']=='success'}
    if not {'validate','rust-check-suite','typescript-check-suite','go-check-suite'} <= passed:
        raise ValueError('checks incomplete')
    if interval:
        rows = [json.loads(line) for line in (output/'polls.jsonl').read_text().splitlines()]
        if not rows or any(row['interval'] != interval for row in rows):
            raise ValueError('unexpected polling interval')
        if rows[-1]['status'] != 'passed' or rows[-1]['head'] != tip:
            raise ValueError('observer did not confirm the fixture tip')
        times = {c['name']: c['completed_at'] for c in checks if c['conclusion']=='success'}
        (output/'check_times.json').write_text(json.dumps(times))
    comments = api(f'repos/{REPO}/issues/{pr}/comments?per_page=100')
    summaries = [c for c in comments if '<!-- review-fix-loop:summary -->' in c['body']]
    if len(summaries)!=1 or tip[:7] not in summaries[0]['body']:
        raise ValueError('verify summary')
    (output/'evidence.json').write_text(json.dumps(dict(head=tip, checks=sorted(passed), summary=summaries[0]['body'])))
    marker = output/".verified.tmp"
    marker.write_text('{"complete":true}')
    marker.replace(output/"verified.json")
    return tip


def expected_tips(values):
    result = {}
    for value in values:
        pr, separator, tip = value.partition('=')
        if not separator or not pr.isdecimal() or not SHA.fullmatch(tip):
            raise ValueError(f'invalid expected tip {value!r}, use PR=FULL_SHA')
        number = int(pr)
        if number in result:
            raise ValueError(f'duplicate expected tip for PR #{number}')
        result[number] = tip
    return result


def schedule(fixtures):
    for pr in fixtures:
        for pair in range(1, 4):
            for arm in (reversed(REVS) if pair == 2 else REVS):
                yield pr, arm, pair


def pending_trials(root, config):
    tips = {int(pr): sha for pr, sha in config["expected_tips"].items()}
    pending = []
    for pr, arm, pair in schedule(config["fixtures"]):
        output = root/f'{pr}-{arm}-{pair}'
        marker = output/"verified.json"
        if not marker.exists():
            pending.append((pr, arm, pair))
            continue
        if pending or json.loads(marker.read_text()) != {"complete": True}:
            raise ValueError(f'invalid completion marker for {output.name}')
        tip = json.loads((output/"evidence.json").read_text())["head"]
        if not SHA.fullmatch(tip) or tip == FIXTURES[pr][1]:
            raise ValueError(f'invalid completed tip for {output.name}')
        tips[pr] = tip
    return pending, tips


def execute(root, config, resume, polling):
    pending, tips = pending_trials(root, config)
    for arm, rev in (config["revisions"].items() if pending else ()):
        checkout = root/arm
        git = ("git", "-C", checkout)
        if not checkout.exists():
            command("git", "init", "--quiet", checkout)
        command(*git, "fetch", "--quiet", REMOTE, rev)
        command(*git, "checkout", "--quiet", "--detach", rev)
    if resume and pending:
        tips[pending[0][0]] = resume
    # Preflight the fixtures that still have trials before resetting either branch.
    for pr in dict.fromkeys(pr for pr, _, _ in pending):
        fixture_state(pr, tips[pr])
    for index, (pr, arm, pair) in enumerate(pending):
        name = f"{pr}-{arm}-{pair}"
        paths = [root/name, root/("checkout-" + name)]
        if any(path.exists() for path in paths):
            if not resume or index:
                raise ValueError(f'unexpected existing trial files for {name}')
            stamp = time.time_ns()
            for path in paths:
                if path.exists():
                    path.rename(root/f"excluded-{stamp}-{path.name}")
        tips[pr] = run(root, pr, arm, pair, tips[pr], config.get("intervals", {}).get(arm))
    subprocess.run([sys.executable, HERE/("poll_report.py" if polling else "report.py"), root], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--resume", metavar="EXPECTED_TIP")
    parser.add_argument("--expected-tip", action="append", default=[], metavar="PR=FULL_SHA")
    parser.add_argument("root", type=Path)
    parser.add_argument("--multi-only", action="store_true")
    parser.add_argument("--polling", action="store_true", help="Compare 10 and 20 seconds on #516 at the same revision")
    args = parser.parse_args()
    root = args.root.resolve()
    fixtures = [516] if args.multi_only or args.polling else list(FIXTURES)
    config = dict(fixtures=fixtures, revisions=REVS)
    if args.polling:
        intervals = {"baseline": 10, "candidate": 20}
        config.update(revisions=dict.fromkeys(intervals, REVS["candidate"]), intervals=intervals)
    if args.live:
        try:
            tips = expected_tips(args.expected_tip)
        except ValueError as exc:
            parser.error(str(exc))
        if set(tips) != set(fixtures):
            parser.error("supply one --expected-tip for each selected fixture")
        config["expected_tips"] = {str(pr): tip for pr, tip in tips.items()}
        root.mkdir(mode=0o700)
    elif args.expected_tip or not SHA.fullmatch(args.resume):
        parser.error("--resume takes a full expected SHA for the first unfinished trial")

    with (root/".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config_path = root/"config.json"
        if args.live:
            config_path.write_text(json.dumps(config))
        else:
            saved = json.loads(config_path.read_text())
            config["expected_tips"] = saved.get("expected_tips")
            saved_tips = config["expected_tips"]
            if (
                saved != config or not isinstance(saved_tips, dict)
                or set(saved_tips) != {str(pr) for pr in fixtures}
                or not all(isinstance(tip, str) and SHA.fullmatch(tip) for tip in saved_tips.values())
            ):
                parser.error("resume configuration differs from original run")
        execute(root, config, args.resume, args.polling)


if __name__ == "__main__":
    main()
