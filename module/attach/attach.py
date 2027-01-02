#!/usr/bin/env python3
"""Takes over the virtax_host that runs on this server, with the machines on it, and gives it back.

usage: sudo attach.py on [--wait SECONDS] [--watch MINUTES] [--strict]      takes over: memory is repaired and the module's code can be replaced
       sudo attach.py off [--wait SECONDS] [--lost]      gives it back to virtax's own code
       sudo attach.py status                 how things are

`on` may be asked again at any time: it goes on from where things stand. Ctrl-C while it waits takes everything back.
With --watch our code stays on trial for so many minutes more: each page is compared, and at the first wrong one virtax's own code
comes back by itself. The repair starts after that time. It ends when the time is over, so keep the connection, or start it with nohup.
With --strict our code is kept only when the trial compared at least one page, and each look could tell that its page was right. Else all
is taken back, with 3. It goes together with --watch. It is a rule of this program, and the kernel does not enforce it: the program looks just
before each `confirm` and once just after. A wrong page that is counted later is missed, and after `confirm` no wrong page brings virtax's
own code back by itself. So is a check_trial that is switched off and on again between two looks. Who writes `confirm` by hand is not held to it.
It ends with 0: done. 3: refused, and nothing is changed. 1: it failed on the way, and the text says how things are.
status ends with 0 only when the module is attached and the repair is on."""
import argparse
import errno
import fcntl
import glob
import hashlib
import itertools
import os
import signal
import subprocess
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = 'virtax_attach'
PLACE = f'/sys/module/{NAME}'
PATCH = f'/sys/kernel/livepatch/{NAME}'
HOST = '/sys/module/virtax_host'
LOCK = '/run/virtax_attach.lock'
WATCH = '/run/virtax_attach.watch'       # what `status` says of the last --watch. Gone when the server starts again
KEPT = os.environ.get('VIRTAX_ATTACH_BUILDS', '/var/lib/virtax-attach')       # what was built here, by kernel and build ID
TRIAL = 10                        # seconds that our code answers and the pages it gives are compared
SPARES, PAUSE = 30, 6             # seconds to wait for spares at most, and without a new layer that has them
LEAVE = 60                        # seconds that virtax's own code gets to let go of its calls: it does not hear that it should
SELF_UNDO = 60                    # seconds after which the module itself goes back, when nobody keeps the code
KEPT_BEFORE = 'our code was kept before, so nothing is watched: `off` first, then `on --watch`'
KEPT_STRICT = 'our code was kept before, so there is no trial that --strict could judge: `off` first, then `on --strict`'
COUNTS = ('pages_checked', 'pages_unsure', 'pages_wrong', 'swaps', 'undos')       # what --strict looks at. In this order: a page is first counted as checked
NOT_COMPARED = 'the module does not compare pages now (check_trial is not Y)'


class Refused(Exception):
    """It was not done. Nothing is changed, or all was taken back."""
    code = 3


class Failed(Refused):
    """It was not done, and something of ours is still there."""
    code = 1


def text(path, otherwise=''):
    try:
        with open(path, errors='replace') as file:
            return file.read().strip()
    except OSError:
        return otherwise


def read(name):
    return text(f'{PLACE}/parameters/{name}')


def number(name):
    return int(read(name) or 0)


def failed_before():
    """Pages of the machines' memory that are marked as failed now. The module looks at all of them."""
    return int((read('failed_before') or '0').split()[0])


def write(name, value, place=f'{PLACE}/parameters'):
    with open(f'{place}/{name}', 'wb', buffering=0) as file:      # with a buffer Python orders it again after a refusal
        file.write(str(value).encode())


def say(part, what, answer=''):
    print(f'{part:<12}{what:<62} {answer}'.rstrip(), flush=True)


def until(true, seconds):
    end = time.monotonic() + seconds
    while not (found := true()) and time.monotonic() < end:
        time.sleep(0.05)
    return found


def many(count, what):
    return f'{count} {what}' + ('' if count == 1 else 's')


# What there is.

def build_id():
    """Of the virtax_host that runs: its ELF note holds three sizes, the name GNU and the ID."""
    with open(f'{HOST}/notes/.note.gnu.build-id', 'rb') as file:
        return file.read()[16:36].hex()


def machines():
    """The processes that run machines: {process: when it started}. virtax may keep one ready that has no machine yet."""
    found = {}
    for stat in glob.glob('/proc/[0-9]*/stat'):
        name, _, rest = text(stat).rpartition(')')
        if name.endswith('(virtax-vmm'):
            found[int(stat.split('/')[2])] = rest.split()[19]
    return found


def say_machines(before):
    after = machines()
    same = len(before.items() & after.items())
    if not before and not after:
        say('machines', 'none')
    elif same == len(before) == len(after):
        say('machines', f'{len(before)} before, {len(after)} now, the same processes')
    else:
        say('machines', f'{len(before)} before, {len(after)} now: {same} the same processes, {len(before) - same} ended, {len(after) - same} new')


def stands():
    """In one word: off, loaded (the patch is off, the module still there), over (tasks change over to us), back (they change
    back), gone (virtax's module was replaced under us), or else attached."""
    if not os.path.isdir(f'{PLACE}/parameters'):
        return 'off'
    if read('left') == 'Y':
        return 'gone'
    if not os.path.isdir(PATCH) or not (enabled := text(f'{PATCH}/enabled')):
        return 'loaded'
    if text(f'{PATCH}/transition') == '1':
        return 'over' if enabled == '1' else 'back'
    return 'attached' if enabled == '1' else 'loaded'


ROOM, OURS, RUNS = 'waits in virtax for room in memory', 'is inside our code', 'runs'


def doing(task):
    """What a task does, by the innermost of its calls that is virtax's or ours."""
    stack = text(f'{task}/stack')
    if 'virtax_away_wait' in stack or 'virtax_brain_wait' in stack:
        return ROOM
    inner = next((line for line in stack.splitlines() if '[virtax_' in line), '')
    return RUNS if not inner else 'is inside virtax' if '[virtax_host]' in inner else OURS


def late():
    """Which tasks have not changed over, and what each does: {(name, what): how many}."""
    wanted, found = text(f'{PATCH}/enabled'), Counter()
    for task in glob.glob('/proc/[0-9]*/task/[0-9]*'):
        if text(f'{task}/patch_state', wanted) not in (wanted, '-1'):
            found[text(f'{task}/comm'), doing(task)] += 1
    return found


def inside():
    """Which tasks are inside virtax's code or ours."""
    found = Counter((text(f'{task}/comm'), doing(task)) for task in glob.glob('/proc/[0-9]*/task/[0-9]*'))
    return Counter({key: count for key, count in found.items() if key[1] != RUNS and key[0] != 'virtax-away'})      # virtax's own thread is always there


def listed(found):
    return [f'    {count} x {name}, which {what}' for (name, what), count in found.items()]


def changed_over(seconds):
    """Waits until every task has changed over. What holds it up is said after five seconds."""
    began, told = time.monotonic(), False
    while stands() in ('over', 'back'):
        past = time.monotonic() - began
        if past > seconds:
            return False
        if past > 5 and not told and (found := late()):
            told = True
            print('    still waiting for', *listed(found), sep='\n', flush=True)
        time.sleep(0.05)
    return True


# The refusals. All of them come before anything is changed.

def other_patches():
    try:
        return sorted(name for name in os.listdir('/sys/kernel/livepatch') if name != NAME)
    except OSError:
        return []


def check():
    if not os.path.isdir(HOST):
        raise Refused('virtax_host is not loaded. Start virtax first')
    if os.uname().machine != 'x86_64':
        raise Refused(f'this works on x86-64 only, and this server is {os.uname().machine}')
    if not os.path.isdir('/sys/kernel/livepatch'):
        raise Refused('this Linux was built without livepatch')
    if text('/sys/module/module/parameters/sig_enforce') == 'Y' or '[none]' not in text('/sys/kernel/security/lockdown', '[none]'):
        raise Refused('this Linux only loads signed modules (Secure Boot), and ours is not signed')
    if 'CONFIG_X86_KERNEL_IBT=y' in text(f'/boot/config-{os.uname().release}'):
        raise Refused('this Linux was built with IBT, with which this does not work')
    if other := other_patches():
        raise Refused(f'another live patch is on ({", ".join(other)}). One that replaces all others would take ours off')


def built():
    """The module for the virtax_host that runs: built here from virtax's source, once. Refuses when that source gives another build."""
    runs = build_id()
    own = hashlib.sha256()
    for path in sorted(path for part in ('live/*.[ch]', 'live/split.py', 'live/build.sh', 'repair/*.[ch]', 'repair/add.py', 'attach/*.[ch]', 'attach/build.sh')
                       for path in glob.glob(f'{HERE}/../{part}')):
        with open(path, 'rb') as file:
            own.update(file.read())
    to = f'{KEPT}/{os.uname().release}-{runs[:16]}-{own.hexdigest()[:12]}'
    if not os.path.exists(f'{to}/{NAME}.ko'):
        say('building', 'our module, from the source of virtax on this server')
        ran = subprocess.run(['bash', f'{HERE}/build.sh', to, runs], capture_output=True, text=True)
        if ran.returncode:
            raise Refused((ran.stderr.strip() or ran.stdout.strip() or 'the build failed').splitlines()[-1])
    return f'{to}/{NAME}.ko'


# The steps.

def take_out(seconds):
    if os.path.isdir(PATCH) and text(f'{PATCH}/enabled') == '1':
        write('enabled', 0, PATCH)
    if not changed_over(seconds):
        return False
    until(lambda: not os.path.isdir(PATCH), 30)
    settle()                # a swap that was under way when somebody took the patch off
    for brain in os.listdir(f'{PLACE}/holders'):
        subprocess.run(['rmmod', brain], capture_output=True)
    ran = None

    def gone():             # Linux lets go of the module a moment after the patch
        nonlocal ran
        ran = subprocess.run(['rmmod', NAME], capture_output=True, text=True)
        return ran.returncode == 0
    if not until(gone, 10):
        raise Failed(f'every call goes to virtax\'s own code again, but our module stays loaded until this server starts anew: {ran.stderr.strip()}.\n'
                     'That is so when somebody has written to `force`, or when a task never came back from our code')
    return True


def hangs(what):
    """Says who is inside, and what follows from it."""
    found = inside()
    lines = [what, *listed(found)]
    if any(doing == ROOM for _, doing in found):
        lines.append('Machines wait for memory: the limit for memory is reached and nothing can be put away. Raise the limit, then ask again')
    if any(doing == OURS for _, doing in found):
        lines.append('A task that hangs in our code cannot be taken out of it. Its machine stands still, the others go on. But until this server starts anew our module '
                     'cannot be taken out, and virtax cannot unload its own')
    return '\n'.join(lines)


def settle():
    """Waits until no swap is under way. A trial that somebody left alone ends by itself."""
    if read('state') not in ('idle', ''):
        say('waiting', 'a swap of the code is under way. Its end comes first')
        if read('state') in ('first', 'trial', 'draining'):
            try:
                write('undo', 1)
            except OSError:
                pass
        if not until(lambda: read('state') in ('idle', ''), SELF_UNDO + 30):
            raise Failed(hangs(f'the swap of the code does not end ({read("state")}). Inside are:'))


def disarm():
    if read('arm') != 'Y':
        return
    try:
        write('arm', 0)
    except OSError as error:
        if error.errno != errno.EBUSY:
            raise
        raise Failed('a failed page is still on its way to virtax\'s put-away file, and the disk does not take it. virtax\'s own code could read '
                     'something wrong there, so the repair stays on. Look at the disk, then ask again')


def to_stock():
    write('first', 0)
    write('trial_ms', 0)
    disarm()
    settle()
    if read('brain') != 'stock':
        write('limit_ms', LEAVE * 1000)
        try:
            write('brain', 'stock')
        except OSError as error:
            if error.errno == errno.EAGAIN:
                return      # not every call comes through us: then the patch goes off at once, and Linux waits for who is inside
            raise
        if not until(lambda: read('state') == 'idle', LEAVE + 5) or read('brain') != 'stock':
            raise Failed(hangs(f'virtax\'s own code could not come back within {LEAVE} s ({read("last")}). Ours goes on answering, without the repair. Inside are:'))


def take_back(why, wait):
    """After an error on the way in. Gives back what there is to say."""
    say('going back', 'to virtax\'s own code')
    lost = failed_before() if stands() == 'attached' else 0
    try:
        if stands() == 'attached':
            to_stock()
        if not take_out(wait):
            raise Failed(explain(late(), wait))
    except (Failed, OSError) as stuck:
        raise Failed(f'{why}\nIt could not all be taken back: {stuck}\n`off` goes on with it')
    if lost:
        why += f'\n{many(lost, "failed page")} went back to virtax\'s own code, which lets machines read them'
    raise Refused(why)


def on(wait, watch=0, strict=False):
    check()
    here = stands()
    if (watch or strict) and here in ('attached', 'over', 'back') and (read('arm') == 'Y' or read('state') == 'idle' and read('brain') != 'stock'):
        raise Refused(KEPT_STRICT if strict else KEPT_BEFORE)
    before = machines()
    if here == 'back':                  # some tasks have left already. They can come back at once
        write('enabled', 1, PATCH)
        here = 'over'
    if here in ('gone', 'loaded'):
        say('cleaning up', 'what an earlier attach left')
        if not take_out(wait):
            raise Failed('an earlier detach has not ended. Ask again later')
        here = 'off'
    if here == 'attached' and read('arm') == 'Y' and read('state') == 'idle':
        say('attached', 'already, and the repair is on')
        protected()
        return
    try:
        if here == 'off':
            file = built()
            say('checking', 'the running virtax_host was built from the source we know', 'yes')
            ran = subprocess.run(['insmod', file], capture_output=True, text=True)
            if ran.returncode:
                raise Refused(f'Linux did not take our module: {ran.stderr.strip()}. See dmesg')
        if read('brain') == 'stock':
            failed = failed_before()
            say('checking', 'pages that failed before we came', failed or 'none')
            if failed:
                raise Refused(f'{many(failed, "page")} of the machines\' memory failed before. virtax lets machines read them, our code would end those machines')
        if not changed_over(wait):
            raise Refused(explain(late(), wait))
        if read('whole') != 'Y':
            raise Refused('Linux does not say of every task that it comes to us: somebody has written to `force`, or has taken the patch off')
        say('taking over', 'the ways into the module', 'done')
        keep_ours(watch, strict)
        arm()
    except (Refused, KeyboardInterrupt, OSError) as error:
        if strict and watch and isinstance(error, KeyboardInterrupt) and text(WATCH):       # also after the minutes of the watch
            note(f'stopped by hand {clock()}')
        if stands() == 'off':
            raise error if isinstance(error, Refused) else Refused(str(error) or 'stopped by you')
        take_back(str(error) or 'stopped by you', wait)
    say_machines(before)


def show_one():
    """Takes the first 64 MiB of one machine's memory out of sight, as virtax does when it must. Each page comes back through the trial."""
    for process in machines():
        try:
            return write('show', f'{process} 0')
        except OSError:         # it has no machine yet, or has just ended
            pass


def note(what):
    with open(WATCH, 'w') as file:
        file.write(what + '\n')


def clock(more=0):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.time() + more))


def pieces():
    """Takes 64 MiB of one machine after the other out of sight, one piece each time it is asked. Machines that run for long ask for few pages by themselves."""
    while True:
        shown = False
        for process in machines():
            for piece in itertools.count():
                try:
                    write('show', f'{process} {piece}')
                except OSError:         # the end of its memory, or it has just ended, or the trial is over
                    break
                shown = True
                yield
        if not shown:
            yield


def watch_on(minutes):
    """The trial goes on. The module itself goes back at a wrong page, also when this program is gone."""
    end = time.monotonic() + minutes * 60
    say('watching', f'each page for {many(minutes, "minute")} more. Until then there is no repair')
    note(f'since {clock()}, until {clock(minutes * 60)}')
    show = pieces()
    try:
        while read('state') == 'trial' and (left := end - time.monotonic()) > 0:
            next(show)
            time.sleep(min(left, 1))
    except KeyboardInterrupt:
        note(f'stopped by hand {clock()}')
        raise


def counts():
    """For --strict: what the module has counted. None for a count that is not there, which number() would call 0."""
    found = {name: read(name) for name in COUNTS}
    return {name: int(count) if count.isdecimal() else None for name, count in found.items()}


def show_each(start):
    """For --strict, when no page was compared yet: asks every machine, not only one, and gives them some seconds more."""
    for process in machines():
        try:
            write('show', f'{process} 0')
        except OSError:         # as in show_one
            pass
    until(lambda: read('state') != 'trial' or counts()['pages_checked'] != start['pages_checked'], TRIAL)


def lacking(start, end):
    """For --strict: why our code may not be kept, or nothing. All of it is read anew. `start`: the counts before our code came. `end`: when the trial is over."""
    state, brain, now = read('state'), read('brain'), counts()
    if state != 'trial' or brain != 'built-in':
        return f'it is not on trial any more (state: {state or "cannot be read"}, code: {brain or "cannot be read"})'
    if time.monotonic() >= end:
        return 'the time of the trial is over'
    if read('check_trial') != 'Y':
        return NOT_COMPARED
    if gone := [name for name in COUNTS if now[name] is None]:
        return f'the module does not say its {", ".join(gone)}'
    if less := [name for name in COUNTS if now[name] < start[name]]:
        return f'{", ".join(less)} went down during the trial, so the module counts anew'
    if (now['swaps'], now['undos']) != (start['swaps'], start['undos']):
        return 'this is another trial than the one we began'
    if wrong := now['pages_wrong'] - start['pages_wrong']:
        return f'{many(wrong, "page")} wrong: {read("wrong")}'
    if unsure := now['pages_unsure'] - start['pages_unsure']:
        return f'for {many(unsure, "page")} the look could not tell'
    if now['pages_checked'] == start['pages_checked']:
        return 'NO page was compared: no machine asked for one'
    return ''


def spoiled(start):
    """For --strict, just after the confirm: what came between the last look and that, or nothing. From here on no wrong page brings virtax's code back by itself."""
    brain, last, now = read('brain'), read('last'), counts()
    if brain != 'built-in' or last != 'done':
        return f'the confirm did not end as it should (code: {brain or "cannot be read"}, the trial ended with: {last or "cannot be read"})'
    for name, what in (('pages_wrong', 'wrong'), ('pages_unsure', 'not to be told')):
        if now[name] is None or now[name] < start[name]:
            return f'the module does not say its {name} any more, or counts anew'
        if more := now[name] - start[name]:
            return f'{many(more, "page")} {what}, seen just after the confirm'
    return ''


def keep_ours(watch=0, strict=False):
    settle()
    if read('brain') != 'stock':
        if watch or strict:             # a swap between two of ours was under way, and has ended
            raise Refused(KEPT_STRICT if strict else KEPT_BEFORE)
        return
    forget()
    write('first', 0)
    write('trial_ms', (watch * 60 + SELF_UNDO) * 1000)     # the module reads it once, at the swap. It cannot be made longer later
    write('limit_ms', LEAVE * 1000)
    checked, unsure = number('pages_checked'), number('pages_unsure')
    if strict:                          # without these there is no use in a trial
        start = counts()
        if gone := [name for name in COUNTS if start[name] is None]:
            raise Refused(f'--strict: the module does not say its {", ".join(gone)}')
        if read('check_trial') != 'Y':
            raise Refused(f'--strict: {NOT_COMPARED}')
    began = time.monotonic()
    write('brain', 'built-in')
    if not until(lambda: read('state') in ('trial', 'idle'), LEAVE + 5):
        raise Refused(hangs(f'after {LEAVE} s some calls are still inside virtax\'s own code:'))
    if strict:
        end = time.monotonic() + watch * 60 + SELF_UNDO - 1        # the module's own clock began a moment before
    until(lambda: read('state') != 'trial', TRIAL / 2)
    if number('pages_checked') == checked:
        show_one()
    until(lambda: read('state') != 'trial', TRIAL / 2)
    if watch and read('state') == 'trial':
        watch_on(watch)
    if strict and counts()['pages_checked'] == start['pages_checked']:
        show_each(start)

    def kept():
        if strict:
            state = read('state')
            if state == 'undoing' or state == 'idle' and read('brain') == 'stock':
                return 'no'             # it went back by itself. How is said below
            if why := lacking(start, end):
                if watch:
                    note(f'ended {clock()}, and our code was not kept: {why}')
                raise Refused(f'--strict: our code was not kept: {why}')
        try:
            write('confirm', 1)
        except OSError as error:            # EAGAIN: a call has been in our code for more than a second
            return 'no' if error.errno != errno.EAGAIN else ''
        return 'yes'
    if until(kept, TRIAL) != 'yes':
        until(lambda: read('state') == 'idle', SELF_UNDO + 10)
        if watch:
            note(f'virtax\'s own code came back by itself, seen {clock()}, {time.monotonic() - began:.0f} s after ours began: {read("last")}' + (f', {read("wrong")}' if read('last') == 'wrong' else ''))
        raise Refused(f'our code was not kept. The trial ended with: {read("last")}' + (f', {read("wrong")}' if read('last') == 'wrong' else ''))
    if strict and (why := spoiled(start)):
        if watch:
            note(f'ended {clock()}, and our code was not kept: {why}')
        raise Refused(f'--strict: our code was taken back: {why}')
    write('trial_ms', 0)
    checked, unsure = number('pages_checked') - checked, number('pages_unsure') - unsure
    if watch:
        note(f'ended {clock()}: {many(watch, "minute")}, {many(checked, "page")} compared, none was wrong')
    say('trial', 'our code answers, and its pages are compared', 'kept')
    print('            ' + (f'{many(checked, "page")} compared, none was wrong' + (f'; for {unsure} the look could not tell' if unsure else '') if checked else
          f'no machine asked for a page in {watch * 60 + TRIAL} s, so NOTHING was compared'), flush=True)
    if strict:
        print(f'            This says that the look works and that {many(checked, "page")} were right, not that the code is right', flush=True)


def arm():
    """The repair, unless it is on."""
    if read('arm') == 'Y':
        return protected()
    account = told()
    try:
        write('arm', 1)
    except OSError as error:
        raise Refused(f'the repair did not start: {many(failed_before(), "page")} failed meanwhile' if error.errno == errno.EHWPOISON else
                      'the repair did not start: another live patch came meanwhile' if number('others') else
                      f'the repair did not start: {error.strerror}. See dmesg')
    if read('hooked') != '1':
        raise Refused('the repair does not hear of failures: something else has the hook on memory_failure')
    # Spares are made for the layer under the most machines first. New layers may keep coming, so this waits only while it gets better.
    looks, made, end, pause = number('looks'), number('made'), time.monotonic() + SPARES, time.monotonic() + PAUSE
    while machines() and time.monotonic() < min(end, pause):
        if number('looks') > looks and number('layers') and not number('waiting'):
            break
        if number('made') != made:
            made, pause = number('made'), time.monotonic() + PAUSE
        time.sleep(0.05)
    marked, now = failed_before(), told()
    protected()
    unheard = marked - sum(now[name] - account[name] for name in ('no_spare', 'pages_lost'))
    if unheard > 0:
        print(f'            {many(unheard, "page")} failed at the moment when the repair was switched on. They are NOT protected', flush=True)


def told():
    """What became of the failures that the module heard of."""
    return Counter({name: int(count) for name, _, count in (each.partition('=') for each in read('account').split())})


def protected():
    """What the repair covers now. Said as it is: a layer without spares has no protection."""
    layers, waiting = number('layers'), number('waiting')
    say('repair', 'spare pages for shared memory', 'on' if layers else 'on, but none are made yet' if waiting else 'on, but no machine shares memory yet')
    if layers:
        print(f'            {many(layers, "shared layer")}, {many(number("data_pages"), "page")} protected', flush=True)
    if waiting:
        print(f'            {many(waiting, "shared layer")} without spares yet, NOT protected. They are looked at each second', flush=True)


def explain(found, wait, what='not every task has changed over'):
    lines = [f'after {wait} s {what}:', *listed(found)]
    if any(what == ROOM for _, what in found):
        lines.append('Machines wait for memory: the limit for memory is reached and nothing can be put away. Raise the limit, then ask again')
    if any(what == OURS for _, what in found):
        lines.append('If it hangs there, our module cannot be taken out before this server starts anew. Its machine stands still, the others go on')
    return '\n'.join(lines)


def off(wait, lost):
    here = stands()
    if here == 'off':
        say('detached', 'already: nothing of ours is loaded')
        return
    before = machines()
    if here == 'attached':
        if read('arm') == 'Y' and not lost and (failed := failed_before()):
            raise Refused(f'{many(failed, "failed page")} could not be rebuilt and still belong to machines. We give them to nobody, virtax\'s own code would.\n'
                          'End the machines that had them, or say `off --lost`')
        to_stock()
        say('giving back', 'virtax\'s own code answers, the repair is off', 'done')
    if not take_out(wait):
        raise Failed(f'{explain(late(), wait)}\nNothing is harmed: virtax\'s own code answers, through us. `off` again waits on, `on` takes over again')
    say('giving back', 'our module is out of Linux', 'done')
    forget()
    say_machines(before)


def forget():
    if os.path.exists(WATCH):
        os.remove(WATCH)


def watched(here):
    """What `status` says of --watch. When the program that watched was ended, only the module knows how it went on."""
    if not (said := text(WATCH)):
        return
    say('watch', said)
    if said.startswith('since') and here == 'attached' and read('state') == 'trial':
        print(f'            {many(number("pages_checked"), "page")} compared, {number("pages_wrong")} wrong', flush=True)
    elif said.startswith('since') and here == 'attached' and read('brain') == 'stock':
        print(f'            virtax\'s own code came back by itself: {read("last")}' + (f', {read("wrong")}' if read('last') == 'wrong' else '') + '. dmesg says when', flush=True)


def status():
    here = stands()
    others = other_patches() if here != 'off' else []
    whole = here == 'attached' and read('arm') == 'Y' and read('brain') != 'stock'
    say('attached', {'off': 'no', 'loaded': 'no. The patch is off and our module is still loaded: `off` takes it out', 'over': 'not yet: tasks change over to us',
                     'back': 'not any more: tasks change back', 'gone': 'no. virtax loaded another virtax_host, which runs its own code: `off`, then `on`',
                     'attached': 'yes' if whole else 'half way: every call comes through us, and no more. `on` goes on, `off` takes it back'}[here])
    if here in ('over', 'back') and (found := late()):
        print(*listed(found), sep='\n')
    if here == 'attached':
        brain, state = read('brain'), read('state')
        say('code', {'stock': 'virtax\'s own', 'built-in': 'ours'}.get(brain, brain) + ('' if state == 'idle' else f' ({state}: a swap is under way)'))
        if state != 'idle' and (found := Counter({key: count for key, count in inside().items() if key[1] != 'is inside virtax'})):
            print(*listed(found), sep='\n')
        if read('arm') == 'Y':
            protected()
            account = told()
            say('failures', f'{account["failed"]} heard of: {account["mended"]} rebuilt, {account["on_the_way"]} were on their way to disk, {account["spares_mended"]} spares made anew')
            if account['pages_lost'] + account['no_spare'] + account['spares_lost']:
                print(f'            LOST: {account["pages_lost"]} could not be rebuilt, {account["no_spare"]} had no spare yet, {account["spares_lost"]} spares')
        else:
            say('repair', 'off')
        if read('whole') != 'Y':
            say('careful', 'Linux does not say of every task that it comes to us. Was something written to `force`?')
    if others:
        say('careful', f'another live patch is on: {", ".join(others)}')
    watched(here)
    say('machines', str(len(machines())))
    return not whole


def stop(number, frame):
    raise KeyboardInterrupt


def main():
    options = argparse.ArgumentParser(usage=__doc__.split('usage: ')[1])
    options.add_argument('what', choices=('on', 'off', 'status'))
    options.add_argument('--wait', type=int, default=60)
    options.add_argument('--lost', action='store_true')
    options.add_argument('--watch', type=int, default=0)
    options.add_argument('--strict', action='store_true')
    options = options.parse_args()
    if not 0 <= options.watch <= 1440:
        sys.exit('attach: --watch takes 0 to 1440 minutes')
    try:
        if os.geteuid():
            raise Refused('this needs root')
        if options.what == 'status':
            return status()
        for each in (signal.SIGTERM, signal.SIGHUP):        # as Ctrl-C: also when the connection to the server breaks
            if not (options.watch and each == signal.SIGHUP and signal.getsignal(each) == signal.SIG_IGN):        # nohup, for a watch that outlives the connection
                signal.signal(each, stop)
        with open(LOCK, 'a+') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise Refused('another attach is at work')
            on(options.wait, options.watch, options.strict) if options.what == 'on' else off(options.wait, options.lost)
    except Refused as why:
        print(f'attach: {"refused" if why.code == 3 else "failed"}. {why}', file=sys.stderr)
        return why.code
    except KeyboardInterrupt:
        print('attach: stopped. Ask again, or look at status', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
