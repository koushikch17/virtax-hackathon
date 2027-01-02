# Short trials against longer ones: the rules

Written before the counted run, and not changed after it began.

**Question.** Does a longer trial of `update.py` catch more code that is wrong once in 100,000 faults than the trial of 10 seconds? And is right code still kept?

**The two settings**

| | `--seconds` | `--pages` | `--most` |
|---|---|---|---|
| short | 10 | 20 | 300 |
| longer | TO BE SET | TO BE SET | TO BE SET |

The longer setting is chosen from the pilot, which runs right code only. The pilot is not counted. Whether copies of a machine start all the time (`--copies`): TO BE SET, the same for both settings.

**What runs.** 6 new servers, 2 pairs with bad code and 2 with right code on each: 12 pairs of each kind, 48 updates. A pair is the same code with both settings, one after the other, on the same server. Which goes first changes from pair to pair, and 3 servers begin with the short one and 3 with the longer one.

**What is counted.** The code throws dice at each fault and writes in Linux's log when the number comes. Bad code then gives an error. So we know if it did wrong, whatever the gate says.

- Caught: it did wrong during the update, and the old code came back for that. Counted by where, one of six places: the exam, one machine, going to all (on the way from one machine to all), all machines, the last look (each page once more), keeping (after the last look, and it was not kept after all).
- Kept, and it never did wrong meanwhile. This is not a catch, and no miss of the gate either: there was nothing to see.
- Kept, though it did wrong during the update. This is a miss of the gate.
- Kept, and it did wrong while it was being kept or after: two rows of their own. No catch. Machines may be harmed then, and we say how many.
- Too few pages, called slow, nothing tried, went back for another reason, blamed for nothing, unfinished: each counted apart, and none is a catch.

**How much each setting saw.** For each update: the pages compared and the times the dice were thrown, from the exam to the last look. The seconds in which `update.py` only times the old code are not in it. If dice were all that mattered, code would be kept in a share of exp(-thrown / 100,000) of the updates. We put the mean of that, from the right code that was kept with the same setting, beside the real share. Right code is used because bad code stops early when it is caught.

**Machines.** After each update every machine is asked if its memory is right and if it is still the same start. One that was harmed is taken away before the next update. A new one takes its place, but not when copies start all the time: then the server goes on with one less, and each update says how many machines there were. When the machine that all others come from is dead, that server stops there.

**The result** is how many of the 12 were caught with each setting, and in how many pairs only one of the two caught it. 12 pairs are few: a small difference says nothing, and we say so. Right code should be kept 12 of 12 times with each setting. Each time it is not is told.

**All servers count.** `proof/pair_sum.py` reads the logs of all 6 and fails when a server or an update is missing. A server that failed before its first update may be started again, and we say so. Any other stays as it is. A server has 150 minutes for the test. One that runs out of time gets no second try: the update it was in stays in the table as unfinished, and those after it as never begun. None of them is a catch. A failed check on any server is shown with the table.
