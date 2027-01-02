#!/usr/bin/env python3
"""attach.py on --strict, under real machines: our code is only kept when the trial compared a page.

usage: proof/run.sh module/attach/test_strict.py [FOLDER]     (after module/attach/stock.sh. FOLDER is not used)

nobody    no machine of ours runs. virtax may keep a process ready that has a small start of a machine in it
idle      one machine that only sleeps. Its Linux still has a clock, and attach.py takes a piece of its memory out of sight, so it may ask
          For these two nobody can say before whether a page is asked for. What came is printed, and attach.py's answer must fit it
stopped   five machines that compare their memory, and every virtax-vmm process is stopped (SIGSTOP), so nobody asks. It must be refused, nothing
          of ours may be left, and the machines must go on with the right bytes
busy      the same five run again and copies of them start and end. Now it must be kept, a second --strict is refused, and `off` is as always
then      Ctrl-C in the trial, the comparing switched off in the trial, and --strict together with --watch"""
import argparse
import glob
import os
import re
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[1:1] = [os.path.join(HERE, '..', '..', 'proof')]
import attached  # noqa: E402
import swap  # noqa: E402
from crowd import IMAGE, Busy, Crowd  # noqa: E402
from common import check, failures, kernel_says, monitors, trouble  # noqa: E402
from splinter_mix import disk_from, end, vx, waited  # noqa: E402

NOTHING = 'NO page was compared'


class Strict:
    """attach.py on --strict in the background."""
    def __init__(self, *words):
        self.words, self.began = ('on', '--strict', *words), time.monotonic()
        self.tool = subprocess.Popen([sys.executable, attached.TOOL, *self.words], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def on_trial(self):
        """Waits for the trial. False when attach.py ended before."""
        return waited(lambda: parameter('state') == 'trial' or self.tool.poll() is not None, 120) and self.tool.poll() is None

    def ended(self):
        """What it ended with, what it said, and how many pages it says were compared (None: it does not say)."""
        said, _ = self.tool.communicate(timeout=400)
        print(f'     attach.py {" ".join(self.words)}: {time.monotonic() - self.began:.1f} s, ended with {self.tool.returncode}', *said.splitlines(), sep='\n       | ', flush=True)
        pages = re.search(r'([0-9]+) pages? compared, none was wrong', said)
        return self.tool.returncode, said, int(pages[1]) if pages else None


def parameter(name):
    try:
        return swap.read(name)
    except OSError:         # the module is not there, or not any more
        return ''


def processes():
    """Every process of virtax that runs a machine or is kept ready for one."""
    found = set()
    for file in glob.glob('/proc/[0-9]*/comm'):
        try:
            with open(file) as name:
                if name.read().startswith('virtax-vmm'):
                    found.add(int(file.split('/')[2]))
        except OSError:
            pass
    return found


def tell(which, how):
    for process in which:
        try:
            os.kill(process, how)
        except ProcessLookupError:
            pass


def nothing_left():
    return not attached.loaded() and not os.path.exists(attached.PATCH)


def clean():
    """So that a case that went wrong does not mislead the next one."""
    if attached.loaded():
        attached.off()


def kept():
    return (parameter('brain'), parameter('state'), parameter('arm')) == (attached.BUILT_IN, 'idle', 'Y')


def either(what):
    """Nobody knows before whether a page is asked for here. The answer must fit what came."""
    print(f'== {what}: {len(processes())} processes of virtax, {len(monitors())} of them with memory of a machine', flush=True)
    code, said, pages = Strict().ended()
    if code == 0:
        check(f'{what}: kept, and pages were compared', bool(pages) and kept(), pages)
        attached.off()
    else:
        check(f'{what}: refused with 3, as no page was compared, and nothing of ours is left', code == 3 and NOTHING in said and nothing_left())
    clean()
    return f'{what}: {f"kept, {pages} pages compared" if code == 0 else "refused, no page compared" if NOTHING in said else "something else"}'


def idle():
    machine = vx('machine', 'create', disk_from(IMAGE, 'idle'), '--name', 'idle', '--cpus', '1', '--memory', '256M', '--user', '0', '--wait', '--', 'sleep', '100000', wait=60)['id']
    time.sleep(10)          # it has started, and what it did for that is over
    try:
        return either('idle')
    finally:
        end(machine)


def stopped(crowd):
    print('== stopped: nobody can ask for a page', flush=True)
    all_of_them = processes()
    began = time.monotonic()
    tell(all_of_them, signal.SIGSTOP)
    try:
        code, said, pages = Strict().ended()
        left, now = nothing_left(), processes()
        print(f'     processes of virtax before they run again: {len(now - all_of_them)} new {sorted(now - all_of_them)}, {len(all_of_them - now)} missing {sorted(all_of_them - now)}', flush=True)
    finally:
        tell(all_of_them, signal.SIGCONT)
        print(f'     {len(all_of_them)} processes were stopped for {time.monotonic() - began:.1f} s', flush=True)
    count = '0 pages compared' if NOTHING in said else 'it does not say how many pages were compared' if pages is None else f'{pages} pages compared'
    check('NOBODY ASKS FOR A PAGE: REFUSED, WITH 3', code == 3 and NOTHING in said, count)
    check('nothing of ours is left', left)
    bad = crowd.wrong()     # the same processes, their Linux never started again, and the 16 MiB are right
    check('the machines are the same processes and go on with the right bytes', not bad, bad)
    clean()
    return 'stopped: ' + ('refused, no page compared' if NOTHING in said else f'ended with {code}')


def busy(crowd):
    print('== busy: after the refusal it is asked again', flush=True)
    code, _, pages = Strict().ended()
    check('MACHINES ASK FOR PAGES: KEPT', code == 0 and bool(pages) and kept(), pages)
    code, said, _ = Strict().ended()
    check('once more: refused with 3, as there is no trial, and all stays on', code == 3 and 'kept before' in said and kept())
    attached.off()          # fails when something is left
    check('off is as always', nothing_left())
    clean()
    return f'busy: kept, {pages} pages compared'


def ctrl_c():
    print('== Ctrl-C in the trial', flush=True)
    strict = Strict()
    came = strict.on_trial()
    strict.tool.send_signal(signal.SIGINT)
    code, said, _ = strict.ended()
    check('Ctrl-C in the trial takes all back, with 3', came and code == 3 and 'stopped by you' in said and nothing_left())
    clean()


def not_compared():
    print('== the comparing is switched off in the trial', flush=True)
    strict = Strict()
    came = strict.on_trial()
    if came:
        swap.write('check_trial', 'N')
    code, said, _ = strict.ended()
    check('pages are not compared any more: refused with 3, and nothing of ours is left', came and code == 3 and 'check_trial' in said and nothing_left())
    clean()


def watched():
    print('== with --watch', flush=True)
    code, _, pages = Strict('--watch', '1').ended()
    check('--strict --watch 1: kept after the minute', code == 0 and bool(pages) and kept(), pages)
    clean()


def main():
    options = argparse.ArgumentParser(usage=__doc__.split('usage: ')[1])
    options.add_argument('folder', nargs='?')
    options.parse_args()
    said, seen = len(kernel_says()), []
    attached.build()
    try:
        seen += [either('nobody'), idle()]
        crowd = Crowd('strict')
        seen.append(stopped(crowd))
        around = Busy(crowd)
        seen.append(busy(crowd))
        ctrl_c()
        not_compared()
        watched()
        check('copies and points end', around.ended())
        check('all of them were right', not around.bad, around.bad[:5])
        bad = crowd.wrong()
        check('no machine noticed', not bad, bad)
        crowd.end()
    finally:
        if attached.loaded():
            subprocess.run([sys.executable, attached.TOOL, 'off'])
    bad = trouble(kernel_says()[said:])
    check('Linux reports no trouble', not bad, bad[:5])
    print('What was seen.', *seen, sep='\n     ')
    print(f'test_strict: {len(failures)} failed: {failures}' if failures else 'test_strict: all good')
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
