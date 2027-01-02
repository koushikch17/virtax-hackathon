#!/usr/bin/env python3
"""Tests sum.py without a server: the records pass, and a copy of them that was damaged does not.

usage: python3 judge/cut/test_sum.py [SUM]        SUM is another sum.py to be tested, for example an older one

Each damage must be noticed twice: by the status and by a line that says what is wrong."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, 'results')
SUM = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'sum.py')
failures = []


def check(what, good, seen=''):
    print('ok  ' if good else 'FAIL', what, seen)
    if not good:
        failures.append(what)


def ask(*words):
    ran = subprocess.run([sys.executable, SUM, *words], capture_output=True, text=True)
    return ran.returncode, ran.stdout, ran.stderr


def copied(folder):
    """The records, without the runs before the fix."""
    os.mkdir(folder)
    for name in os.listdir(RESULTS):
        if name.endswith('.json'):
            shutil.copy(os.path.join(RESULTS, name), folder)


def change(name, how):
    """A damage: the record `name` is read, changed by `how` and written again."""
    def damage(folder):
        with open(f'{folder}/{name}.json') as file:
            given = json.load(file)
        how(given)
        with open(f'{folder}/{name}.json', 'w') as file:
            json.dump(given, file)
    return damage


def remove_all(folder):
    for name in os.listdir(folder):
        os.remove(f'{folder}/{name}')


def cut_short(folder):
    with open(f'{folder}/order-vx.json', 'r+') as file:
        file.truncate(5000)


def not_reached(given):
    one = given['cases'][20]
    given['cases'][20] = {'step': one['step'], 'victim': one['victim'], 'reached': False, 'why': 'made up by the test'}


def other_end(given):
    """A cut that left the old memory ends with the new one, as it may in another run."""
    one = next(one for one in given['cases'] if one['after']['memory'] == 'old')
    one['after'].update(memory='new', seen_inside='new')


# what, the damage, and what the line must say
DAMAGES = [
    ('an empty folder', remove_all, 'no records'),
    ('a folder that is not there', shutil.rmtree, 'no records'),
    ('a group is missing', lambda folder: os.remove(f'{folder}/order-worker.json'), 'order: worker: the group is missing'),
    ('the groups of one kind are missing', lambda folder: [os.remove(f'{folder}/{name}') for name in os.listdir(folder) if name.startswith('chain')], 'chain: splinter: the group is missing'),
    ('a case of the heal is missing', change('order-vx', lambda given: given['cases'].pop(30)), 'order: vx: 26 of 64 compared: missing'),
    ('a case of the long way is missing', change('chain-worker', lambda given: given['cases'].pop(7)), 'chain: worker: call 7, '),
    ('a group without cases', change('order-control', lambda given: given['cases'].clear()), 'order: control: vx has made the undo file: missing'),
    ('a repeated case stands for a missing one', change('order-control', lambda given: given['cases'].__setitem__(30, given['cases'][31])), 'order: control: 27 of 64 compared: 2 times'),
    ('the same in the long way', change('chain-control', lambda given: given['cases'].__setitem__(30, given['cases'][31])), 'chain: control: call 31, '),
    ('a case nobody knows', change('order-vx', lambda given: given['cases'].append({**given['cases'][30], 'step': '65 of 64 compared'})), 'order: vx: 65 of 64 compared: not expected'),
    ('a group nobody knows', lambda folder: shutil.copy(f'{folder}/order-vx.json', f'{folder}/order-other.json'), 'order: other: the group is not expected'),
    ('the record has another victim', change('order-vx', lambda given: given.update(victim='control')), 'order: vx: the record is of order: control'),
    ('one case has another victim', change('order-vx', lambda given: given['cases'][30].update(victim='control')), 'order: vx: 26 of 64 compared: the victim is control'),
    ('a step was not reached', change('order-worker', not_reached), 'order: worker: 16 of 64 compared: not reached'),
    ('a mixed memory', change('order-worker', lambda given: given['cases'][80]['after'].update(memory='mixed: 32 old, 32 new, 0 neither')), 'order: worker: a memory that is mixed, 1 times'),
    ('the monitor was killed and its machine is there', change('order-monitor', lambda given: given['cases'][80]['after'].update(memory='new')), 'order: monitor: 12 of 64 written: the machine should be gone'),
    ('a record that is cut short', cut_short, 'order-vx.json: cannot be read'),
    ('a record that is no record', change('chain-splinter', lambda given: given.pop('cases')), 'chain-splinter.json: cannot be read'),
    ('a case without its answers', change('chain-splinter', lambda given: given['cases'][9].pop('after')), 'chain-splinter.json: cannot be read'),
]


def main():
    with open(os.path.join(HERE, '..', 'README.md'), encoding='utf-8') as file:
        table = [line for line in file.read().splitlines() if line.startswith(('| Killed | Steps', '| chain: ', '| order: '))]
    for what, words in (('the records', []), ('the records, by their folder', [RESULTS]), ('the records, with the old and new ones counted', [RESULTS, '--archive'])):
        code, said, error = ask(*words)
        check(f'{what}: pass, with the table of the README', code == 0 and [line for line in said.splitlines() if not line.startswith('|---')] == table, error[-300:])
    code, said, _ = ask(RESULTS, '--expect')
    with open(os.path.join(HERE, 'expected.json')) as file:
        check('expected.json is what the records give', code == 0 and said == file.read())
    with tempfile.TemporaryDirectory() as top:
        for n, (what, damage, reason) in enumerate(DAMAGES):
            folder = f'{top}/{n}'
            copied(folder)
            damage(folder)
            code, said, error = ask(folder)
            lines = [line for line in said.splitlines() if line.startswith('WRONG') and reason in line]
            check(f'{what}: does not pass', code != 0 and lines and not error, f'(status {code}) {lines[0] if lines else "no reason given" + (", it broke off" if error else "")}')
        folder = f'{top}/new'
        copied(folder)
        change('order-vx', other_end)(folder)
        check('a new run with the same cases and another split: passes', ask(folder)[0] == 0)
        code, said, _ = ask(folder, '--archive')
        check('the same in place of the archive: does not pass', code != 0 and 'order: vx: 2 old and 136 new, the archive has 3 and 135' in said)
    print(f'{len(failures)} failed: {failures}' if failures else 'all good')
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
