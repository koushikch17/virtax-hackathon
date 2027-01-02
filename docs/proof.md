# What is proved, and where

Every result with its run on GitHub, and what was not green in the runs named here. Other red runs, from while we built and tested, are in the [Actions tab](https://github.com/koushikch17/splinter/actions). The short version is in the [README](../README.md).

All of this ran on new GitHub servers, unless it says "our server". Each number has its run. "Real machines" are virtax machines; "processes" are ordinary programs that use virtax's memory as a machine does. A "point" is virtax's snapshot of a machine with its memory.

### All of it at once

One server with virtax's own kernel module and our patched programs, 25 minutes, run [53232329939](https://github.com/koushikch17/splinter/actions/runs/53232329939). The module was taken over and given back three times. Five machines compared their memory, and a sixth ran Envoy and Redis. Meanwhile:

| What we did | What came of it |
|---|---|
| A shared page failed about once a second | 1,088 of 1,088 rebuilt, and right in all five machines |
| The code that answers was changed 54 times, three of them for the takeovers | The machines went on |
| Bad code went in 3 times | Caught 3 of 3 times, old code back |
| Envoy's real bug was set off 6 times | Healed 6 of 6 times |
| Copies started and points were taken | 2,492 of each, and every copy was right |
| The machines looked at their memory | 26,462 looks at 16 MiB, 0 wrong bytes. None ended, and no Linux started again |
| A client of Envoy asked without a pause, on one connection. The client ran inside the machine | 110,904 answers, none missing and none twice. Its longest wait was 161 ms with us and 109 ms on virtax's own code, where it was 235 ms once while the test began. On the slowest server we had it was 551 ms with us and 223 ms on virtax's own code, where it was 264 ms once while the test began ([53235472238](https://github.com/koushikch17/splinter/actions/runs/53235472238)) |

**The same on the finished version, 12 minutes on each of 3 servers**, run [53240735772](https://github.com/koushikch17/splinter/actions/runs/53240735772). Taken over and given back 10 times, with memory put away to the disk in half of them. 1,420 of 1,420 failed pages were rebuilt, 12 of 12 bad versions were caught, 3,633 copies started and were right, and the client got all of its 169,978 answers. The machines looked at their memory 38,238 times and found 0 wrong bytes. No heal was due in these 12 minutes.

**The long test: one hour on 6 servers**, green in the last two runs, [53283679526](https://github.com/koushikch17/splinter/actions/runs/53283679526) and [53292961685](https://github.com/koushikch17/splinter/actions/runs/53292961685), and red in the three before: [53245883018](https://github.com/koushikch17/splinter/actions/runs/53245883018), [53252375767](https://github.com/koushikch17/splinter/actions/runs/53252375767) and [53271405773](https://github.com/koushikch17/splinter/actions/runs/53271405773) (told below, not in the table). Four servers ran virtax as it is released, two ran our patched programs. In each hour the module was taken over and given back 10 times on each server, and memory was put away to the disk in half of them.

| | First hour | Second hour | Fourth hour | **Last hour** |
|---|---|---|---|---|
| Failed pages rebuilt | 15,076 of 15,076 | 15,064 of 15,064 | 15,215 of 15,215 | 15,251 of 15,251 |
| Changes of the code that answers | 796 | 795 | 744 | 747 |
| Bad versions caught, old code back | none came | 119 of 119 | 120 of 120 | 120 of 120 |
| Envoy healed while it ran | none came | 36 of 37. The other was refused, and the machine was left as it was | 40 of 40. 38 at the first try, 2 when asked again after a refusal that wrote nothing | 39 of 39, each at the first try |
| Copies started, each one right | 33,869 | 29,551 | 30,834 | 34,073 |
| Looks of the machines at their 16 MiB | 362,568, 0 wrong bytes | 341,318, 0 wrong bytes | 352,736, 0 wrong bytes | 356,765, 0 wrong bytes |
| Answers to the client, which ran inside the machine | 1,591,273, none missing | 1,467,971, none missing | 1,525,869, none missing | 1,567,156, none missing |
| The client's longest wait: virtax's own code, ours, ours with memory put away | 429, 418 and 424 ms | 282, 254 and 961 ms | 596, 927 and 900 ms | 256, 249 and 1,237 ms |
| How long a heal held the machine, at most | | 11 ms | 25 ms | 17 ms |

The 961 ms came once, on one server, in the second hour, the first time that memory was put away there. The log does not show the cause. On that server our code took 246 ms at most without it, apart from heals, and virtax's own code 183 ms, and 204 ms once while the test began. The test never lets virtax's own code put memory away, so these numbers do not compare the same work. In the fourth hour the 927 and the 900 ms were on one server, where virtax's own code took 164 ms at most. There the 927 ms came without memory put away, so that is not the cause, or not the only one. On two other servers virtax's own code made the client wait longer than ours did.

In the last hour the 1,237 ms came on one of the two servers with heals, and like the 961 ms it came the first time that memory was put away there. On that server our code took 249 ms at most without memory put away, apart from heals, and virtax's own code 224 ms. We do not know the cause.

No machine ended and no Linux started again. Why the first three are red is told under "What was not green" below.

### The longest waits, by phase

The longest time between two answers to the client, in ms, in the two green hours. Each column is one server. "Released" servers ran virtax's programs as they are released, "patched" ones ran ours and had the heals. The 10 ms that the client rests are part of each wait.

| [53283679526](https://github.com/koushikch17/splinter/actions/runs/53283679526) | [Released 1](https://github.com/koushikch17/splinter/actions/runs/53283679526/job/165012067618) | [Released 2](https://github.com/koushikch17/splinter/actions/runs/53283679526/job/165012067601) | [Released 3](https://github.com/koushikch17/splinter/actions/runs/53283679526/job/165012067583) | [Released 4](https://github.com/koushikch17/splinter/actions/runs/53283679526/job/165012067582) | [Patched 1](https://github.com/koushikch17/splinter/actions/runs/53283679526/job/165012067590) | [Patched 2](https://github.com/koushikch17/splinter/actions/runs/53283679526/job/165012067638) |
|---|---|---|---|---|---|---|
| Start, virtax's own code | 31 | 44 | 97 | 75 | 122 | 164 |
| First 6 minutes, virtax's own code | 98 | 150 | 544 | 581 | 38 | 110 |
| Take over, 10 times | 120 | 381 | 293 | 414 | 75 | 104 |
| Our code | 184 | 199 | 382 | 492 | 73 | **927** |
| Our code, memory put away | 164 | 351 | 530 | 484 | 474 | 900 |
| Heal |  |  |  |  | 189 | 336 |
| Give back, 10 times | 120 | 107 | 314 | 305 | 57 | 94 |
| virtax's own code again | 146 | 222 | 246 | 596 | 78 | 152 |

| [53292961685](https://github.com/koushikch17/splinter/actions/runs/53292961685) | [Released 1](https://github.com/koushikch17/splinter/actions/runs/53292961685/job/165041451631) | [Released 2](https://github.com/koushikch17/splinter/actions/runs/53292961685/job/165041451655) | [Released 3](https://github.com/koushikch17/splinter/actions/runs/53292961685/job/165041451615) | [Released 4](https://github.com/koushikch17/splinter/actions/runs/53292961685/job/165041451600) | [Patched 1](https://github.com/koushikch17/splinter/actions/runs/53292961685/job/165041451613) | [Patched 2](https://github.com/koushikch17/splinter/actions/runs/53292961685/job/165041451601) |
|---|---|---|---|---|---|---|
| Start, virtax's own code | 24 | 165 | 27 | 25 | 174 | 156 |
| First 6 minutes, virtax's own code | 45 | 256 | 92 | 48 | 80 | 224 |
| Take over, 10 times | 60 | 175 | 131 | 74 | 132 | 174 |
| Our code | 76 | 138 | 148 | 77 | 164 | 249 |
| Our code, memory put away | 78 | 190 | 154 | 123 | 463 | **1,237** |
| Heal |  |  |  |  | 329 | 160 |
| Give back, 10 times | 62 | 104 | 130 | 56 | 124 | 99 |
| virtax's own code again | 71 | 140 | 161 | 142 | 176 | 178 |

- **These phases do not do the same work.** While virtax's own code answers, the test puts no memory away, changes no code and lets no page fail. Our code also ran about four times as long, and so had more chances for a long wait.
- Leaving out the phases in between, the longest wait was with our code on 7 of the 12 servers and with virtax's own code on 5.
- Where memory was put away, the longest wait came the first time on 5 of 12 servers. Chance alone would give 2 or 3. That is a hint and not a cause, and the 927 ms came before any memory was put away on that server.
- **Not recorded:** how many waits were long, the usual wait, and when exactly the longest one came. We do not know the cause.

### Each part

| What | Result | Look at |
|---|---|---|
| **New code on trial, on the released module** | | |
| Take over and give back, under real machines | 60 of 60 rounds on 3 servers, the same processes each time, 600 of 600 failed pages rebuilt. Also cut off in the middle, killed, and asked twice. Finished version: 20 of 20 rounds on one server, 200 of 200 pages, and another live patch that throws ours out | [53233079689](https://github.com/koushikch17/splinter/actions/runs/53233079689), [53240735772](https://github.com/koushikch17/splinter/actions/runs/53240735772), `module/attach/test_attach.py` |
| The same bad code with the check and without, under five real machines | With it: 29 pages refused, no machine noticed. Without it: 5 of 5 machines found wrong bytes. Three earlier runs: 33, 16 and 924 refused, and 4, 4 and 2 of 5 machines | [53240735772](https://github.com/koushikch17/splinter/actions/runs/53240735772), [53221183615](https://github.com/koushikch17/splinter/actions/runs/53221183615), [53225445561](https://github.com/koushikch17/splinter/actions/runs/53225445561), [53235472238](https://github.com/koushikch17/splinter/actions/runs/53235472238), `proof/controls.py gate` |
| 15 kinds of planted bad code, with processes | 15 of 15 stopped. 14 did harm without the check; the last is a race that no test can order | [53240735772](https://github.com/koushikch17/splinter/actions/runs/53240735772), `proof/faults.py` |
| A module built from other source, or for another build | Refused before anything is changed | [53232329939](https://github.com/koushikch17/splinter/actions/runs/53232329939), `proof/controls.py build` |
| Memory goes to the disk half of the time, and the module is taken over four times | 84 of 84 failed pages rebuilt, 3 of 3 bad versions caught, 0 wrong bytes | [53232329939](https://github.com/koushikch17/splinter/actions/runs/53232329939), `proof/long.py --away both` |
| Pages fail on their way to a disk that takes nothing, and the repair is switched off at that moment | `detach` waited until the disk had them, and nobody read a wrong byte, on 3 servers. Without that wait 230 of 230 looks were wrong | [53244194345](https://github.com/koushikch17/splinter/actions/runs/53244194345), [53244980918](https://github.com/koushikch17/splinter/actions/runs/53244980918), `proof/leaving.py` |
| What it costs | With the repair on, memory faults are answered at 95.3 % and 93.7 % of the speed of virtax's own module, on two servers. The lowest of 16 kinds of fault was 78 % on one and 74 % on the other. With every page looked at, as on trial, it is 67.9 % on both. After giving back it was 98.8 % and 99.8 %: so steady were the servers | [53240742267](https://github.com/koushikch17/splinter/actions/runs/53240742267), `proof/cost.sh` |
| **New code on trial, with our module in the place of virtax's** | | |
| The code is swapped under a machine in use | 6,006 of 6,006 swaps on 6 servers, 0 wrong bytes, the same process | [53197645969](https://github.com/koushikch17/splinter/actions/runs/53197645969), `test_swap.py` |
| A whole update in one command: an exam, then one machine, then all | 36 of 36 servers, also under heavy load | [53204532576](https://github.com/koushikch17/splinter/actions/runs/53204532576), `test_update.py`, `test_hard.py` |
| **Failed memory** | | |
| One shared page fails and cannot be read any more, five real machines | With the repair 5 of 5 go on. Without it 5 of 5 end | [53225445561](https://github.com/koushikch17/splinter/actions/runs/53225445561), `proof/controls.py no-repair` |
| A second page is broken and nobody knows it yet | 120 of 120 times the server went on, and nobody got the lost page. With ordinary reads Linux reports a crash | [53225445561](https://github.com/koushikch17/splinter/actions/runs/53225445561), `proof/reads.py` |
| Pages fail while points are taken, machines start and go, layers merge and memory is put away. Our module in the place of virtax's | 193,201 failures on 9 servers, each rebuilt | [53208684029](https://github.com/koushikch17/splinter/actions/runs/53208684029), `test_moments.py` |
| What it costs | 6.3 % more memory for a full layer. A rebuild took 0.1 to 0.3 ms. Measured with an earlier version of the repair | [53208684029](https://github.com/koushikch17/splinter/actions/runs/53208684029), `demo.py` |
| **A stuck program** | | |
| Envoy issue 50320, a real bug | Found, proved and healed on 10 of 10 servers; 1000 of 1000 heals of running machines; 0 of 1000 other words cured | [53213161486](https://github.com/koushikch17/splinter/actions/runs/53213161486), [`envoy/`](../envoy) |
| virtax issue 3139, a real bug in virtax's own network program | Found, proved and healed on 6 of 6 servers, and on 6 of 6 once more | [53213161204](https://github.com/koushikch17/splinter/actions/runs/53213161204), [53194031556](https://github.com/koushikch17/splinter/actions/runs/53194031556), [`speaker/`](../speaker) |
| nginx's `limit_conn` after a worker died, a third real program | Found, proved and healed on 6 of 6 servers, with a health check that we had to [make stricter](bugs.md#a-third-bug-nginxs-limit_conn-after-a-worker-died) | [53218300841](https://github.com/koushikch17/splinter/actions/runs/53218300841), [53218853549](https://github.com/koushikch17/splinter/actions/runs/53218853549), [`nginx/`](../nginx) |
| Two and three wrong words that only cure together, planted by us | Two words in 6 of 7 runs, three words in 6 of 7 | [53213161198](https://github.com/koushikch17/splinter/actions/runs/53213161198), [53206067648](https://github.com/koushikch17/splinter/actions/runs/53206067648), [how](search.md#words-that-only-cure-together) |
| Twelve other faults, planted in Redis | 10 healed, 1 refused because the proof did not hold, 1 not solved. A green job there only means that the test ran: what came out is in its log. Two of the ten were refused until the search [proved such words together](search.md#words-that-only-cure-together) | [53232659372](https://github.com/koushikch17/splinter/actions/runs/53232659372), one server for each fault, [`faults/`](../faults) |
| The heal cut off at each of its steps, on our server | 860 cuts. 678 left the monitor alive, and none of these left a mix of old and new words. In the other 182 the monitor was killed, and the machine ended with it | records in [`judge/cut/results`](../judge/cut/results) |
| A second program works the results out again from the raw records | It notices 30 kinds of changes in each of two records, and misses 6 known ones | [`judge/`](../judge) |

**What was not green.** Twelve runs named here are not green as a whole. Two are rounds 1 and 4 [below](#proof-on-new-servers), where a search did not end. In [53197645969](https://github.com/koushikch17/splinter/actions/runs/53197645969) 94 of 102 servers passed; what failed was mended and ran again in [53204532576](https://github.com/koushikch17/splinter/actions/runs/53204532576) ([what it was](../module/live/README.md#what-failed-on-the-way)). In [53206067648](https://github.com/koushikch17/splinter/actions/runs/53206067648) two searches did not end in time and were stopped. Six other jobs failed, in `measure/copies.py`, whose numbers we do not use here. In [53235472238](https://github.com/koushikch17/splinter/actions/runs/53235472238) one of nine tests failed: the check did not say that it had skipped pages that had failed. It counts them now.

Of the runs on the finished version:

- [53245883018](https://github.com/koushikch17/splinter/actions/runs/53245883018), the first hour: our own settings were wrong. Bad code was due after five minutes, but each takeover lasted less. So none came, and the test fails when it has caught none. All its other checks passed on all 6 servers.
- [53252375767](https://github.com/koushikch17/splinter/actions/runs/53252375767), the second hour: 5 of 6 servers passed. On the sixth, the 18th heal of Envoy was refused. Splinter heals a fresh copy first, and in that copy the word changed once more before it could be written. So it left the machine alone. The test stopped at the first such thing. We know now what wrote to it: our own test client. It runs in the machine through `vx machine exec`. In the copy that command has lost its other end, and when it ends there before the heal, Envoy counts one connection less. A test of this set the bug off 634 times with such a client: 13 heals were refused, each time because the count was one lower, and each went well when asked again. Without the client it was 0 of 554 ([53271360358](https://github.com/koushikch17/splinter/actions/runs/53271360358), `proof/heals.py`).
- [53271405773](https://github.com/koushikch17/splinter/actions/runs/53271405773), an hour on 6 servers after that: everything went as in the two hours after it, with 120 of 120 bad versions caught and 39 of 39 heals, one of them asked for twice. The client's longest wait was 1010 ms, with our code and memory put away. On that server virtax's own code took 363 ms at most. Then the test's own last step asked for a name that did not exist, so its last checks never ran and it counts for nothing.
- [53240735772](https://github.com/koushikch17/splinter/actions/runs/53240735772): one control shows that reading a broken page in the ordinary way crashes Linux. It did, and the crashed server then never ended its job.
- [53240742267](https://github.com/koushikch17/splinter/actions/runs/53240742267): the test that heals Envoy while the module is attached stopped before it began. It took over with no machine running, and waited for spares that nobody needed. The test starts a machine first now, and passed in [53250362141](https://github.com/koushikch17/splinter/actions/runs/53250362141).
- [53244194345](https://github.com/koushikch17/splinter/actions/runs/53244194345) and [53244980918](https://github.com/koushikch17/splinter/actions/runs/53244980918): in 3 of 6 jobs no page failed at the moment when it was on its way to the disk, so there was nothing to show and the test said so. The other 3 are the servers in the table. The test tries more often now.

The code of our modules is the same in these runs and here. At the end each part ran once more on one commit: 11 of 11 servers in [53250362141](https://github.com/koushikch17/splinter/actions/runs/53250362141), and the tests of the swap on 4 of 4 in [53252343538](https://github.com/koushikch17/splinter/actions/runs/53252343538).

## Proof on new servers

Every round starts new GitHub servers that have never seen the bug. Ten of them each make their own machine, search on their own, try 100 other words and break and heal the running machine 100 times. Twelve more each get one planted fault, and the search is not told which. [Round 7](../proof/results/round-7.md) ([53213161486](https://github.com/koushikch17/splinter/actions/runs/53213161486)):

| | |
|---|---|
| Envoy 50320 found, proved and healed | 10 of 10 servers |
| Live heals, with virtax 0.1.28 | 1000 of 1000, held for 0.6 ms at the median and 1.1 ms at most |
| The client that stayed connected, which ran inside the machine | answered 1000 of 1000 times |
| Other words, each alone in a sick machine | cured 0 of 1000 |
| Planted faults | 8 healed, 3 refused, 1 not solved. With the search as it is now: 10, 1 and 1 ([53232659372](https://github.com/koushikch17/splinter/actions/runs/53232659372)) |

"Refused" means that words were found but the proof did not hold: they cured, but the sick value did not break a healthy machine, or they did not cure every time. Then the running machine is not touched.

Two rounds before gave the same for Envoy and for the eight healed faults: [round 5](../proof/results/round-5.md) ([53083318457](https://github.com/koushikch17/splinter/actions/runs/53083318457)), and round 6 ([53194031629](https://github.com/koushikch17/splinter/actions/runs/53194031629)).

What the rounds before taught us:

- In round 1 ([53070747885](https://github.com/koushikch17/splinter/actions/runs/53070747885)) one of the ten searches never found the word. It tried about 7000 machines in an hour. It had put the group with the cure aside because it stayed sick.
- Round 4 ([53081185862](https://github.com/koushikch17/splinter/actions/runs/53081185862)) lost one the same way, after a change that put more words into the first round.
- So the order of the search was made on these same bugs. Other bugs may take longer.

Known limits:

- A cure that needs words from different groups takes longer to find: every group stays sick alone, and they must be found together. With two or three such words, 2 of 14 runs did not end within 40 minutes.
- A copy whose Linux crashed is started again by virtax and looks healthy. Our first version could count that as a cure. Now a machine that started again is void. We tell it by the address where Linux put its first program.

### Names

When the words are found, `splinter find` asks a copy of the sick machine whose they are ([`mixed/names.py`](../mixed/names.py)). It looks up which program uses that page of memory and what the address is for, and reads the word through the program to make sure. For a variable in the program's file it gives the variable:

Examples, from [53092196023](https://github.com/koushikch17/splinter/actions/runs/53092196023):

| Found in | Name in the certificate |
|---|---|
| too-few-clients | `redis-server (pid 8): server+0x1320` |
| became-a-replica | `redis-server (pid 8): server+0x1240` |
| password-asked | `redis-server (pid 9), memory of its own at 0x7f7b2441b3a0` |
| no-ports-left | `Linux: init_net+0x500` |
| no-open-files-left | `Linux, one of its small objects (slab)` |
| Envoy issue 50320 | `envoy (pid 10), memory of its own at 0x30c8ff8e3720` |

A word that cannot be told keeps an empty name. The names are not part of the proof. `mixed/test_names.py` compares a name with the address that Redis itself tells.

### Machines with more processors

The tests above use machines with one processor. `--cpus` gives them more, for `envoy/test_envoy.py` and `faults/try_fault.py`. On GitHub's servers, which have 4 processors, with fewer copies at once:

| Test | 2 processors | 4 processors |
|---|---|---|
| Envoy 50320, four runs: machines tried by the search | 111 to 150 | 150 to 168 |
| The healthy value cures, the sick value breaks | 8 of 8 and 8 of 8, each time | 8 of 8 and 8 of 8, each time |
| Broken and healed while it runs | 20 of 20, held for 0.7 ms at the median and 1.1 at most | 20 of 20, 0.9 ms and 1.5 ms |
| Other words, each alone in a sick machine | cured 0 of 20 | cured 0 of 20 |
| Redis: too few clients, no memory left, password asked | 3 of 3 found, proved and healed | 3 of 3 |

These are four runs of Envoy ([53091697003](https://github.com/koushikch17/splinter/actions/runs/53091697003), [53099076798](https://github.com/koushikch17/splinter/actions/runs/53099076798), [53194031556](https://github.com/koushikch17/splinter/actions/runs/53194031556), [53213161204](https://github.com/koushikch17/splinter/actions/runs/53213161204)) and one of each fault (the first of these runs), so they show that it works and not how often. The 20 heals and the 20 other words are from the first run. Envoy itself ran with one worker thread.
