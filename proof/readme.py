#!/usr/bin/env python3
"""Runs the commands of README.md, section "On virtax", as they stand there, on a new server that is thrown away.

usage: proof/readme.py one         the first block, the one command, and then its --remove
       proof/readme.py attach      parts 1 and 2: the second and the third block in one shell. The third starts five machines and ends them
       proof/readme.py demo        part 3: the fourth block
       proof/run.sh proof/readme.py machines FOLDER     the five machines. The README starts them, and they go on until FOLDER/end is there

One `bash -e` runs them on a terminal, in an empty folder. How long each command took is said at the end.
It fails when a command fails, when the README has other blocks than these, or when attach says something else than the README shows."""
import os
import pty
import re
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# bash calls this before each simple command of a block. Not inside the scripts that they start.
TELL = '''trap 'echo "@@ $EPOCHREALTIME $BASH_COMMAND"' DEBUG\n'''
QUIET = 'trap - DEBUG\n'


def readme():
    """The bash blocks of the section, and what the README shows of attach."""
    with open(f'{ROOT}/README.md') as file:
        text = file.read()
    section = text.split('\n### On virtax\n')[1].split('\n## ')[0]
    blocks = re.findall(r'^```bash\n(.*?)^```$', section, re.M | re.S)
    begins = [block.split()[:2] for block in blocks]
    if begins != [['git', 'clone'], ['git', 'clone'], ['mkdir', '~/five'], ['git', 'clone']]:
        sys.exit(f'readme: these are not the blocks that this test knows: {begins}')
    return blocks, re.search(r'^```console\n\$ sudo \./splinter attach\n(.*?)^```$', text, re.M | re.S)[1].splitlines()


def machines(folder):
    """Five machines that compare their memory, until FOLDER/end is there. Fails when one was harmed."""
    sys.path.insert(1, f'{ROOT}/proof')
    from crowd import Crowd
    crowd = Crowd('readme')
    open(f'{folder}/ready', 'w').close()
    while not os.path.exists(f'{folder}/end'):
        time.sleep(0.5)
    wrong = crowd.wrong()
    print(f'the five machines, each {crowd.counts()} (looks, wrong): {wrong or "all go on, and none was harmed"}', flush=True)
    crowd.end()
    return bool(wrong)


def on_a_terminal(script):
    """What it printed, and how it ended."""
    said = []

    def read(terminal):
        said.append(os.read(terminal, 65536))
        return re.sub(rb'[^\r\n]*\r(?=[^\r\n])', b'', said[-1])      # without the steps of git's and apt's progress
    # A person's terminal. Without these two git waits for a key before it shows a list.
    os.environ.update(TERM='xterm', LINES='24', COLUMNS='160')
    ended = os.waitstatus_to_exitcode(pty.spawn(['bash', '-e', script], read))
    return b''.join(said).decode(errors='replace').replace('\r', ''), ended


def same(shown, said):
    """The lines of `shown` that are not in `said`. Numbers, and one or many layers, may differ."""
    def plain(text):
        return re.sub(r'layers?', 'layer', re.sub(r'\d+', '0', ' '.join(text.split())))
    return [line for line in shown if plain(line) not in plain(said)]


def main(part):
    blocks, shown = readme()
    folder = tempfile.mkdtemp(prefix='readme-', dir=os.path.expanduser('~'))
    if part == 'attach':
        script = TELL + blocks[1] + blocks[2] + QUIET
    elif part == 'one':
        script = TELL + blocks[0] + 'sudo setup/try.sh --remove\n' + QUIET
    else:
        script = TELL + blocks[3] + QUIET
    with open(f'{folder}/script', 'w') as file:
        file.write(script + 'echo "@@ $EPOCHREALTIME end"\n')
    os.mkdir(f'{folder}/empty')
    os.chdir(f'{folder}/empty')
    said, ended = on_a_terminal(f'{folder}/script')
    marks = re.findall(r'^@@ ([\d.]+) (.*)$', said, re.M)
    print('\nHow long each command took:')
    for (at, command), (after, _) in zip(marks, marks[1:]):
        print(f'{float(after) - float(at):8.1f} s  {command}')
    if ended:
        print(f'FAIL: bash ended with {ended}, in or after: {marks[-1][1] if marks else "nothing"}')
    missing = same(shown, said) if part == 'attach' else []
    if part == 'attach' and 'all go on, and none was harmed' not in said:      # `wait` says nothing of how they ended
        missing.append('the five machines: all go on, and none was harmed')
    for line in missing:
        print(f'FAIL: the README shows this, and attach did not say it: {line}')
    return bool(ended or missing)


if __name__ == '__main__':
    sys.exit(machines(sys.argv[2]) if sys.argv[1] == 'machines' else main(sys.argv[1]))
