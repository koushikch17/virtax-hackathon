#!/usr/bin/env python3
"""Ctrl-C while `splinter attach` is at work: virtax's own code must be back when the command ends, not some time after it.

usage: proof/run.sh proof/ctrl_c.py     (on a server with virtax as it is released: module/attach/stock.sh)"""
import os
import signal
import subprocess
import sys
import time

import attached      # first: it sets where modules are looked for
from command import SPLINTER, splinter
from common import check, failures, kernel_says, trouble
from crowd import Crowd

ATTACH = os.path.join(attached.ROOT, 'module', 'attach', 'attach.py')


def stopped(wait, command):
    """Presses Ctrl-C `wait` seconds after our module is in. Ctrl-C reaches every program of a terminal, so here the whole group."""
    ran = subprocess.Popen([sys.executable, *command], start_new_session=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    until = time.monotonic() + 60
    while not attached.loaded() and ran.poll() is None and time.monotonic() < until:
        time.sleep(0.05)
    came = attached.loaded()
    time.sleep(wait)
    os.killpg(ran.pid, signal.SIGINT)
    code = None
    try:
        code = ran.wait(120)
        left = attached.loaded()         # looked at in the moment the command has ended
        said = ran.communicate(timeout=30)[0]
    except subprocess.TimeoutExpired:
        os.killpg(ran.pid, signal.SIGKILL)
        return check(f'Ctrl-C after {wait} s ends the command', False)
    print(f'     {" ".join(map(os.path.basename, command))} ended with {code}', *said.splitlines(), sep='\n       | ', flush=True)
    check(f'Ctrl-C {wait} s after our module came in: it was in, the command did not end well, and nothing of ours is left', came and code not in (0, None) and not left,
          (came, code, left))


def main():
    said, crowd = len(kernel_says()), Crowd('ctrl-c')
    try:
        for command in ([SPLINTER, 'attach'], [ATTACH, 'on', '--strict']):
            for wait in (0, 0.5, 2, 4, 6):
                stopped(wait, command)
        bad = crowd.wrong()
        check('no machine noticed', not bad, bad)
        code, _ = splinter('attach')
        check('afterwards attach works as ever', code == 0 and attached.loaded())
        code, _ = splinter('detach')
        check('and detach', code == 0 and not attached.loaded())
        code = subprocess.run([sys.executable, ATTACH, 'on', '--strict']).returncode
        check('and --strict keeps our code under machines at work', code == 0 and attached.loaded())
        code, _ = splinter('detach')
        check('and detach again', code == 0 and not attached.loaded())
        bad = crowd.wrong()
        check('no machine noticed', not bad, bad)
    finally:
        if attached.loaded():
            splinter('detach')
        crowd.end()
    bad = trouble(kernel_says()[said:])
    check('Linux reports no trouble', not bad, bad[:5])
    print(f'ctrl_c: {len(failures)} failed: {failures}' if failures else 'ctrl_c: all good')
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
