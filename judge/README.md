# For a judge: check it without a server

Three parts, all new: nothing here was in Splinter before 1 January 2027.

| Part | Folder | In one sentence |
|---|---|---|
| 1 | [`cut/`](cut) | The heal of a running machine is broken off at every step, by killing each program that takes part |
| 2 | [`recount/`](recount) | A second program, in Rust, works every result out again from the raw record, and asks the healed machine a question the search never saw |
| 3 | [`page/`](page) | A page on which you look for the wrong word yourself, in recorded copies of the real machines |

Open [`page/index.html`](page/index.html) in a browser. It needs no server and loads nothing from the internet.

## Part 1: cut the heal off at every step

A heal writes up to 64 words. The danger is a heal that is cut off: some words new, some old. So we cut it off on purpose.

### The steps, from the code

One `vx machine heal` of 64 words has 138 steps:

| Steps | Where | What |
|---|---|---|
| 1 | vx (`cli/src/heal.rs`) | The undo file is made and is on the disk. Nothing is sent yet |
| 2 | control node (`control/bin/src/reach.rs`) | It has the order |
| 3 | worker (`worker/bin/src/reach.rs`) | It has the order |
| 4 | monitor (`worker/vmm/src/orders/heal.rs`) | It has the order. The machine still runs |
| 5 | monitor | The machine is held still. Nothing is read yet |
| 6 to 69 | monitor (`worker/vmm/src/vm/heal.rs`) | Word 1, 2, ... 64 is compared |
| 70 to 133 | monitor | Word 1, 2, ... 64 is written |
| 134 | monitor | All are written. The machine is still held |
| 135 | monitor | The machine runs again. Nobody is told yet |
| 136 to 138 | worker, control node, vx | Each has the answer and has not passed it on |

Around it, `heal/safe_heal.py` practises on a copy first. It does all its work by calling `vx`: 44 calls when everything goes well (41 before the fixes below). Each call is a step.

### How a step is hit exactly

- virtax is not changed. The programs are the same builds that all our tests use.
- `cut/hold.py` runs inside gdb. It stops a program when it enters one function, or when the monitor touches one word of the machine's memory: the processor itself watches that address. So "33 of 64 written" is exactly that, and the memory is read at that moment to make sure.
- While that program stands still, another one is killed with `kill -9`, or the same one. Then the rest goes on.
- For `safe_heal`, `cut/between/vx` stands before the real `vx`, counts the calls, and kills at the one it was told.

### What is asked after each cut

Is the memory all old or all new? It is read past the monitor, and by a program in the machine. Does the machine run, with the connection that was open all along, the 20 values stored after the healthy point, and every program? Did a program in the machine, which reads the words every 2 ms, ever see a mix? Is the heal done when it is asked again? Is anything left?

### Result

```bash
python3 judge/cut/sum.py      # counts again from the records in cut/results, and fails when a cut went wrong
```

| Killed | Steps | Reached | Memory all old | All new | Mixed | Machine has all it had | Asked again: done | Something left |
|---|---|---|---|---|---|---|---|---|
| chain: control | 44 | 44 | 2 | 42 | 0 | 44 | 44 | 0 |
| chain: monitor | 44 | 44 | the machine ended with its monitor in 44 of 44 | | | | | 0 |
| chain: safe_heal | 44 | 44 | 31 | 13 | 0 | 44 | 44 | 0 |
| chain: splinter | 44 | 44 | 0 | 44 | 0 | 44 | 44 | 0 |
| chain: vx-after | 44 | 44 | 31 | 13 | 0 | 44 | 44 | 0 |
| chain: vx-before | 44 | 44 | 32 | 12 | 0 | 44 | 44 | 0 |
| chain: worker | 44 | 44 | 24 | 20 | 0 | 44 | 44 | 0 |
| order: control | 138 | 138 | 2 | 136 | 0 | 138 | 138 | 0 |
| order: monitor | 138 | 138 | the machine ended with its monitor in 138 of 138 | | | | | 0 |
| order: vx | 138 | 138 | 3 | 135 | 0 | 138 | 138 | 0 |
| order: worker | 138 | 138 | 3 | 135 | 0 | 138 | 138 | 0 |

860 cuts: 678 of them with the monitor alive, and none of these left a mix. "order" is the heal itself, "chain" is the whole way with the practice copy; "vx-before" is `vx` killed before it asked, "vx-after" before it could tell.

Until 2 January 2027 `sum.py` only looked at the files it found, so it also passed on an empty folder or with cases missing. Now every one of the 860 cases in [`expected.json`](cut/expected.json) must be there exactly once, and [`test_sum.py`](cut/test_sum.py) damages a copy of the records in 19 ways that must all be noticed; it does not show that the records themselves are true.

- **The monitor is the limit.** It is the program that runs the machine. Killed at any step, its machine ends with it, and what was only in memory is gone. That is how virtax works. The heal does not make it worse and cannot prevent it.
- **Killed `splinter` changes nothing**, because `safe_heal` is a program of its own and goes on to the end. That is why all of those are new.
- **Would the test notice a bad heal?** We made two that are wrong on purpose ([`broken.json`](cut/results/broken.json)): one order for each word, and writing from outside without pause and compare. Cut off after 1, 32 and 63 words, both left a mix, and the test said so each time. The program in the machine saw the mix even when they were not cut off. The one without compare also lost a value that the machine had just written itself.

### What it found in our own work

The memory was never mixed. But `safe_heal` itself had faults, which its own test had not shown. All are fixed. The runs before are in [`cut/results/before-the-fix`](cut/results/before-the-fix).

| Fault | How often | Now |
|---|---|---|
| Killed outright, it left its practice copy running, with a disk and a point, for ever | 22 of 41 steps | The next run removes them |
| Cut off after the heal was done, it refused to be asked again, because its undo file was there | 13 of 41 steps | It says that the heal is done |
| Cut off after the undo file was made and before the heal was done, it refused as well, and the machine stayed sick | 3 of 41 steps with the worker killed | It sees that the words are the old ones, puts the undo file aside and heals |
| When one look at the healed machine gave no answer, it took a good heal back. The machine was sick again, but whole | 8 of 41 steps with `vx` killed before it told, 1 of 41 with the control node killed | It looks up to 4 times first |
| A machine that had stopped was reported as "a word changed" | when the monitor was killed just before the heal | It says what virtax said |

One fault is in our own change to virtax, and is **not** fixed, because this work left `virtax/` alone. `vx machine heal AT:VALUE:VALUE`, an order that would change nothing, answers "already there" also when the machine holds another value ([`already.json`](cut/results/already.json)). Nothing is written, so no memory is harmed, and `safe_heal` never sends such an order. The fix would be in `virtax/patches/0004`: say "already" only when the word is not among those that differ.

### Limits

- One server, one processor in the machine, and one bug (Envoy 50320) with 63 words of our own beside it, because no real cure we know has more than a few words.
- The program in the machine reads our 63 words, not Envoy's own one. That one is read from outside.
- Only whole programs are killed. Power cuts, a full disk or a broken network are not tried.
- Reading from outside, we see the words before virtax does. gdb makes the machine stand still for longer than a real heal does.
- For `vx` in the long way, two places for each call are tried: before it asked, and after its work was done but before it told so. The steps in between are only tried for the heal itself.
- `safe_heal` knows a dead run by its process number. On a server where that number is used again by another program, what was left stays.

## Part 2: a second program that checks

[`recount.rs`](recount/recount.rs) is written in Rust, shares no code with Splinter, and needs no library:

```bash
rustc -O -o /tmp/recount judge/recount/recount.rs
/tmp/recount judge/records/envoy            # needs xz, which Ubuntu has
/tmp/recount judge/records/speaker
```

It reads the raw record: every word that differs with both values, and every copy of the machine that was started, with what was put in and what came out. It believes none of the sums. Among others it checks:

- that the named words differ and have the values that are claimed;
- that every copy is there, by its number, and that none is counted whose Linux had started again;
- the cures, the reverse and the other words, from what was put into each copy and not from its label;
- that no smaller part of the cure cured, and that no copy without the whole cure became healthy;
- or, when the record says that each named word cures alone: that each did so every time, that no smaller part of them broke a healthy machine, and that no copy without any of them became healthy. So a record in which a false cure was found beside them does not pass;
- that the running machine got the proven values, and kept its programs, its connection and its data.

Then it says what it cannot know.

### The second question

A cure is only as good as the health check, so on a server the checker makes the cure again and asks something else:

```bash
sudo env PATH="$PATH" VIRTAX_API="$VIRTAX_API" VIRTAX_API_KEY="$VIRTAX_API_KEY" /tmp/recount FOLDER again envoy HEALTHY-POINT SICK-POINT again.json
```

It uses virtax's own `vx` and none of our Python, and writes the words with `vx machine heal`, not by the patch the search uses.

| | The search asked | The checker asks |
|---|---|---|
| Envoy 50320 | Do three new connections get an answer? | Does the limit still hold? Exactly 50 may be in, the next is refused, a place that becomes free is used once. Five values made up at that moment go in and come out |
| virtax 3139 | Is one new route installed? | Three routes made up at that moment are installed, one that is taken back goes, and when the cable is pulled none stays |

In the two records ([Envoy](records/envoy/again.json), [virtax 3139](records/speaker/again.json)) all 42 copies answered as they should:

| Copies | Envoy: first check | second | virtax 3139: first check | second |
|---|---|---|---|---|
| Healthy machine as it is, 2 | good | good | good | good |
| Sick machine as it is, 2 | bad | bad | bad | bad |
| Sick machine, healed, 8 | good | good | good | good |
| Healthy machine with the sick values, 8 | bad | bad | bad | bad |
| Sick machine with a wrong cure, 2 | **good** | **bad**: 51 of 50 get in | not tried | not tried |

The last row is a wrong cure: a count of 0 instead of 1. The first check takes it for a good one. The second sees that one connection too many gets in.

### Is the checker itself any good?

```bash
python3 judge/recount/test_recount.py /tmp/recount judge/records/*/
```

It changes a real record in 30 ways, such as a value, a count, a failed copy left out with the sums made to fit, or a swapped verdict. All 30 must be noticed, and 9 changes of a made-up record of two words that each cure alone. Six changes are known **not** to be noticed, and the test lists them: the value of a word that is not named, a group that stayed sick made smaller, a sick and a void copy swapped, the very first copy left out with the sums made to fit, the name of the word, and the time a copy took. Above all, somebody who writes a whole record that fits together would pass. Only the second question, on a server of your own, answers that.

### Your own record

`splinter find HEALTHY SICK --health CHECK.py --record FOLDER` keeps it. [`records/record.py`](records/record.py) made the two that are here. Besides what the search did, it started many copies more, so that somebody can search by hand: every block of 8 pages, blocks of 16, 32 and more, every page alone, and every word of the page with the cure.

## Part 3: the page

[`page/index.html`](page/index.html):

1. Look for the wrong word yourself, among all that differ. Choose a part of the memory and start a copy with it. Each answer is from a real copy. Where none was started, it says "not tried".
2. The word, its two values, and the proof in both directions.
3. Cut the heal off: choose the program and the step, and see the 64 words at that moment and after it.
4. Try to fool the checker. It is the same Rust program, built for the browser. That build is from before the rules for words that each cure alone.
5. The raw records.

`python3 judge/page/build.py` makes `page/made` from the records, so no result on the page is typed by hand. The workflow [`judge.yml`](../.github/workflows/judge.yml) builds `recount.wasm`.

The two records: in Envoy's run, 164844 words differ and the search and proof took 126 copies; 1580 more were asked for the page. In the run of virtax 3139, 211272 words differ and it took 1475 copies, a slow search; 2309 more were asked.

Limits: the page is a recording of one run for each bug. In the record of virtax 3139 no block of 8 pages cures, because other words in that block kill the copy. Page 1330 alone does, and the word alone. And one block without the word (number 26) made a healthy copy sick as well: sick values can do harm in more than one way, so only a cure tells which word it is. Words that look like an address are left out of what you can choose, as in the first round of the search, because most machines die of them. The checker on the page does not get the copies that were asked besides (`more.jsonl`), to keep the page small; run it yourself to have them checked too.
