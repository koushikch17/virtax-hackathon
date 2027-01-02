#!/usr/bin/env python3
"""Sums up the cuts in judge/cut/results, and fails when one of them is missing or not as it should be. Needs no server.

usage: python3 judge/cut/sum.py                       the records that are kept here
       python3 judge/cut/sum.py FOLDER                new results of cut.py
       python3 judge/cut/sum.py --expect >NEW.json    makes expected.json again from the records

As it should be: every case of expected.json is there once, the memory is all old or all new, the machine runs with
everything it had, the same heal asked again is done, and nothing is left but the undo file. With the monitor killed
its machine is gone: that is counted apart.

New results: run cut.py once for each group of expected.json, without --only, with --out FOLDER/order-vx.json,
FOLDER/chain-worker.json and so on. They must have the same cases. How many end with the old and how many with the new
memory may differ from run to run, so that is asked only of the records kept here (or with --archive).
Other files in the folder are not looked at."""
import argparse
import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def whole(seen):
    """Whether the machine still has all it had."""
    return (seen['phase'] == 'running' and seen['old_connection'] == '+PONG' and seen['later_values'] == 20 and seen['same_programs'] and seen['same_start']
            and seen['watcher_goes_on'] and seen['watcher']['mixed'] == 0 and seen['seen_inside'] == seen['memory'])


def named(one):
    """What a case is called: its step, and in the long way also the number of the call, as some calls come twice."""
    return f'call {one["call"]}, {one["step"]}' if 'call' in one else one['step']


def read(path):
    """A record, and its cases without the run in which nothing is cut."""
    with open(path, encoding='utf-8') as file:
        given = json.load(file)
    return given, [one for one in given['cases'] if one.get('call') != 0]


def compared(name, victim, cases, expected):
    """What is wrong with the list of cases: each one must be there once, and no other."""
    there = collections.Counter(named(one) for one in cases)
    wrong = [f'{name}: {one}: missing' for one in expected if one not in there]
    wrong += [f'{name}: {one}: {many} times' for one, many in there.items() if many > 1]
    wrong += [f'{name}: {one}: not expected' for one in there if one not in expected]
    return wrong + [f'{name}: {named(one)}: the victim is {one["victim"]}' for one in cases if one['victim'] != victim]


def summed(name, victim, cases):
    """The line of the table, what is wrong with the outcomes, and how many are old and new."""
    seen = [one for one in cases if one['reached']]
    wrong = [f'{name}: {named(one)}: not reached' for one in cases if not one['reached']]
    if victim == 'monitor':
        gone = sum(one['after']['memory'] == 'gone' for one in seen)
        wrong += [f'{name}: {named(one)}: the machine should be gone, its memory is {one["after"]["memory"]}' for one in seen if one['after']['memory'] != 'gone']
        return f'| {name} | {len(cases)} | {len(seen)} | the machine ended with its monitor in {gone} of {len(seen)} | | | | | {sum(bool(rest(one, "left")) for one in seen)} |', wrong, None
    old, new = (sum(one['after']['memory'] == what for one in seen) for what in ('old', 'new'))
    had = sum(whole(one['after']) for one in seen)
    again = sum(not one['again'].get('never') and one['in_the_end']['memory'] == 'new' and one['in_the_end']['health'] == 'healthy' and whole(one['in_the_end']) for one in seen)
    left = sum(bool(rest(one, 'left_in_the_end')) for one in seen)
    for what, number in (('a memory that is mixed', old + new), ('a machine that lost something', had), ('a heal that could not be asked again', again), ('something left behind', len(seen) - left)):
        if number != len(seen):
            wrong.append(f'{name}: {what}, {len(seen) - number} times')
    return f'| {name} | {len(cases)} | {len(seen)} | {old} | {new} | {len(seen) - old - new} | {had} | {again} | {left} |', wrong, [old, new]


def expect(paths):
    """Prints expected.json, made from these records. Groups of one kind must have the same cases."""
    made = {'version': 1, 'groups': {}, 'cases': {}, 'old_and_new_in_the_archive': {}}
    for path in paths:
        given, cases = read(path)
        what, victim = given['what'], given['victim']
        if made['cases'].setdefault(what, [named(one) for one in cases]) != [named(one) for one in cases]:
            print(f'{path} has other cases than the group before it', file=sys.stderr)
            return 1
        made['groups'].setdefault(what, []).append(victim)
        split = summed('', victim, cases)[2]
        if split:
            made['old_and_new_in_the_archive'][f'{what}: {victim}'] = split
    print(json.dumps(made, indent=1))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('folder', nargs='?')
    parser.add_argument('--archive', action='store_true', help='FOLDER is a copy of the records kept here: as many old and new as in expected.json')
    parser.add_argument('--expect', action='store_true', help='only print what expected.json should hold, made from the records')
    options = parser.parse_args()
    folder = options.folder or os.path.join(HERE, 'results')
    paths = sorted(glob.glob(f'{glob.escape(folder)}/order-*.json') + glob.glob(f'{glob.escape(folder)}/chain-*.json'))
    if not paths:
        print(f'WRONG no records (order-*.json, chain-*.json) in {folder}')
        return 1
    if options.expect:
        return expect(paths)
    with open(os.path.join(HERE, 'expected.json'), encoding='utf-8') as file:
        expected = json.load(file)
    groups = [(what, victim) for what, victims in expected['groups'].items() for victim in victims]
    found, wrong = [], []
    print('| Killed | Steps | Reached | Memory all old | All new | Mixed | Machine has all it had | Asked again: done | Something left |')
    print('|---|---|---|---|---|---|---|---|---|')
    for path in paths:
        what, victim = os.path.basename(path)[:-len('.json')].split('-', 1)
        name = f'{what}: {victim}'
        found.append((what, victim))
        if (what, victim) not in groups:
            wrong.append(f'{name}: the group is not expected')
            continue
        try:
            given, cases = read(path)
            if (given['what'], given['victim']) != (what, victim):
                wrong.append(f'{name}: the record is of {given["what"]}: {given["victim"]}')
                continue
            lines = compared(name, victim, cases, expected['cases'][what])
            row, more, split = summed(name, victim, cases)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:      # ValueError: no JSON
            wrong.append(f'{os.path.basename(path)}: cannot be read: {type(error).__name__}: {error}')
            continue
        print(row)
        wrong += lines + more
        before = expected['old_and_new_in_the_archive'].get(name)
        if (options.archive or not options.folder) and split != before:
            wrong.append(f'{name}: {split[0]} old and {split[1]} new, the archive has {before[0]} and {before[1]}')
    wrong += [f'{what}: {victim}: the group is missing' for what, victim in groups if (what, victim) not in found]
    for line in wrong:
        print('WRONG', line)
    return bool(wrong)


def rest(one, when):
    return {what: many for what, many in one[when].items() if what != 'undo file'}


if __name__ == '__main__':
    sys.exit(main())
