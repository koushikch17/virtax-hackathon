#!/usr/bin/env python3
"""Adds up the logs of `module/live/test_hard.py pair`, short trials against longer ones, as a table in markdown.

usage: proof/pair_sum.py LOG ... [--servers 6] [--pairs 2]     one log for each server
It ends with 1, and says what is missing, when a server or an update is not there, did not end, or is there twice."""
import argparse
import json
import re
import statistics
import sys
from collections import Counter

LINE = re.compile(r'^(?:\S+Z )?(PLAN|BEGIN|CASE|END) (\{.*\})\s*$')      # GitHub puts the time in front
BAD = re.compile(r'^(?:\S+Z )?(FAIL .*)')
OVER = re.compile(r'^(?:\S+Z )?hard: (all right|\d+ checks failed)')
ARMS = ('short', 'longer')
TRIAL = ('one machine', 'going to all', 'all machines', 'last look')
PLACES = ('exam', 'one machine', 'going to all', 'all machines', 'last look', 'keeping')


def came(case):
    """What came of an update, in the words of the table. Only code that did wrong during it can be caught."""
    result, during, keeping, after = case['result'], case.get('dice_during', 0), case.get('dice_keeping', 0), case.get('dice_after', 0)
    if result == 'caught':
        return f'caught: {case["where"]}' if during + keeping and case['where'] in PLACES else 'blamed for nothing'
    if result == 'kept' and case['code'] == 'bad':
        return ('kept, though it did wrong during the update' if during else 'kept, and it did wrong while it was being kept' if keeping
                else 'kept, and it did wrong after' if after else 'kept, and it never did wrong meanwhile')
    return result


def read(path, missing):
    """One server: its plan and {(code, pair, setting): case}."""
    plan, cases, open_case, ended, over, order = None, {}, None, None, None, []
    with open(path, errors='replace') as file:
        for line in file:
            if found := BAD.match(line):
                print(f'{path}: {found[1].strip()[:300]}', file=sys.stderr)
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
    if not plan:
        missing.append(f'{path}: no plan, so the test never began')
        return None, cases
    who = f'server {plan["server"]}'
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
    elif over != 'all right':
        print(f'{who}: {over}', file=sys.stderr)
    return plan, cases


def middle(cases, what):
    """The median of a number over the trials, from one machine to the last look. Only for updates that were kept: the others stop early."""
    found = [sum(case['steps'].get(step, {}).get(what) or 0 for step in TRIAL) for case in cases if case['result'] == 'kept']
    return f'{statistics.median(found):,.0f} ({min(found):,.0f} to {max(found):,.0f})' if found else 'none was kept'


def main():
    options = argparse.ArgumentParser(usage=__doc__.split('usage: ')[1])
    options.add_argument('logs', nargs='+')
    options.add_argument('--servers', type=int, default=6)
    options.add_argument('--pairs', type=int, default=2)
    options = options.parse_args()
    missing, servers = [], {}
    for path in options.logs:
        plan, cases = read(path, missing)
        if plan and plan['server'] in servers:
            missing.append(f'{path}: server {plan["server"]} is there twice. Only the first is counted')
        elif plan:
            servers[plan['server']] = plan, cases
    missing += [f'server {number}: no log' for number in range(1, options.servers + 1) if number not in servers]
    missing += [f'server {number}: not one of the {options.servers}' for number in servers if not 1 <= number <= options.servers]
    plans = [plan for plan, _ in servers.values()]
    if len({json.dumps({name: value for name, value in plan.items() if name not in ('server', 'start')}, sort_keys=True) for plan in plans}) > 1:
        missing.append('the servers ran with different settings')
    if any(plan['pairs'] != options.pairs for plan in plans):
        missing.append(f'not every server was to run {options.pairs} pairs')
    starts = Counter(plan['start'] for plan in plans)
    if starts['short'] != starts['longer']:
        missing.append(f'not as many servers began with one setting as with the other: {dict(starts)}')

    of = options.servers * options.pairs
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
        for label, what in (('faults in both trials, when kept: median (least to most)', 'faults'), ('pages compared, the same', 'pages'), ('seconds, the same', 's')):
            print(f'| {label} | ' + ' | '.join(middle(by[arm], what) for arm in ARMS) + ' |')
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
    print('### Each update\n\n| Server | Pair | Code | Setting | What came of it | Dice: during, while kept, after | Machines harmed | Seconds |\n|---|---|---|---|---|---|---|---|')
    for number, (_, cases) in sorted(servers.items()):
        for (code, pair, arm), case in cases.items():
            print(f'| {number} | {pair + 1} | {code} | {arm} | {came(case)} | {case.get("dice_during", "?")}, {case.get("dice_keeping", "?")}, {case.get("dice_after", "?")} | {case.get("harmed", "?")} | {case.get("update_s", "?")} |')
    if missing:
        print(f'\n**NOT WHOLE: {len(missing)} things are missing or wrong**\n')
        for what in missing:
            print(f'- {what}')
            print(f'pair_sum: {what}', file=sys.stderr)
    return bool(missing)


if __name__ == '__main__':
    sys.exit(main())
