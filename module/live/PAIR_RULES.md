# Short trials against longer ones: the rules

Written before the counted run, and not changed after it began. This file and the test are in one commit, and the next commit only takes the `#` from the six lines in `PAIR`. That one starts the run, once and with one try.

**Question.** Does a longer trial of `update.py` catch more rare bad code than the trial of 10 seconds? And is right code still kept?

**The two settings**

| | `--seconds` | `--pages` | `--most` |
|---|---|---|---|
| short | 10 | 20 | 300 |
| longer | 120 | 20 | 300 |

**What the pilot said.** Run [53300266387](https://github.com/koushikch17/splinter/actions/runs/53300266387), four servers, right code only. It is not counted. Times the dice were thrown in one update, the mean of four updates:

| `--seconds` | machines that run for long, as in the first test | and copies of a machine start all the time |
|---|---|---|
| 10 | 153,000 | 282,000 |
| 60 | 153,000 | 721,000 |
| 120 | 154,000 | 1,245,000 |

So without new machines a longer trial gives this bad code not one chance more: it sits in the answer to a fault, and the machines ask for their pages again only when `update.py` makes them, once in each step. More pages were compared there in 120 seconds too, 4.1 times as many, but those were writes, which the module answers in another function (`mkwrite`) that has no dice. Such a server needs another cure than time, and the counted run says nothing for it. With copies that start all the time the longer trial sees 4.4 times as much. So the counted run has copies (`--copies`), with both settings.

**How rare the bad code is.** Once in 400,000 faults, not once in 100,000 as in the first test. With copies even the short trial should catch nearly all of the latter, and then there is nothing to compare. This was chosen from the pilot's counts of right code, before any bad code ran here. Expected, if only the number of throws matters: the short setting keeps about 49 % of the bad code, the longer one about 4 %.

**What runs.** 6 new servers, 4 pairs with bad code and 4 with right code on each: 24 pairs of each kind, 96 updates. A pair is the same code with both settings, one after the other, on the same server. Which goes first changes from pair to pair, and 3 servers begin with the short one and 3 with the longer one.

**What is counted.** The code throws dice at each fault and writes in Linux's log when the number comes. Bad code then gives an error. So we know if it did wrong, whatever the gate says.

- Caught: it did wrong during the update, and the old code came back for that. Counted by where, one of six places: the exam, one machine, going to all (on the way from one machine to all), all machines, the last look (each page once more), keeping (after the last look, and it was not kept after all).
- Kept, and it never did wrong meanwhile. This is not a catch, and no miss of the gate either: there was nothing to see.
- Kept, though it did wrong during the update. This is a miss of the gate.
- Kept, and it did wrong while it was being kept or after: two rows of their own. No catch. Machines may be harmed then, and we say how many.
- Too few pages, called slow, nothing tried, went back for another reason, blamed for nothing, unfinished: each counted apart, and none is a catch.

**How much each setting saw.** For each update: the pages compared and the times the dice were thrown, from the exam to the last look. The seconds in which `update.py` only times the old code are not in it. If dice were all that mattered, code would be kept in a share of exp(-thrown / 400,000) of the updates. We put the mean of that, from the right code that was kept with the same setting, beside the real share. Right code is used because bad code stops early when it is caught.

**Machines.** After each update every machine is asked if its memory is right and if it is still the same start. One that was harmed is taken away before the next update. A new one takes its place, but not when copies start all the time: then the server goes on with one less, and each update says how many machines there were. When the machine that all others come from is dead, that server stops there.

**The result** is how many of the 24 were caught with each setting, and in how many pairs only one of the two caught it. We say that the longer trial catches more only if the pairs in which only it caught the code outnumber the others so clearly that chance alone would do that less than once in 20 times (sign test, one-sided, for example 5 to 0). Else we say that this run does not show it. What we say of it holds for what ran here: code wrong once in 400,000 faults, and machines that start all the time. Right code should be kept 24 of 24 times with each setting. Each time it is not is told and counts against that setting, also when it was only slow or saw too few pages. Even with 24 of 24, up to about 12 in 100 updates to right code may be refused without this run showing it, and we say that too.

**All servers count.** `proof/pair_sum.py` reads the logs of all 6 and fails when a server or an update is missing. A server that failed before its first update may be started again, and we say so. Any other stays as it is. A server has 150 minutes for the test. One that runs out of time gets no second try: the update it was in stays in the table as unfinished, and those after it as never begun. None of them is a catch. A failed check on any server is shown with the table.
