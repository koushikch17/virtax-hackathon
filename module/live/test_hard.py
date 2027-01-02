#!/usr/bin/env python3
"""Attacks "one machine first" and update.py while seven machines check their memory.

usage: sudo python3 module/live/test_hard.py FOLDER PART [--seed N] [--rounds N]     (after build.sh and load.sh)

storm     swaps without a break, each with a machine that goes first. At a random moment all follow, or it is undone, or the time ends, or that
          machine is killed. Every end must be true to what it says, and no machine may notice
command   update.py two at a time, killed at random moments, and with the first machine killed under it
bad       new code that is wrong only on the machines that do not go first, and code that is right but slow
hang      new code that never comes back from a fault. No machine may be lost
crash     new code that crashes in the kernel, the same
hang1     new code that passes the exam and then hangs on a real machine. That one is lost, the others must not be
crash1    the same with a crash
late      new code that begins to hang on a real machine a few seconds before it would be kept
locked    new code that crashes while it holds a lock of the module. Then memory must still go to the disk
rare      new code that is wrong once in 1,000, 10,000 and 100,000 faults. The last one may get through, and then the test says so
pilot     right code with trials of 10 seconds and longer, to see how many faults each setting looks at. The longer setting of `pair` is chosen from this
pair      the same rare bad code with the short trial and with the longer one, in turn on the same server, and right code the same way. Says what came of each
press     right code, back and forth for 15 minutes, while memory is short, every processor is busy, and machines come and go. It must not be blamed

hang, crash, hang1, crash1, late and locked leave a server that must be started again. Use one that is thrown away."""
import argparse
import contextlib
import json
import os
import random
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback

sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'first'))
import swap
from common import check, failures, kernel_says, make, monitors, trouble
from splinter_mix import Copy, Failed, capture, end, start_id, vx, waited
from test_fix import AWAY, OLD_FROM, OLD_IS, Copies
from test_refuse import SOURCE
from test_swap import MIB, Control, total
from test_trial import counts
from test_update import Points, changed, goes_on, released, start, update
from update import name_for, show, timed

FAULT = r'^(static vm_fault_t virtax_memory_fault\(struct vm_fault \*vmf\)\n\{\n)'

HANG = '\t\tfor (;;)\n\t\t\tschedule_timeout_uninterruptible(HZ);\n'
CRASH = '\t\tBUG();\n'


def vmms():
    found = set()
    for process in monitors():
        try:
            with open(f'/proc/{process}/comm') as file:
                if file.read().startswith('virtax-vmm'):
                    found.add(process)
        except OSError:
            pass
    return found


class Crowd:
    """Machines from one point, each checking its memory all the time."""
    def __init__(self, point, size):
        self.point, self.made, self.size, self.all = point, 0, size, {}
        self.fill()

    def fill(self):
        """New machines in place of those that were killed."""
        while len(self.all) < self.size:
            before = vmms()
            copy = Copy(self.point, f'live-hard-{self.made}', wait=60)
            self.made += 1
            new = vmms() - before
            assert copy.running and len(new) == 1, f'{copy.why} {new}'
            self.all[new.pop()] = copy

    def kill(self, process):
        """As when its monitor crashes. virtax may start it again, so it is removed after."""
        os.kill(process, signal.SIGKILL)
        return self.all.pop(process)

    def wrong(self, but=()):
        """What is not right with the machines: each must go on and never have been wrong."""
        found = []
        for process, copy in self.all.items():
            if process not in but:
                good, more = goes_on(copy.id)
                if not good:
                    found.append((process, more))
        return found

    def gone(self):
        for copy in self.all.values():
            copy.end()


def put_away(copy):
    """Removes a machine whose monitor was killed. virtax needs a moment to let its disk go."""
    def once():
        try:
            copy.end()
            return True
        except Failed as failed:
            if 'no such machine' in str(failed):      # an earlier try took the machine, and not its disk
                with contextlib.suppress(Failed):
                    vx('disk', 'remove', copy.disk)
                return True
            if 'has not let the disk go yet' not in str(failed):
                raise
            return False
    assert waited(once, 60), 'virtax keeps the disk of a machine that is gone'


def storm(folder, to, machine, crowd, options):
    brains = ('virtax_brain_a', 'virtax_brain_b')
    for brain in brains:
        swap.load(f'{folder}/{brain[-1]}/{brain}.ko')
    before, lies, seen, killed = counts(), [], {}, []
    until = time.monotonic() + 900
    for number in range(options.rounds):
        if time.monotonic() > until:
            break
        old = swap.read('brain')
        new = random.choice([brain for brain in (*brains, swap.BUILT_IN) if brain != old])
        first = random.choice(list(crowd.all))
        act = random.choice(('all', 'all', 'all', 'undo', 'time', 'kill', 'kill and all') if number % 4 == 0 else ('all', 'all', 'undo', 'time'))
        trial, pause, then = random.choice((30, 100, 1000, 5000)), random.uniform(0, 0.06), random.choice(('confirm', 'confirm', 'undo', 'time'))
        if act == 'time' or then == 'time':
            trial = min(trial, 1000)
        errors = []

        def write(name, value):
            try:
                swap.write(name, value)
            except OSError as error:
                errors.append(f'{name}: {error.strerror}')
        swap.write('trial_ms', trial)
        swap.write('first', first)
        swap.write('brain', new)
        for process in random.sample(list(crowd.all), random.choice((0, 0, 1, 3))):
            show(process)
        time.sleep(pause)
        if 'kill' in act:
            killed.append(crowd.kill(first))
        if 'all' in act:
            write('all', 1)
            try:
                if swap.settled(('idle', 'trial')) == 'trial' and then != 'time':
                    write(then, 1)
            except OSError as error:
                errors.append(str(error))
        elif act == 'undo':
            write('undo', 1)
        swap.settled(wait=30)
        now, last = swap.read('brain'), swap.read('last')
        may = {'undo': {'undone', 'expired'}, 'time': {'expired'}, 'kill': {'gone', 'expired'}}.get(act, {'done', 'undone', 'expired', 'gone', 'limit'})
        if now != (new if last == 'done' else old) or last not in may or (last == 'done') > (then == 'confirm'):
            lies.append(f'round {number}: {act}, {then}, {trial} ms: {last}, {old} -> {new} is {now}, {errors}')
        seen[last] = seen.get(last, 0) + 1
        if killed and len(crowd.all) < crowd.size - 2:
            for copy in killed:
                put_away(copy)
            killed.clear()
            crowd.fill()
    for copy in killed:
        put_away(copy)
    swap.write('first', 0)
    swap.write('trial_ms', 0)
    total = {what: count - before[what] for what, count in counts().items()}
    check(f'{options.rounds} swaps, and each ended as it says', sum(seen.values()) == options.rounds and not lies, f'{sum(seen.values())} {seen} {lies[:5]}')
    check('each way to end was seen', {'done', 'undone', 'expired', 'gone'} <= set(seen), seen)
    check('the gate looked and blamed nobody', total['checked'] > 1000 and not total['wrong'], total)
    wrong = crowd.wrong()
    check('no machine noticed', not wrong, wrong)


def never_all_at_once(lines):
    """The swaps that the kernel tells of which had no machine first."""
    return [line for line in kernel_says()[lines:] if 'swap from brain' in line]


def command(folder, to, machine, crowd, options):
    lines = len(kernel_says())
    old, new = f'{to}/old/usr/src/virtax-host-0.1.27', SOURCE
    quick = ('--seconds', 2, '--pages', 5, '--most', 15)
    print('== two at a time', flush=True)
    for number in range(8):
        before = swap.read('brain')
        both = []
        for source in random.sample((old, new), 2) if number % 2 else (random.choice((old, new)),) * 2:
            both.append((source, start(folder, source, *quick)))
            time.sleep(random.choice((0, 0, 0.1, 1, 5)))
        said = [(name_for(source), ran.communicate(timeout=300)[0], ran.returncode) for source, ran in both]
        swap.settled(wait=60)
        now = swap.read('brain')
        won = [name for name, _, ended in said if ended == 0]
        check('two commands at once: what they say is true', all(ended in (0, 1, 2) for *_, ended in said) and 'Traceback' not in ''.join(text for _, text, _ in said)
              and (now in won if won else now == before), f'{before[-10:]} -> {now[-10:]}, {[ended for *_, ended in said]} {[text[-160:] for _, text, ended in said if ended]}')
        check('and the settings are as they were', [swap.read(each) for each in ('first', 'trial_ms')] == ['0', '0'])
    print('== killed in the exam', flush=True)
    control = Control()

    def made():
        held = control.held()
        return held['regions'], held['layers']
    for points in crowd.busy:      # or the numbers never stand still
        points.ended()
    waited(lambda: made() == (time.sleep(3), made())[1], 60)
    start_with = made()
    for number in range(8):
        source = old if name_for(old) != swap.read('brain') else new
        lines_now = len(kernel_says())
        ran = start(folder, source, *quick)
        if number % 2:      # in the middle of it. Else anywhere near it
            waited(lambda: any(' first' in line for line in kernel_says()[lines_now:]), 120)
        else:
            ran.stdout.readline(), ran.stdout.readline()
        time.sleep(random.uniform(0, 0.12))
        ran.kill()
        ran.communicate()
        swap.settled(wait=90)
    left = made()
    ended, said = update(folder, old if name_for(old) != swap.read('brain') else new, *quick)
    check('killed in the exam 8 times: the next update goes well and nothing of them is left in the module', ended == 0 and made() == start_with, f'{start_with} -> {left} -> {made()}')
    print('== killed at random', flush=True)
    for _ in range(12):
        before = swap.read('brain')
        source = old if name_for(old) != before else new
        ran = start(folder, source, *quick[:-1], 6)
        after = random.uniform(0, 22)
        try:
            ran.wait(after)
        except subprocess.TimeoutExpired:
            ran.kill()
        ran.communicate()
        swap.settled(wait=60)
        now = swap.read('brain')
        check('killed: the code is the old, or the new if it was done', now == (name_for(source) if swap.read('last') == 'done' and now != before else before) and (ran.returncode or now != before),
              f'after {after:.1f} s: {ran.returncode}, {swap.read("last")}, {before[-10:]} -> {now[-10:]}')
    print('== the first machine is killed under it', flush=True)
    for _ in range(4):
        before = swap.read('brain')
        source = old if name_for(old) != before else new
        victim, heir = random.sample(list(crowd.all), 2)
        last_one = random.random() < 0.5

        def went():      # it may have gone first in an earlier round too
            return sum(f'process {victim} first' in line for line in kernel_says())
        earlier = went()
        ran = start(folder, source, '--seconds', 6, '--pages', 5, '--most', 20, '--first', victim, *(() if last_one else (heir,)))
        try:
            got = waited(lambda: went() > earlier, 120)
            time.sleep(random.uniform(0, 1.5))
            copy = crowd.kill(victim)
            said = ran.communicate(timeout=300)[0]
            put_away(copy)
        finally:
            ran.kill()
        now = swap.read('brain')
        check('the first machine is killed: with no other to go first nothing changes, else the next one does', got and 'that machine has ended' in said and 'Traceback' not in said
              and (ran.returncode, now) == ((2, before) if last_one else (0, name_for(source))), f'{ran.returncode} {said[-300:]}')
        crowd.fill()
    print('== and then an update like any other', flush=True)
    source = old if name_for(old) != swap.read('brain') else new
    ended, said = update(folder, source)
    check('it goes well', ended == 0 and swap.read('brain') == name_for(source))
    at_once = never_all_at_once(lines)
    check('no new code ever got all machines before one', not at_once, at_once[:3])
    wrong = crowd.wrong()
    check('no machine noticed', not wrong, wrong)


def bad(folder, to, machine, crowd, options):
    first = min(vmms(), key=lambda process: os.stat(f'/proc/{process}').st_ctime_ns)
    before, busy = swap.read('brain'), [Points(copy.id) for copy in list(crowd.all.values())[:3]]
    for what, body, says in (
            ('right on the first machine and wrong on all others', f'\tif (current->tgid != {first} && !strncmp(current->group_leader->comm, "virtax-vmm", 10) && (vmf->pgoff & 63) == 13)\n\t\treturn VM_FAULT_SIGBUS;\n', 'an error for an answer'),
            ('right, but takes 50 ms for each fault', '\tschedule_timeout_uninterruptible(HZ / 20);\n', 'slow')):
        print(f'== code that is {what}', flush=True)
        source = changed(to, f'bad{len(body)}', 'c/fault.c', FAULT, r'\1' + body)
        ended, said = update(folder, source, '--first', first)
        check(f'code that is {what} is not kept', ended == 1 and says in said and swap.read('brain') == before, f'{ended} {swap.read("last")}')
        if swap.read('brain') != before:
            swap.to(before)
        wrong = crowd.wrong()
        check('no machine noticed', not wrong, wrong)
    for points in busy:
        points.ended()


def rare(folder, to, machine, crowd, options):
    before = swap.read('brain')
    for once_in, tries in ((1000, 3), (10000, 3), (100000, 2)):
        source = changed(to, f'rare{once_in}', 'c/fault.c', FAULT, f'\\1\tif (get_random_u32_below({once_in}) == 7)\n\t\treturn VM_FAULT_SIGBUS;\n')
        for _ in range(tries):
            start_with = counts()
            ended, said = update(folder, source, '--seconds', 10)
            kept = swap.read('brain') != before
            if kept:
                swap.to(before)
            seen = {what: count - start_with[what] for what, count in counts().items()}
            what = f'code that is wrong once in {once_in} faults'
            if once_in < 100000:
                check(f'{what} is not kept', ended == 1 and 'an error for an answer' in said and not kept, seen)
            else:
                print(f'     {what} was {"KEPT" if kept else "stopped"}: {seen}', flush=True)
            if not kept:
                wrong = crowd.wrong()
                check('no machine noticed', not wrong, wrong)


DICE = 'a test: the rare fault'


def dice(to, once_in, bad):
    """Code that throws dice at each fault, writes in Linux's log when the number comes, and then gives an error if it is bad. Right code only writes it down."""
    return changed(to, f'{"bad" if bad else "right"}{once_in}', 'c/fault.c', FAULT,
                   f'\\1\tif (get_random_u32_below({once_in}) == 7) {{\n\t\tpr_info("{DICE}\\\\n");\n' + ('\t\treturn VM_FAULT_SIGBUS;\n' if bad else '') + '\t}\n')


class Log:
    """Reads Linux's log all the time. dmesg only has the newest part of it, and does not say when an older line was lost. This does."""
    def __init__(self):
        self.file, self.number, self.fell, self.lost, self.trouble = os.open('/dev/kmsg', os.O_RDONLY | os.O_NONBLOCK), None, 0, 0, []
        self.lock, self.stop = threading.Lock(), threading.Event()
        self.dice()      # what is older does not count, but the number of its last line does
        self.fell, self.lost, self.trouble = 0, 0, []
        self.thread = threading.Thread(target=self.work, daemon=True)
        self.thread.start()

    def work(self):
        while not self.stop.wait(0.2):
            self.dice()

    def dice(self):
        """Reads to the end. How often the number has come since the start."""
        with self.lock:
            while True:
                try:
                    head, _, line = os.read(self.file, 16384).decode(errors='replace').partition(';')
                except BlockingIOError:
                    return self.fell
                except BrokenPipeError:      # lines were written over before they were read
                    self.lost += 1
                    continue
                number = int(head.split(',')[1])
                if self.number is not None and number != self.number + 1:
                    self.lost += 1
                self.number = number
                self.fell += DICE in line
                self.trouble += trouble([line.split('\n')[0]])

    def ended(self):
        self.stop.set()
        self.thread.join()
        self.dice()
        os.close(self.file)
        check('no line of the log was lost, so every rare fault is counted', not self.lost, self.lost)
        check('Linux reported no trouble meanwhile', not self.trouble, self.trouble[:5])


# What update.py says, and what begins then. A line that says how many pages it was ends a part of a trial.
STEPS = (('no machine has the new code yet', 'exam'), ('passed: ', 'between'), ('one machine has the new code', 'one machine'), ('that machine has ended', 'between'),
         ('all machines have the new code', 'all machines'), ('DONE', 'after'))
THEN = {'one machine': 'going to all', 'all machines': 'last look', 'last look': 'keeping'}
ON_TRIAL = ('exam', 'one machine', 'going to all', 'all machines', 'last look')


class Thrown:
    """How often new code threw the dice. Once that code is unloaded nobody can ask any more, so this asks ten times a second and keeps the last answer."""
    def __init__(self, name):
        self.name, self.last, self.stop = name, 0, threading.Event()
        self.ask()
        self.thread = threading.Thread(target=self.work, daemon=True)
        self.thread.start()

    def ask(self):
        with contextlib.suppress(OSError):
            self.last = swap.calls().get(self.name, {}).get('fault', self.last)
        return self.last

    def work(self):
        while not self.stop.wait(0.1):
            self.ask()


def snapshot(log, thrown):
    """`faults` are those the gate timed in new code. `thrown` is how many of them threw the dice: a write to a page that is there already does not."""
    return {'s': time.monotonic(), 'faults': timed()[0], 'pages': counts()['checked'], 'dice': log.dice(), 'thrown': thrown.ask()}


def which_start(machine):
    """It may not answer while a point of it is taken, and here points are taken all the time. So it is asked again."""
    return waited(lambda: start_id(machine, 20), 60)


def harmed(crowd):
    """{process: what is wrong} of the machines. One that virtax started again looks well, but its monitor is another process."""
    found = dict(crowd.wrong())
    alive = vmms()
    for process in crowd.all:
        if process not in alive:
            found[process] = f'its monitor is gone, or virtax started it again. {found.get(process, "")}'
    return found


def replace(crowd, processes, copies):
    """Takes these machines away, and puts new ones in their place. Not while copies start: then nobody can tell which monitor is the new machine's."""
    for process in processes:
        copy = crowd.all.pop(process)
        with contextlib.suppress(ProcessLookupError):
            os.kill(process, signal.SIGKILL)
        put_away(copy)
    if not copies:
        crowd.fill()


def one_update(folder, source, home, crowd, log, options, seconds, pages=20, most=300, **what):
    """One update, and all that came of it, for each step of it. Code that was kept is taken away again at once, and what it did until then is the step `after`.
    `home` is the machine all others come from, and what tells its start from another."""
    before, steps, step, said, last, end_says = swap.read('brain'), {}, 'building', [], None, ''
    case = {**what, 'seconds': seconds, 'pages': pages, 'most': most, 'machines': len(crowd.all) + 1}
    print('BEGIN', json.dumps(case), flush=True)
    case.update(result='unfinished', where='', steps=steps)
    thrown = Thrown(name_for(source))
    began, ran = time.monotonic(), start(folder, source, '--seconds', seconds, '--pages', pages, '--most', most)
    limit = threading.Timer(2 * most + 400, ran.terminate)      # the exam, both trials, and the time to build
    limit.start()

    def add():
        nonlocal last
        now = snapshot(log, thrown)
        if last:
            sums = steps.setdefault(step, dict.fromkeys(now, 0))
            for each in now:
                sums[each] = round(sums[each] + now[each] - last[each], 1)
        last = now
    try:
        add()
        for line in ran.stdout:
            print('    ' + line.rstrip(), flush=True)
            said.append(line)
            then = next((then for words, then in STEPS if line.startswith('update: ' + words)), THEN.get(step, step) if 'none was wrong' in line else step)
            if then != step:
                add()
                step = then
        ended = ran.wait()
        kept = swap.read('brain') != before
        if kept:
            how = swap.to(before)
            check('the code from before is back', how == 'done' and swap.read('brain') == before, how)
        add()
        end_says = next((line for line in reversed(said) if line.startswith(('update: WENT BACK', 'update: NOTHING CHANGED', 'update: DONE'))), '')
        during = sum(each['dice'] for named, each in steps.items() if named != 'after')
        result = ('kept' if kept and ended == 0 else 'unfinished' if kept or ended not in (1, 2) or 'This command was stopped' in end_says else 'nothing tried' if ended == 2
                  else 'too few pages' if 'says too little' in end_says else 'called slow' if 'too slow' in end_says else 'went back for another reason' if 'an error for an answer' not in end_says
                  else 'caught' if what['code'] == 'bad' and during else 'blamed for nothing')
        keeping = steps.get('keeping', {}).get('dice', 0) if result == 'kept' else 0      # code that went back was still on trial then
        case.update(result=result, where='' if result in ('kept', 'nothing tried') else step, dice_during=during - keeping, dice_keeping=keeping,
                    dice_after=steps.get('after', {}).get('dice', 0), update_s=round(time.monotonic() - began, 1),
                    on_trial={each: round(sum(steps.get(named, {}).get(each, 0) for named in ON_TRIAL), 1) for each in ('s', 'faults', 'pages', 'thrown')})
        wrong = harmed(crowd)
        good, more = goes_on(home[0])
        now = which_start(home[0])
        case.update(harmed=len(wrong), home=good and now == home[1])
    except BaseException:
        case['result'] = 'unfinished'
        raise
    finally:
        limit.cancel()
        thrown.stop.set()
        if ran.poll() is None:
            ran.terminate()
        for named, each in steps.items():
            print(f'     {named}: {each["s"]} s, {each["faults"]} faults, {each["pages"]} pages compared, the dice were thrown {each["thrown"]} times and fell {each["dice"]} times', flush=True)
        print('CASE', json.dumps(case), flush=True)
    check('the update came to its end', case['result'] != 'unfinished', end_says)
    if what['code'] == 'right':
        check('right code is kept', case['result'] == 'kept', case['result'])
    else:      # kept or not is what this counts. But what it says must be true
        check('code is not blamed for what it did not do', case['result'] != 'blamed for nothing', end_says)
        check('code that did wrong during the update is not kept', not (case['result'] == 'kept' and case['dice_during']), case['dice_during'])
    if what['code'] == 'bad' and case['result'] == 'kept' and case['dice_keeping'] + case['dice_after']:      # nothing looked any more, so this may be
        print(f'     machines harmed by code that was kept: {wrong}', flush=True)
    else:
        check('no machine noticed', not wrong, wrong)
    check('the machine they all come from goes on, and was not started again', case['home'], f'{more}, {home[1]} -> {now}')
    if not case['home']:
        raise Failed('without that machine this server cannot go on')
    replace(crowd, wrong, options.copies)
    return case


def pilot(folder, to, machine, crowd, options):
    source, home, log = dice(to, options.once_in, False), (machine, which_start(machine)), Log()
    check('the machine they all come from says which start it is', home[1])
    try:
        for seconds in (10, 60, 120, 120, 60, 10):
            one_update(folder, source, home, crowd, log, options, seconds, code='right', copies=options.copies)
    finally:
        log.ended()


def pair(folder, to, machine, crowd, options):
    arms = {'short': {'seconds': 10}, 'longer': {'seconds': options.longer, 'pages': options.longer_pages, 'most': options.longer_most}}
    assert 10 < options.longer < options.longer_most, 'the longer trial must fit in --longer-most'
    print('PLAN', json.dumps({'server': options.server, 'start': options.start, 'pairs': options.pairs, 'once_in': options.once_in, 'copies': options.copies, 'arms': arms}), flush=True)
    codes, log, done = {'bad': dice(to, options.once_in, True), 'right': dice(to, options.once_in, False)}, Log(), 0
    home = machine, which_start(machine)
    check('the machine they all come from says which start it is', home[1])
    first, second = ('short', 'longer') if options.start == 'short' else ('longer', 'short')
    try:
        for number in range(options.pairs):
            for code, source in codes.items():
                for arm in (first, second) if number % 2 == 0 else (second, first):
                    one_update(folder, source, home, crowd, log, options, **arms[arm], code=code, pair=number, arm=arm)
                    done += 1
    finally:
        log.ended()
        print('END', json.dumps({'server': options.server, 'cases': done, 'lost': log.lost}), flush=True)


def press(folder, to, machine, crowd, options):
    control, old, new = Control(), f'{to}/old/usr/src/virtax-host-0.1.27', SOURCE
    file = os.open(AWAY, os.O_RDWR | os.O_CREAT, 0o600)
    os.posix_fallocate(file, 0, 2048 * MIB)
    os.close(file)
    busy = [subprocess.Popen(['sh', '-c', 'while :; do :; done']) for _ in range(2 * os.cpu_count())]
    copies, before, done, most = Copies(crowd.point), counts(), [], 0
    try:
        until = time.monotonic() + 900
        while time.monotonic() < until:
            held = control.held()
            control.put_away(AWAY, total(held) // random.choice((2, 2, 3)))
            waited(lambda: control.held()['put_away'] > 0, 60)
            most = max(most, control.held()['put_away'])
            source = old if name_for(old) != swap.read('brain') else new
            ended, said = update(folder, source, '--seconds', 10, '--most', 120)
            done.append(ended)
            check('right code is kept while memory is short', ended == 0 and swap.read('brain') == name_for(source), ended)
            if random.random() < 0.5:
                control.put_away(AWAY)
    finally:
        control.put_away(AWAY)
        for each in busy:
            each.kill()
            each.wait()
        hangs = copies.ended()
    seen = {what: count - before[what] for what, count in counts().items()}
    check('enough updates, and the gate blamed nobody', len(done) >= 8 and not seen['wrong'], f'{len(done)} updates, {seen}, up to {most // MIB} MiB on the disk')
    check('every copy that started meanwhile had its memory right', not hangs and len(copies.said) > 2 and set(copies.said) == {'same'}, f'{len(copies.said)} {set(copies.said)} {hangs}')
    wrong = crowd.wrong()
    check('no machine noticed', not wrong, wrong)


def lost(folder, to, machine, crowd, body, what, only=False, how=None, seconds=60, says='crashed'):
    """New code that no undo can save the first machine from."""
    before, victim = swap.read('brain'), sorted(crowd.all)[0]
    busy = Points(crowd.all[victim].id)
    source = changed(to, 'lost', *(how(victim) if how else ('c/fault.c', FAULT, r'\1\tif ((vmf->pgoff & 63) == 13' + (f' && current->tgid == {victim}' if only else '') + ')\n' + body)))
    began = time.monotonic()
    ran = start(folder, source, '--first', victim, '--seconds', seconds, '--most', 120)
    try:
        said = ran.communicate(timeout=300)[0]
    except subprocess.TimeoutExpired:
        ran.kill()
        said = 'it never ended\n' + ran.communicate()[0]
    print('    ' + said.strip().replace('\n', '\n    '), flush=True)
    check(f'{what}: the command sees it, goes back and says that it is {says}', ran.returncode == 1 and 'WENT BACK' in said and says in said and 'Traceback' not in said,
          f'{ran.returncode} after {time.monotonic() - began:.0f} s, {swap.read("state")}')
    check('it was found in the exam, before any machine had it' if not only else 'it passed the exam, and was found where it began to go wrong', only == ('one machine has' in said) and (seconds < 60) == ('all machines have' in said))
    check('the machines are on the old code', swap.read('brain') == before)
    busy.stop.set()
    wrong = crowd.wrong(but=(victim,) if only else ())
    check('and go on with their memory right', not wrong, wrong)
    with Copy(crowd.point, 'live-hard-after', wait=60) as copy:
        good, more = goes_on(copy.id) if copy.running else (False, copy.why)
    check('a new machine still starts', good, more)
    if says == 'crashed':
        source = f'{to}/old/usr/src/virtax-host-0.1.27'
        ended, said = update(folder, source, '--seconds', 5)
        check('and the next update goes well, with no new start of the server', ended == 0 and swap.read('brain') == name_for(source), ended)
        wrong = crowd.wrong(but=(victim,) if only else ())
        check('and no machine noticed', not wrong, wrong)


def hang(folder, to, machine, crowd, options):
    lost(folder, to, machine, crowd, HANG, 'code that hangs', says='stuck')


def crash(folder, to, machine, crowd, options):
    lost(folder, to, machine, crowd, CRASH, 'code that crashes')


def hang1(folder, to, machine, crowd, options):
    lost(folder, to, machine, crowd, HANG, 'code that hangs on one real machine', only=True, says='stuck')


def crash1(folder, to, machine, crowd, options):
    lost(folder, to, machine, crowd, CRASH, 'code that crashes on one real machine', only=True)


def late(folder, to, machine, crowd, options):
    wait = random.uniform(11, 16)      # of about 17 seconds
    lost(folder, to, machine, crowd, HANG, f'code that hangs after {wait:.1f} s', only=True, seconds=8, says='stuck', how=lambda victim: ('c/fault.c', FAULT,
         f'\\1\tstatic unsigned long since;\n\tif (current->tgid == {victim} && !since)\n\t\tsince = jiffies;\n'
         f'\tif (current->tgid == {victim} && time_after(jiffies, since + {int(wait * 100)} * HZ / 100))\n{HANG}'))


def locked(folder, to, machine, crowd, options):
    lost(folder, to, machine, crowd, '', 'code that crashes with a lock held', how=lambda victim: (
         'c/page.c', r'^(void virtax_page_copy\(struct page \*to, struct page \*from\)\n\{\n)', r'\1\tif (current->mm)\n\t\tBUG();\n'))
    control = Control()
    file = os.open(AWAY, os.O_RDWR | os.O_CREAT, 0o600)
    os.posix_fallocate(file, 0, 1024 * MIB)
    os.close(file)
    print('== and memory goes to the disk', flush=True)
    control.put_away(AWAY, total(control.held()) // 2)
    check('memory of machines goes to the disk', waited(lambda: control.held()['put_away'] > 16 * MIB, 60), control.held())
    wrong = crowd.wrong()
    check('and the machines go on with their memory right', not wrong, wrong)


PARTS = {part.__name__: part for part in (storm, command, bad, hang, crash, hang1, crash1, late, locked, rare, pilot, pair, press)}


def main():
    options = argparse.ArgumentParser(usage=__doc__.split('usage: ')[1])
    options.add_argument('folder')
    options.add_argument('part', choices=PARTS)
    options.add_argument('--seed', type=int, default=int.from_bytes(os.urandom(4), 'little'))
    options.add_argument('--rounds', type=int, default=300)
    options.add_argument('--once-in', type=int, default=100000)
    options.add_argument('--longer', type=int, default=120, help='for pair: seconds of each trial, in the longer setting')
    options.add_argument('--longer-pages', type=int, default=20, help='and its --pages')
    options.add_argument('--longer-most', type=int, default=300, help='and its --most')
    options.add_argument('--start', choices=('short', 'longer'), default='short', help='for pair: which setting goes first in the first pair. In the next one it is the other')
    options.add_argument('--server', type=int, default=1, help='for pair: its number, so that none can be missing without a word')
    options.add_argument('--pairs', type=int, default=2)
    options.add_argument('--copies', action='store_true', help='for pilot and pair: copies of a machine start all the time')
    options = options.parse_args()
    print(f'hard: {options.part}, --seed {options.seed}', flush=True)
    random.seed(options.seed)
    folder, machine, point, crowd, points = os.path.abspath(options.folder), None, None, None, None
    ruins = options.part in ('hang', 'crash', 'hang1', 'crash1', 'late', 'locked')
    lines = len(kernel_says())
    with tempfile.TemporaryDirectory() as to:
        try:
            released(OLD_FROM, OLD_IS, f'{to}/old')
            machine = make('live-hard')
            subprocess.run(['vx', 'machine', 'exec', machine, '--', 'sh', '-c', 'cp /m/a /m/cold; cp /m/want /m/cold.want'], check=True)
            point = capture(machine, 'live-hard-start')
            crowd, points = Crowd(point, 6), Points(machine)
            crowd.busy = [points]
            copies = Copies(point) if options.copies else None
            try:
                PARTS[options.part](folder, to, machine, crowd, options)
            finally:
                if copies:
                    hangs = copies.ended()
                    check('every copy that started meanwhile had its memory right', not hangs and set(copies.said) == {'same'}, f'{len(copies.said)} {set(copies.said)} {hangs}')
            good, more = goes_on(machine)
            check('the machine they all come from goes on', good, more)
            check('points were taken all the time', not points.ended() and points.taken > 5 and not points.wrong, f'{points.taken} {points.wrong[:2]}')
        except BaseException:
            check('the test came to its end', False, traceback.format_exc())
        finally:
            if points:
                points.ended()
            if not ruins:
                if swap.read('state') in ('trial', 'first'):
                    swap.undo()
                if swap.read('brain') != swap.BUILT_IN:
                    swap.to(swap.BUILT_IN)
                for name in os.listdir('/sys/module'):
                    if name.startswith('virtax_brain_'):
                        said = swap.unload(name)
                        check(f'{name} can be taken out', not said, said)
                crowd and crowd.gone()
                if machine:
                    end(machine)
                if point:
                    vx('point', 'remove', point)
                if options.part == 'press':
                    def let_go():
                        with contextlib.suppress(OSError):
                            Control().put_away()
                            return True
                        return False
                    check('the file for memory can go', waited(let_go, 60))
                    with contextlib.suppress(FileNotFoundError):
                        os.remove(AWAY)
    if not ruins:
        found = trouble(kernel_says()[lines:])
        check('Linux reports no trouble', not found, found[:5])
    print(f'hard: {len(failures)} checks failed' if failures else 'hard: all right')
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
