#!/usr/bin/env python3
"""Adds up the logs of `module/live/test_hard.py pair`, short trials against longer ones, as a table in markdown.

usage: proof/pair_sum.py LOG ... [--run ID] [--servers 6] [--pairs 4] [--once-in 400000]     one log for each server
It ends with 1, and says what is missing, when a server or an update is not there, did not end, or is there twice, and when a check failed.
Logs of different commits are refused."""
import argparse
import json
import math
import re
import statistics
import sys
from collections import Counter

LINE = re.compile(r'^(?:\S+Z )?(PLAN|BEGIN|CASE|END) (\{.*\})\s*$')      # GitHub puts the time in front
BAD = re.compile(r'^(?:\S+Z )?(FAIL .*)')
OVER = re.compile(r'^(?:\S+Z )?hard: (all right|\d+ checks failed)')
ARMS = ('short', 'longer')
COMMIT = re.compile(r' fetch .*\+([0-9a-f]{40}):refs/')      # as actions/checkout shows it
PLACES = ('exam', 'one machine', 'going to all', 'all machines', 'last look', 'keeping')


def came(case):
    """What came of an update, in the words of the table. Only code that did wrong during it can be caught."""
    result, during, keeping, after = case['result'], case.get('dice_during', 0), case.get('dice_keeping', 0), case.get('dice_after', 0)
    if result == 'caught':
        return f'caught: {case["where"]}' if during and case['where'] in PLACES else 'blamed for nothing'
    if result == 'kept' and case['code'] == 'bad':
        return ('kept, though it did wrong during the update' if during else 'kept, and it did wrong while it was being kept' if keeping
                else 'kept, and it did wrong after' if after else 'kept, and it never did wrong meanwhile')
    return result


def read(path, missing, failed, commits):
    """One server: its plan and {(code, pair, setting): case}."""
    plan, cases, open_case, ended, over, order, fails = None, {}, None, None, None, [], []
    with open(path, errors='replace') as file:
        for line in file:
            if found := COMMIT.search(line):
                commits.setdefault(found[1], []).append(path)
            if found := BAD.match(line):
                fails.append(found[1].strip()[:300])
            if found := OVER.match(line):
                over = found[1]
            if not (found := LINE.match(line)):
                continue
            kind, said = found[1], json.loads(found[2])
            if kind == 'PLAN':
                if plan:
                    missing.append(f'{path}: it has two plans, so it is not the log of one server')
                plan = said
            elif kind == 'END':
                ended = said
            else:
                key = said['code'], said['pair'], said['arm']
                if kind == 'BEGIN':
                    if key in cases:
                        missing.append(f'{path}: {key} is there twice')
                    order.append(key)
                    open_case = cases[key] = {**said, 'result': 'unfinished'}
                elif open_case is None or cases.get(key) is not open_case:
                    missing.append(f'{path}: {key} ends and never began')
                else:
                    cases[key], open_case = said, None
    who = f'server {plan["server"]}' if plan else path
    if over and over != 'all right':
        fails.append(f'hard: {over}')
    failed += [f'{who}: {what}' for what in fails]
    if not plan:
        missing.append(f'{path}: no plan, so the test never began')
        return None, cases
    first, second = ARMS if plan['start'] == 'short' else ARMS[::-1]
    wanted = [(code, pair, arm) for pair in range(plan['pairs']) for code in ('bad', 'right') for arm in ((first, second) if pair % 2 == 0 else (second, first))]
    missing += [f'{who}: {code} code, pair {pair + 1}, {arm}: never began' for code, pair, arm in wanted if (code, pair, arm) not in cases]
    missing += [f'{who}: {code} code, pair {pair + 1}, {arm}: unfinished' for (code, pair, arm), case in cases.items() if case['result'] == 'unfinished']
    if order != wanted[:len(order)]:
        missing.append(f'{who}: the updates came in another order than planned')
    for (code, pair, arm), case in cases.items():
        if any(case.get(name) != value for name, value in plan['arms'][arm].items()):
            missing.append(f'{who}: {code} code, pair {pair + 1}, {arm}: not with the settings of the plan')
    if not ended:
        missing.append(f'{who}: the test did not come to its end')
    elif ended['lost']:
        missing.append(f'{who}: lines of Linux\'s log were lost, so rare faults may be missing')
    if not over:
        missing.append(f'{who}: the log stops before the test was over')
    return plan, cases


def spread(found):
    return f'{statistics.median(found):,.0f} ({min(found):,.0f} to {max(found):,.0f})' if found else 'none'


def main():
    options = argparse.ArgumentParser(usage=__doc__.split('usage: ')[1])
    options.add_argument('logs', nargs='+')
    options.add_argument('--run', help='the number of the run, to be shown')
    options.add_argument('--servers', type=int, default=6)
    options.add_argument('--pairs', type=int, default=4)
    options.add_argument('--once-in', type=int, default=400000)
    options = options.parse_args()
    missing, failed, commits, servers = [], [], {}, {}
    for path in options.logs:
        plan, cases = read(path, missing, failed, commits)
        if plan and plan['server'] in servers:
            missing.append(f'{path}: server {plan["server"]} is there twice. Only the first is counted')
        elif plan:
            servers[plan['server']] = plan, cases
    if len(commits) > 1:
        sys.exit(f'pair_sum: these logs are of different commits, so they are not one run: {commits}')
    missing += [f'server {number}: no log' for number in range(1, options.servers + 1) if number not in servers]
    missing += [f'server {number}: not one of the {options.servers}' for number in servers if not 1 <= number <= options.servers]
    plans = [plan for plan, _ in servers.values()]
    if len({json.dumps({name: value for name, value in plan.items() if name not in ('server', 'start')}, sort_keys=True) for plan in plans}) > 1:
        missing.append('the servers ran with different settings')
    if any(plan['pairs'] != options.pairs for plan in plans):
        missing.append(f'not every server was to run {options.pairs} pairs')
    if any(plan['once_in'] != options.once_in for plan in plans):
        missing.append(f'not every server had code that is wrong once in {options.once_in}')
    starts = Counter(plan['start'] for plan in plans)
    if starts['short'] != starts['longer']:
        missing.append(f'not as many servers began with one setting as with the other: {dict(starts)}')

    of, once_in = options.servers * options.pairs, plans[0]['once_in'] if plans else 1
    print(f'Run {options.run or "not given"}, commit {", ".join(commits) or "not in the logs"}\n')
    for code in ('bad', 'right'):
        by = {arm: [case for _, cases in servers.values() for (kind, _, its), case in cases.items() if (kind, its) == (code, arm)] for arm in ARMS}
        counts = {arm: Counter(map(came, cases)) for arm, cases in by.items()}
        for arm in ARMS:
            counts[arm]['never began, or no log'] = of - len(by[arm])
        print(f'### {code.capitalize()} code, {of} pairs\n\n| | short | longer |\n|---|---|---|')
        if code == 'bad':
            print('| **caught** | ' + ' | '.join(f'**{sum(count for what, count in counts[arm].items() if what.startswith("caught"))} of {of}**' for arm in ARMS) + ' |')
            print('| it did wrong during the update | ' + ' | '.join(str(sum(case.get('dice_during', 0) > 0 for case in by[arm])) for arm in ARMS) + ' |')
        rows = {what for arm in ARMS for what, count in counts[arm].items() if count}
        for what in sorted(rows, key=lambda what: (not what.startswith('caught'), not what.startswith('kept'), what)):
            print(f'| {what} | ' + ' | '.join(str(counts[arm][what]) for arm in ARMS) + ' |')
        for kind, only in (('all that ended', lambda case: True), ('only those kept', lambda case: case['result'] == 'kept')):
            ended = {arm: [case for case in by[arm] if 'on_trial' in case and only(case)] for arm in ARMS}
            for label, what in (('dice thrown on trial', 'thrown'), ('pages compared on trial', 'pages')):
                print(f'| {label}, {kind}: median (lowest to highest) | ' + ' | '.join(spread([case['on_trial'][what] for case in ended[arm]]) for arm in ARMS) + ' |')
            print(f'| seconds of the update, {kind} | ' + ' | '.join(spread([case['update_s'] for case in ended[arm]]) for arm in ARMS) + ' |')
        if code == 'bad':
            whole = {arm: [case['on_trial']['thrown'] for _, cases in servers.values() for (kind, _, its), case in cases.items()
                           if (kind, its) == ('right', arm) and case['result'] == 'kept'] for arm in ARMS}
            print('| share kept that the dice alone would give | ' + ' | '.join(f'{statistics.mean(math.exp(-thrown / once_in) for thrown in whole[arm]):.0%}, from {len(whole[arm])} updates with right code' if whole[arm] else 'not known' for arm in ARMS) + ' |')
            tried = {arm: [case for case in by[arm] if came(case).startswith(('caught', 'kept'))] for arm in ARMS}
            print('| share really kept, of those kept or caught | ' + ' | '.join(f'{sum(case["result"] == "kept" for case in tried[arm]) / len(tried[arm]):.0%} of {len(tried[arm])}' if tried[arm] else 'none' for arm in ARMS) + ' |')
        print()
        if code == 'bad':
            pairs = Counter()
            for _, cases in servers.values():
                for pair in range(options.pairs):
                    both = [cases.get((code, pair, arm)) for arm in ARMS]
                    if any(case is None or case['result'] == 'unfinished' for case in both):
                        continue
                    pairs[tuple(came(case).startswith('caught') for case in both)] += 1
            print(f'Of {sum(pairs.values())} whole pairs with bad code: caught by both {pairs[True, True]}, only by the longer {pairs[False, True]}, only by the short {pairs[True, False]}, by neither {pairs[False, False]}.\n')
    print('### Each update\n\n| Server | Pair | Code | Setting | What came of it | Dice: during, while kept, after | Machines, harmed | Thrown on trial | Pages on trial | Seconds |\n|---|---|---|---|---|---|---|---|---|---|')
    for number, (_, cases) in sorted(servers.items()):
        for (code, pair, arm), case in cases.items():
            print(f'| {number} | {pair + 1} | {code} | {arm} | {came(case)} | {case.get("dice_during", "?")}, {case.get("dice_keeping", "?")}, {case.get("dice_after", "?")} | {case.get("machines", "?")}, {case.get("harmed", "?")}{"" if case.get("home", True) else ", and the one they come from"} | {case.get("on_trial", {}).get("thrown", "?")} | {case.get("on_trial", {}).get("pages", "?")} | {case.get("update_s", "?")} |')
    print(f'\n### Checks that failed: {len(failed) or "none"}\n')
    for what in failed:
        print('- ' + what.replace('|', '/'))
        print(f'pair_sum: {what}', file=sys.stderr)
    if missing:
        print(f'\n**NOT WHOLE: {len(missing)} things are missing or wrong**\n')
        for what in missing:
            print(f'- {what}')
            print(f'pair_sum: {what}', file=sys.stderr)
    return bool(missing or failed)


if __name__ == '__main__':
    sys.exit(main())
