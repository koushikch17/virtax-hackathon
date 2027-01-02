# Splinter

**Splinter repairs a virtax server while its machines keep running.**

[virtax](https://github.com/boxd-sh/virtax) runs virtual machines on Linux servers. Its kernel module, `virtax_host`, cannot be unloaded while machines use it. Splinter replaces its code under them and does not trust the new code: it compares pages that the new code gives to a machine. When one is wrong, the old code comes back by itself.

![The same bad kernel code twice: without the check 3 of 5 machines get wrong bytes, with it 0 of 5. Then the same failed page twice: without the repair 5 of 5 machines end, with it 5 of 5 go on](docs/media/without-and-with.gif)

*One run on real virtax machines ([53250362141](https://github.com/koushikch17/splinter/actions/runs/53250362141)). The same bad code gave wrong bytes to 3 of 5 machines without the check, and to 0 of 5 with it. We planted the bad code and simulated the failed page.*

Team V's entry for the virtax holiday hackathon. [See the method in your browser](#in-your-browser) · [Run it on virtax](#on-virtax) · [Results](#results) · [How it works](#how-it-works) · [Limits](#limits) · [What is new](#what-is-new)

| | What goes wrong | What Splinter does | Works on |
|---|---|---|---|
| **1. The main part** | New code for the kernel module is wrong | Lets it answer on trial, and goes back when a page is wrong | virtax 0.1.30 as released |
| **2.** | A memory page that many machines share fails | Rebuilds it under the machines | virtax 0.1.30 as released |
| **3.** | A program is stuck because a few bytes in memory are wrong | Finds them and corrects them in the running machine | virtax with our four patches |

One command adds parts 1 and 2 under running machines, and another takes them off:

```console
$ sudo ./splinter attach
checking    the running virtax_host was built from the source we know      yes
checking    pages that failed before we came                               none
taking over the ways into the module                                       done
trial       our code answers, and its pages are compared                   kept
            801 pages compared, none was wrong
repair      spare pages for shared memory                                  on
            1 shared layer, 31010 pages protected
machines    7 before, 7 now, the same processes
```

*Run [53302603512](https://github.com/koushikch17/splinter/actions/runs/53302603512), with the commands [below](#on-virtax). Five of the seven are the test's own machines; virtax keeps the other two ready for new ones. A layer is a set of pages that machines share.*

## Results

All on real virtax machines, on new GitHub servers. To read the logs behind the links, sign in to GitHub.

| Test | Without Splinter | With it | Run |
|---|---|---|---|
| Planted bad code in the module, five machines | 3 of 5 get wrong bytes | **0 of 5.** 20 wrong pages refused | [53250362141](https://github.com/koushikch17/splinter/actions/runs/53250362141) |
| A shared page fails (simulated), five machines | 5 of 5 end | **5 of 5 go on** | [53250362141](https://github.com/koushikch17/splinter/actions/runs/53250362141) |
| Envoy, a network proxy, lets nobody in: a real bug | Stuck until a restart. An ordinary one drops its clients. Envoy's own hot restart works too, and is [much faster than our heal](docs/results/hot-restart.md) | **Healed on 10 of 10 servers.** Then 1000 of 1000 heals of running machines, each held for 1.1 ms at most | [53213161486](https://github.com/koushikch17/splinter/actions/runs/53213161486) |

The 3 of 5 varies. In other tests with the same kind of bad code it was [2 of 5](https://github.com/koushikch17/splinter/actions/runs/53235472238) to [5 of 5](https://github.com/koushikch17/splinter/actions/runs/53240742267). With the check it was 0 of 5 each time. The Envoy row was made with virtax 0.1.28, before the kernel module was part of this code.

**One hour on 6 servers, green on all six** ([53292961685](https://github.com/koushikch17/splinter/actions/runs/53292961685)), while machines worked, copies started, pages failed and the code changed. It ran on commit [`1615a74`](https://github.com/koushikch17/splinter/commit/1615a74). Since then the kernel code is the same. What came after: a check of stored records, a test of Envoy's hot restart, for which the script that makes our Envoy test machine got two options, and texts:

- 15,251 of 15,251 failed pages were rebuilt. The released module was taken over and given back 60 of 60 times.
- Machines compared their memory 356,765 times and found 0 wrong bytes.
- 120 of 120 bad versions were caught, and the old code came back by itself.
- On the two servers with our patches, Envoy's bug was set off 39 times and healed 39 times, each at the first try. A heal held the machine for 17 ms at most.
- Envoy's clients, one on each server and inside the machine that runs Envoy, got 1,567,156 answers, and none was missing.

**The hour before it was green too** ([53283679526](https://github.com/koushikch17/splinter/actions/runs/53283679526)): 40 of 40 heals, 2 of them only when asked again. Both times Splinter had refused and written nothing, as the word (8 bytes of memory) had changed in the copy it practises on ([why](docs/proof.md)).

**The three hours before those are red on GitHub.** In none of them did a machine find a wrong byte. In [53245883018](https://github.com/koushikch17/splinter/actions/runs/53245883018) our settings let no bad code in, and the test fails when it catches none. In [53252375767](https://github.com/koushikch17/splinter/actions/runs/53252375767) a refused heal ended the test on one server a few minutes early. Since then the test asks again, three times at most, and counts it. In [53271405773](https://github.com/koushikch17/splinter/actions/runs/53271405773) the test's own last step had a mistake. [Every number, and what was red in these runs](docs/proof.md).

**More tests, each with what went badly** ([all of them](docs/results/README.md)):

| Question | Answer |
|---|---|
| Does the search work in a program it never saw? | **3 of 7** random faults in memcached were healed, **4 were not solved**. The rules were fixed before the run ([more](docs/results/blind.md)) |
| Does a client outside the machine keep its connection? | Yes, through 54 heals on 9 servers: 784,158 answers, none missing. The client ran on the same server ([more](docs/results/outside.md)) |
| Does it work in larger machines? | Healed in 7 of 8 tries, up to 2 GB in 1 to 2 minutes of search. 4 GB took 14 minutes, and worked in one try of two ([more](docs/results/large.md)) |
| Does a longer trial catch rarer bad code? | Code planted to be wrong once in a million pages was caught 5 of 5 times by `attach --watch`, after 27 to 517 seconds. The plain ten seconds caught it once in ten ([more](docs/results/watch.md)) |

**What it costs**

- **Speed:** with the repair on, memory faults (a machine asks for a page) are answered at 95.3 % and 93.7 % of the speed of virtax's own module, on [two servers](https://github.com/koushikch17/splinter/actions/runs/53240742267). The slowest of 16 kinds was at 74 %. With every page looked at, as on trial, it is 68 %.
- **Memory:** 6.3 % more for a full shared layer, [measured](https://github.com/koushikch17/splinter/actions/runs/53208684029) with an earlier version of the repair.
- **Waiting:** in these two green hours, on 12 servers, the longest wait of a client of Envoy was 1,237 ms with our code, while memory was put away to the disk, and 596 ms with virtax's own code, on different servers. The two cannot be compared directly: while virtax's own code answers, the test puts no memory away, changes no code and lets no page fail. We do not know the cause of the long waits. [The longest waits, by phase](docs/proof.md#the-longest-waits-by-phase).

## Run it

### In your browser

- **[Watch the recorded run](https://koushikch17.github.io/splinter/try/)** of the real Envoy on virtax.
- **[Break a small Linux yourself](https://koushikch17.github.io/splinter/try/live.html)**, then watch the wrong word being found and corrected. Use a computer with about 1 GB of free memory.

The live page is **not virtax and not Envoy**. A real Linux runs in your tab, in [v86](https://github.com/copy/v86), an emulator of a whole PC. In it, our small Lua server makes the same counting mistake as Envoy issue 50320. A short JavaScript version of our search looks for the wrong word, and is not told what broke.

It shows only the method of part 3. Parts 1 and 2 need a virtax server.

### On virtax

**Without a server:** fork this repository, open Actions, choose `try` and press "Run workflow". A new GitHub server then shows parts 1 and 2, with Splinter and without.

**On your own server, use one you can throw away:** our code runs in its kernel, and a fault there can crash it. It needs Ubuntu 26.04 on x86-64, `/dev/kvm`, 16 GB of memory, 60 GB of free disk, passwordless sudo, and Secure Boot off. Run the demo with no other machine on the server: it **ends its own five**.

**With one command:**

```bash
git clone https://github.com/koushikch17/splinter && cd splinter && sudo setup/try.sh
```

It installs virtax and runs the demo in 3 to 4 minutes. `sudo setup/try.sh --remove` takes all of it out again, but for Ubuntu's own packages ([what it does](docs/results/start.md)).

**Or step by step,** on another new server, in about five minutes:

```bash
git clone https://github.com/koushikch17/splinter && cd splinter
module/attach/stock.sh          # installs virtax 0.1.30 as released. For a new server only
. ~/splinter.env
proof/run.sh demo/attach.py     # both scenes of the picture. ENDS its own five machines
```

Then on running machines. The first three lines start five that compare their memory all the time, as the demo has ended its own:

```bash
mkdir ~/five
proof/run.sh proof/readme.py machines ~/five </dev/null &
until [ -e ~/five/ready ]; do sleep 1; done
sudo ./splinter attach          # 10 to 25 seconds, and longer the first time, when it builds our module
sudo ./splinter status          # what is protected, and what was rebuilt
sudo ./splinter detach          # gives the module back to virtax's own code. About 5 seconds
touch ~/five/end; wait          # ends the five, and says whether one was harmed
```

With no machine running, attach works too, and says that nothing was compared.

Attach refuses, and changes nothing, when it does not know the module that runs. `attach --watch 30` keeps new code on trial for 30 minutes more, and repairs pages only after that.

**Part 3, the stuck program**, needs another new server, because `install.sh` **ends every machine on it**:

```bash
git clone https://github.com/koushikch17/splinter && cd splinter
setup/build.sh                  # builds virtax with our patches: 15 minutes on 4 processors
setup/install.sh                # installs it as system services. ENDS every machine on this server
. ~/splinter.env
proof/run.sh splinter demo      # the Envoy bug, found, proved and healed. Mostly 1 to 3 minutes, sometimes 6
```

These commands ran word for word on new GitHub servers, taken from this page ([run](https://github.com/koushikch17/splinter/actions/runs/53302603512)).

For your own machine, use `splinter find` and `splinter heal`: [`splinter`](splinter) shows how.

## How it works

### 1. New code is not trusted

```mermaid
flowchart LR
  M["Running machines"] -->|"touch a page"| V["virtax_host,<br/>as released"]
  V -->|"Linux live patch:<br/>17 ways in"| S["Splinter's fixed part"]
  S --> O["Old code:<br/>virtax's own"]
  S --> N["New code,<br/>on trial"]
  N -->|"a page for the machine"| G{"The page that<br/>must be there?"}
  G -->|yes| M
  G -->|"no: refuse it,<br/>old code answers again"| O
  O --> M
```

- **Attach knows what it takes over.** It builds virtax's module from source, and goes on only when the build ID matches the running module.
- **Nothing is copied.** Old and new code share virtax's own records and locks, so going back only means that the next call goes to the old code.
- **The check is separate code.** It works out from virtax's records which page is right. This fixed part is itself trusted.
- **What the new code is.** During attach it is our own build of virtax's source. After that, [other code can go on trial](module/live/README.md).

A plain Linux live patch does not judge the new code and does not go back by itself. [More](module/attach/README.md).

### 2. A failed page is rebuilt

Every 16 shared pages have one spare, and each page has a checksum. A failed page is rebuilt from the others, and used only when its checksum matches. Otherwise a machine that asks for it ends, and the others go on. [More](module/repair/README.md).

### 3. A stuck program is healed

[![A recorded run: Envoy is stuck, Splinter tries copies, finds one wrong word and puts it right](docs/media/recorded-run.gif)](https://koushikch17.github.io/splinter/try/)

*A recorded run with the real Envoy on virtax, sped up.*

Splinter gets two snapshots of one machine, healthy and sick, and a health check. It is not told what the bug is.

1. **Search:** copies of the sick machine get smaller and smaller pieces of healthy memory, until a few bytes are left.
2. **Proof:** the healthy value must cure sick copies, and the sick value must break healthy ones.
3. **Heal:** it practises on a fresh copy. Then it pauses the running machine and writes all the bytes or none.

**An example, from our own server with an earlier order of the search:** Envoy's count of connections fell below zero, and then it let nobody in. 169,157 words differed between the two snapshots. After 361 copies Splinter had one word, `ffffffffffffffff` where the healthy machine has `1`. The healthy value cured 8 of 8 sick copies, and the sick value broke 8 of 8 healthy ones. With the order it has now, ten GitHub servers needed [94 to 146 copies](https://github.com/koushikch17/splinter/actions/runs/53213161486).

It healed three bugs that were already known, each with one word of 8 bytes: [Envoy issue 50320](docs/bugs.md#a-real-bug-envoy-issue-50320), [virtax issue 3139](docs/bugs.md#a-second-bug-virtax-issue-3139) in the released 0.1.28, and [nginx's `limit_conn`](docs/bugs.md#a-third-bug-nginxs-limit_conn-after-a-worker-died). This repairs the machine's state, not the bug that caused it. [How the search works](docs/search.md).

**Why not just restart?** If you can afford to lose the program's open connections and what it holds in memory, restart it: that is simpler and much faster. Envoy is back in less than a second, and the values in Redis beside it stay. What a restart of Envoy lost in our tests is its clients' connections.

**Envoy's own hot restart** works on this bug too, and is much faster than our heal: it let new clients in after 0.2 to 0.3 seconds, 17 of 17 times, and needs no search. Where Envoy was started for it, take it first. It keeps the old clients only until the old process ends, after 15 minutes by default, and until then more connections can be open than the limit allows (61 instead of 50). The heals took 37 to 64 seconds with the search. They kept all clients, in the same process, and the limit held, 16 of 16 times ([measured](docs/results/hot-restart.md), [run](https://github.com/koushikch17/splinter/actions/runs/53302218024)).

In our test a client that ran inside the machine stayed connected through the heal. Going back to the healthy snapshot is fast too, but loses all that came after it. With Splinter, the machine stays stuck until the search ends:

| What is wrong | How long it took |
|---|---|
| Envoy's bug | 45 to 58 seconds on eight servers, 6 minutes on one ([1](https://github.com/koushikch17/splinter/actions/runs/53274648403), [2](https://github.com/koushikch17/splinter/actions/runs/53276301380), [3](https://github.com/koushikch17/splinter/actions/runs/53280078741)). Run 1 is red, because its test could not measure a restart of the whole machine |
| virtax's bug, with the search as it is now | 4 to 9 minutes, in 12 of 12 runs. Before its last change, 35 minutes at most |
| Two or three wrong words, planted | 6 to 20 minutes. 2 of 14 runs were not done after 40 |

## What it does with virtax

- **The kernel module:** takes over `virtax_host` under its machines, compares pages on trial, rebuilds shared pages, and gives it back.
- **Snapshots and copies:** an easy search starts about a hundred copies of one machine, a slow one more than a thousand, each with other memory.
- **The monitor, the worker, the control node and `vx`:** a new order, `vx machine heal`, goes through all four. It compares up to 64 words in the paused machine, and writes all or none.
- **The fabric speaker:** a real bug of virtax itself, found and healed.

## What was hard

- **Changing code that cannot be unloaded.** Every memory fault of every machine goes through it. Linux moves the tasks over one by one, so old and new code must be right together.
- **Judging a page without trusting who gives it.** While virtax takes a snapshot or merges layers, two answers can be right at the same moment. The check has to know both.
- **Reading memory that may be broken.** An ordinary read of a broken page crashes Linux. The repair and the check read in a way that survives it.
- **Finding one word in 169,157.** Most copies with mixed memory die of old addresses, and another wrong word can hide the cure.

## Limits

The main ones. [All of them](docs/limits.md).

- **Hardware:** nothing ran on bare metal, and no memory chip was broken. Our servers were virtual machines, and the failures are simulated.
- **Platform:** x86-64, one server. Attach works with virtax 0.1.30 on Ubuntu 26.04, with Secure Boot off.
- **The check does not see everything that bad code can do.** When a machine writes to a page that it already owns, there is nothing to compare with. Code that was wrong once in 100,000 faults was kept 6 of 12 times.
- **New code that hangs or crashes** takes the machine that met it. If it crashes while it holds the module's big lock, every machine on the server stops. Any crash in the kernel can harm Linux itself.
- **Going back** to the old code happens by itself during the trial, which lasts about ten seconds or as long as `--watch` says, and not later. What bad code wrote elsewhere stays.
- **The repair** covers only memory that machines share, not what one machine wrote for itself.
- **Attach** lasts until `detach` or until the server starts again. It does not bring a server to another virtax release for good.
- **A stuck program** needs a healthy snapshot, our patches and a good health check. Of twelve planted faults in Redis ten were healed, one was refused and one was not solved ([53232659372](https://github.com/koushikch17/splinter/actions/runs/53232659372); in an earlier run, 53213161486, it was eight). Of seven random ones in memcached three were healed and four were not solved.
- **A heal that does not help** is taken back, but only if its words still hold what we wrote. If one has changed since, nothing is taken back, and Splinter says so and keeps the undo file. What the program did in between is never undone.

## What is new

**Everything in this repository was made during the hackathon** (21 December 2026 to 2 January 2027). Its first commit is from 30 December 2026. It builds on virtax at the commit in [`virtax/COMMIT`](virtax/COMMIT).

- **Ours:** the kernel code in [`module/`](module) (`attach` takes the released module over, `live` swaps and checks its code, `repair` rebuilds pages, and `first` holds the first small tests, which later ones still use), four patches in [`virtax/patches`](virtax/patches), the search, the tests and the browser page.
- **Not ours:** virtax itself, with its snapshots and copies. Envoy, Redis, nginx and FRR. Linux's live patching. The ideas of delta debugging and RAID. The [report of issue 3139](docs/bugs.md#a-second-bug-virtax-issue-3139).
- **Done before in other systems:** [Plugsched](https://github.com/aliyun/plugsched) took over the scheduler of a running Linux. [Vmem](https://arxiv.org/abs/2511.09961) and [Taiji](https://arxiv.org/abs/2511.09936) replace a module that looks after the memory of machines. We took no code from them.

**To check our numbers:** the tests are in [`proof/`](proof), and a second program in [`judge/`](judge) works results out again from raw records.

## Licenses

- Our own programs and tests: [MIT](LICENSE), Copyright (c) 2026 Team V.
- `module/`: [GPL-2.0-only](module/LICENSE), as virtax's kernel module.
- [`virtax/patches/`](virtax/patches/LICENSE): virtax's own licenses. [Apache-2.0](virtax/patches/LICENSES/Apache-2.0.txt) for the `vx` command and the API, and [PolyForm Noncommercial 1.0.0](virtax/patches/LICENSES/PolyForm-Noncommercial-1.0.0.md) with the [Virtax Small Company Exception](virtax/patches/LICENSES/LicenseRef-Virtax-Small-Company-Exception.md) for the rest. Required Notice: Copyright (c) 2026 Azin Tech Operating Company B.V.
- `try/v86` and `try/linux` on the [`try-it`](https://github.com/koushikch17/splinter/tree/try-it) branch: not ours, see [`try/SOURCES.txt`](https://github.com/koushikch17/splinter/blob/try-it/try/SOURCES.txt).
