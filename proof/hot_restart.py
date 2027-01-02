#!/usr/bin/env python3
"""Envoy's own hot restart, an ordinary restart of Envoy, and our heal, each on a machine that is stuck with Envoy's real bug (issue 50320).

Each try has a new machine, and all of them are the same: Envoy is started so that it can be hot restarted (envoy/machine/run-hot), lets in 50
connections, and 11 clients are connected through it. They stay and never connect again. Then the bug is set off. That it is there is shown by
the same health check as in our other tests (envoy/health_envoy.py): healthy before, sick after.

restart        Envoy is ended and started again
hot, 20 s      a new Envoy takes over from the old one, which has to end after 20 s (--drain-time-s 10 --parent-shutdown-time-s 20).
               The clients want to stay longer than that
hot, defaults  the same with Envoy's own times: 600 s to drain, and the old Envoy ends after 900 s. --long waits for that end
heal           a point of the sick machine, `splinter find` and `splinter heal`
heal, known    the bug once more in that same machine: `splinter heal` with the word that is known by then, no search

What counts as what. This was written before the runs that count:

decision       the clock starts when the order is given. By then the machine is known to be sick. Nobody has to notice or decide anything
admitted       a new connection is tried all the time, 50 ms after the last answer. The first one that gets Redis's answer after the decision counts.
               For a heal this holds its search. A hot restart and a restart need no search
since sick     the same from the moment the limit was switched on again, which is when nobody is let in any more. It holds the few seconds in which this
               test looks at the sick machine. They are the same work for all ways
refused later  new connections without an answer after the first one that was admitted
live on        a client lives when its PING through Envoy is answered within 10 s. It is told whether the others were closed or silent. All are asked again 50 ms after they have answered. Counted at the end of
               the watch, which is 40 s from the first admitted connection (--long: 960 s)
ended after    seconds from the decision to the first round of questions in which a client did not answer
longest wait   the longest time between two rounds of answers from the clients, from the decision to the end of the watch, as long as all of them live
let in         how many more connections are let in at once, and with them the clients that live: the sum should be 50. It is counted right after the
               first admitted connection, and again at the end of the watch. The sum is over both Envoys when two run
pause          for how long virtax stopped the machine to write the words, as virtax says. It also stops it a moment for each point, which is in the
               longest wait only
state kept     Envoy's process, its count of refused connections (a counter), and what it says of the connections that are open (a gauge).
               The gauge is right when it is the number of clients that live. It is another word than the count that the limit goes by

It fails when something could not be measured, when the bug did not come, and when a heal did not end with the machine healthy and every client alive.
It does not fail because one way is better than another, or because a hot restart or a restart does not cure: that is a result.

usage: proof/run.sh proof/hot_restart.py [FOLDER] [--rounds 2] [--first 0] [--long] [--only WAY] [--out hot.json]     (needs virtax's programs with our changes)

--first   which way comes first in the first round. Each round begins with the next one
--long    only one try: a hot restart with Envoy's defaults, watched until the old Envoy has ended"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback

from restart import CHECK, ROOT, middle, programs, say

LIMIT, HELD = 50, 10      # one client more is connected by envoy/machine/run-hot
CLIENTS = HELD + 1
TIMES = {'hot, 20 s': ('--drain-time-s', '10', '--parent-shutdown-time-s', '20')}
ROUND = ('restart', 'hot, 20 s', 'hot, defaults', 'heal')
WAYS = (*ROUND, 'heal, known')
failures = []

# In the machine: opens $0 connections and keeps them. For each line that comes in, it says how many of them still answer, and how many it
# gave up as they were silent for 10 seconds. The others that are gone were closed by the other side.
HOLD = r'''trap '' PIPE
exec 2>/dev/null
open=() silent=0
for ((n = 0; n < $0; n++)); do exec {fd}<>/dev/tcp/127.0.0.1/11001 && open+=($fd); done
while IFS= read -r _; do
  alive=()
  for fd in "${open[@]}"; do
    line=
    printf 'PING\r\n' >&$fd && IFS= read -r -t 10 line <&$fd
    [ $? -le 128 ] || silent=$((silent + 1))
    if [ "${line%$'\r'}" = +PONG ]; then alive+=($fd); else exec {fd}>&-; fi
  done
  open=("${alive[@]}")
  echo ${#open[@]} $silent
done'''

# In the machine: for each line that comes in, one new connection. Says 1 when it was served.
KNOCK = r'''trap '' PIPE
exec 2>/dev/null
while IFS= read -r _; do
  line=
  if exec 3<>/dev/tcp/127.0.0.1/11001; then
    printf 'PING\r\n' >&3 && IFS= read -r -t 2 line <&3
    exec 3>&-
  fi
  [ "${line%$'\r'}" = +PONG ] && echo 1 || echo 0
done'''

STATS = r'''exec 3<>/dev/tcp/127.0.0.1/19901
printf 'GET /stats?filter=connection_limit%%7Chot_restart_generation HTTP/1.1\r\nHost: a\r\nConnection: close\r\n\r\n' >&3
cat <&3'''


class Asks(threading.Thread):
    """Asks a program in the machine again and again, 50 ms after its last answer. `seen` holds (asked, answered, the number it said), on the server's clock."""
    def __init__(self, machine, script, *words):
        super().__init__(daemon=True)
        self.seen, self.stop, self.turn = [], False, threading.Lock()      # who holds `turn` keeps it from asking
        self.asks = subprocess.Popen(['vx', 'machine', 'exec', machine, '--input', '--', 'bash', '-c', script, *words],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def ask(self):
        asked = time.monotonic()
        self.asks.stdin.write('\n')
        said = [int(word) for word in self.asks.stdout.readline().split()]
        if not said:
            raise OSError('the program in the machine has ended')
        self.seen.append((asked, time.monotonic(), said[0]))
        self.silent = said[-1]
        return said[0]

    def run(self):
        try:
            while not self.stop:
                with self.turn:
                    self.ask()
                time.sleep(0.05)
        except (OSError, ValueError):
            pass

    def end(self):
        self.stop = True
        self.asks.terminate()
        self.asks.wait(30)


def inside(machine, script, wait=20):
    return subprocess.run(['vx', 'machine', 'exec', machine, '--', 'bash', '-c', script], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=wait).stdout


def stats(machine):
    """Envoy's own numbers, by the last part of their names."""
    lines = (line.strip().rsplit(': ', 1) for line in inside(machine, STATS).splitlines() if line.startswith(('connection_limit', 'server.')))
    return {name.rsplit('.', 1)[-1]: int(number) for name, number in lines}


def order(machine, word):
    subprocess.run(['vx', 'machine', 'exec', machine, '--', 'bash', '-c', f'echo {word} >/srv/order'], check=True, stdin=subprocess.DEVNULL, timeout=20)


class Try:
    """One machine with its clients."""
    def __init__(self, way, number, folder, watch):
        from envoy_machine import health, make, tool
        self.way, self.folder, self.watch, self.points, self.asking = way, folder, watch, [], []
        self.name = f'hot-{number}'
        self.machine = make(self.name, run='run-hot', words=TIMES.get(way, ()))
        self.tool = lambda *words: tool(self.machine, *words)
        self.health = lambda: health(self.machine)[0]
        try:
            self.clients, self.knock = (self.asks(HOLD, str(HELD)), self.asks(KNOCK))
            if self.clients.ask() != HELD or self.knock.ask() != 1:
                raise RuntimeError('the clients were not let in')
            time.sleep(0.5)
            room = self.room()
            if room != LIMIT - CLIENTS:
                raise RuntimeError(f'{room} more are let in before the bug, and not {LIMIT - CLIENTS}')
            inside(self.machine, 'sync')
            self.healthy = self.capture('healthy')
            self.knock.turn.acquire()
            self.clients.start()
            self.knock.start()
        except BaseException:
            self.end()
            raise

    def asks(self, *what):
        self.asking.append(Asks(self.machine, *what))
        return self.asking[-1]

    def capture(self, name):
        from splinter_mix import capture
        self.points.append(capture(self.machine, f'{self.name}-{name}'))
        return self.points[-1]

    def room(self):
        said = self.tool('room')
        time.sleep(0.5)      # until Envoy has seen that they are gone
        return int(said)

    def living(self):
        """How many of the clients still get an answer through Envoy."""
        with self.clients.turn:
            return self.clients.ask() + (self.tool('held', 'PING') == '+PONG')

    def fault(self):
        """Connections that are not counted must go, one more than are counted. New connections are not tried meanwhile."""
        if self.health() != 'healthy':
            raise RuntimeError('void: the machine is not healthy before the bug')
        self.tool('limit', 'false')
        for _ in range(CLIENTS + 1):
            self.tool('visit')
        time.sleep(0.5)
        self.tool('limit', 'true')
        self.sick = time.monotonic()
        self.knock.turn.release()
        time.sleep(1)
        if self.health() != 'sick' or self.living() != CLIENTS:
            raise RuntimeError('void: the bug did not come, or a client is gone')
        self.before = {'programs': programs(self.machine)[0], 'stats': stats(self.machine)}
        if any(served for asked, _, served in self.knock.seen if asked > self.sick):
            raise RuntimeError('void: the sick machine let somebody in')

    def act(self, way):
        """Gives the order, and what is known of it."""
        if way == 'restart':
            return order(self.machine, 'again')
        if way.startswith('hot'):
            return order(self.machine, 'hot')
        known, done = way == 'heal, known', {}
        certificate, start = os.path.join(self.folder, f'{self.name}.json'), time.monotonic()
        if not known:
            sick = self.capture('sick')
            ended = subprocess.run([sys.executable, os.path.join(ROOT, 'splinter'), 'find', self.healthy, sick, '--health', CHECK, '--case', 'envoy',
                                    '--limit', '5', '--out', certificate], timeout=900).returncode
            done['search_s'] = round(time.monotonic() - start, 1)
            if ended:
                raise RuntimeError('the search found no word')
        start = time.monotonic()
        for asked in (1, 2):      # as in proof/restart.py: a heal that is refused is asked for once more
            ran = subprocess.run([sys.executable, os.path.join(ROOT, 'splinter'), 'heal', self.machine, '--certificate', certificate, '--health', CHECK, '--limit', '5',
                                  '--undo', os.path.join(self.folder, f'{self.name}-{known}-{asked}-undo.json')], stdout=subprocess.PIPE, text=True, timeout=300)
            print(ran.stdout, end='', flush=True)
            if ran.returncode == 0:
                break
        else:
            raise RuntimeError('the heal was refused twice')
        answer = json.loads(ran.stdout[ran.stdout.index('{'):ran.stdout.rindex('}') + 1])
        return {**done, 'heal_command_s': round(time.monotonic() - start, 1), 'heals_asked': asked, 'pause_ms': round(answer['held_us'] / 1000, 2)}

    def admitted(self, start, wait=30):
        """When the first new connection was served that was tried after `start`."""
        until = time.monotonic() + wait
        while time.monotonic() < until:
            for asked, answered, served in list(self.knock.seen):
                if asked >= start and served:
                    return answered
            time.sleep(0.02)

    def look(self):
        """What is so now: clients alive, how many more are let in, and Envoy's processes and numbers."""
        with self.knock.turn:
            return {'living': self.living(), 'room': self.room(), 'programs': programs(self.machine)[0], 'stats': stats(self.machine)}

    def measure(self, way):
        self.fault()
        start = time.monotonic()
        done = self.act(way) or {}
        first = self.admitted(start)
        row = {'way': way, 'cured': first is not None, 'before': self.before, **done}
        if first:
            row.update(admitted_s=round(first - start, 2), since_sick_s=round(first - self.sick, 2), soon=self.look())
            time.sleep(max(0, first + self.watch - time.monotonic()))
        row['late'] = self.look()
        self.clients.turn.acquire()
        self.knock.turn.acquire()
        rounds = [one for one in self.clients.seen if one[1] > start]
        lost = next((asked for asked, _, alive in rounds if alive < HELD), None)
        whole = [start, *(answered for _, answered, alive in rounds if alive == HELD)]
        row.update(ended_after_s=None if lost is None else round(lost - start, 1),
                   longest_wait_ms=round(max(b - a for a, b in zip(whole, whole[1:])) * 1000) if whole[1:] else None,
                   silent=self.clients.silent,
                   refused_later=sum(not served for asked, _, served in self.knock.seen if first and asked > first))
        self.clients.turn.release()      # new connections stay off: the next bug begins without them
        return row

    def end(self):
        from splinter_mix import Failed, end, vx
        for one in self.asking:
            one.end()
        for what in (lambda: end(self.machine), *(lambda point=point: vx('point', 'remove', point) for point in self.points)):
            try:
                what()
            except Failed as failed:
                say(f'cleaning up: {failed}')


def process(row, when):
    """Whether Envoy's process is the one from before, and how many there are."""
    old, now = row['before']['programs']['envoy'], row[when]['programs']['envoy']
    return ('the same' if now == old else 'old and new' if set(old) < set(now) else 'new' if now and not set(old) & set(now) else f'{now}')


def told(row):
    parts = [f'{key} {value}' for key, value in row.items() if key not in ('way', 'before', 'soon', 'late')]
    for when in ('soon', 'late'):
        if when in row:
            one = row[when]
            parts.append(f'{when}: {one["living"]} clients live and {one["room"]} more are let in, process {process(row, when)}, {one["stats"]}')
    return f'{row["way"]}: ' + '. '.join(parts) + f'. Envoy before: {row["before"]["stats"]}'


def one_machine(way, number, folder, watch, rows):
    """A heal is followed by one more in the same machine."""
    one = None
    try:
        say(f'try {number}: {way}')
        one = Try(way, number, folder, watch)
        for what in (way, 'heal, known') if way == 'heal' else (way,):
            row = one.measure(what)
            rows.append(row)
            say(told(row))
            if what.startswith('heal') and not (row['cured'] and row['late']['living'] == CLIENTS and row['late']['room'] == LIMIT - CLIENTS and process(row, 'late') == 'the same'):
                failures.append(f'{what}: not healthy, not the same process, or not with every client')
    except Exception:
        failures.append(f'{way}: not measured')
        say(f'FAIL {way}\n{traceback.format_exc()}')
        if one:
            say('the machine said:', subprocess.run(['vx', 'machine', 'logs', one.machine], capture_output=True, text=True, errors='replace', timeout=20).stdout[-1500:])
    finally:
        if one:
            one.end()


def table(rows):
    lines = ['| Way | Cured | New connection admitted, s | Since sick, s | Search, s | Pause of the machine, ms | Clients alive at the end, of 11 | First one ended after, s | Longest wait, ms | '
             'Connections at once: soon | at the end | Process: soon | at the end | Refused later | Gauge right at the end |', '|' + '---|' * 15]
    for way in WAYS:
        mine = [row for row in rows if row['way'] == way]
        good = [row for row in mine if row['cured']]
        if not mine:
            continue
        def all_of(name, form='{:.1f}', these=good):
            return middle([row.get(name) for row in these], form)
        def both(when):
            return middle([row[when]['living'] + row[when]['room'] for row in good], '{:.0f}')
        lines.append(f'| {way} | {len(good)} of {len(mine)} | {all_of("admitted_s", "{:.2f}")} | {all_of("since_sick_s")} | {all_of("search_s")} | {all_of("pause_ms", "{:.2f}")} | '
                     f'{middle([row["late"]["living"] for row in mine], "{:.0f}")} | {all_of("ended_after_s", these=mine)} | {all_of("longest_wait_ms", "{:.0f}")} | {both("soon")} | {both("late")} | '
                     f'{", ".join(sorted({process(row, "soon") for row in good}))} | {", ".join(sorted({process(row, "late") for row in good}))} | {all_of("refused_later", "{:.0f}")} | '
                     f'{sum(row["late"]["stats"].get("active_connections") == row["late"]["living"] for row in good)} of {len(good)} |')
    return lines


def main():
    options = argparse.ArgumentParser(usage=__doc__.split('usage: ')[1])
    options.add_argument('folder', nargs='?', help='not used: the workflow gives it to every test')
    options.add_argument('--rounds', type=int, default=2)
    options.add_argument('--first', type=int, default=0)
    options.add_argument('--long', action='store_true')
    options.add_argument('--only', choices=ROUND)
    options.add_argument('--out')
    options = options.parse_args()
    if options.long:
        ways = ['hot, defaults']
    elif options.only:
        ways = [options.only] * options.rounds
    else:
        ways = [ROUND[(options.first + turn + place) % len(ROUND)] for turn in range(options.rounds) for place in range(len(ROUND))]
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        for number, way in enumerate(ways):
            one_machine(way, number, folder, 960 if options.long else 40, rows)
    print('\n'.join(['', *table(rows), '']))
    result = {'order': ways, 'rows': rows, 'failed': failures}
    print(json.dumps(result))
    if options.out:
        with open(options.out, 'w') as file:
            json.dump(result, file, indent=1)
    print(f'hot_restart: {failures}' if failures else 'hot_restart: all measured')
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
