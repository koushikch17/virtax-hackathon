# Heal against restart, measured

Why not just restart? For this bug a restart of Envoy is much faster. None of the restarts we tried keeps the connection of the client that was there. The heal kept it.

One machine with Envoy in front of Redis gets Envoy's real bug ([issue 50320](../bugs.md#a-real-bug-envoy-issue-50320)) again and again, and each time another way back is taken. The clock starts when the machine is known to be sick, for all ways. Nobody has to notice or decide anything. Two words used below: the *healthy point* is a snapshot of the machine with its memory, taken while all was well. The *certificate* is the file that `splinter find` writes: the wrong word, where it is, and its healthy value. Nine new servers in three runs. The test is [`proof/restart.py`](../../proof/restart.py).

| Way back | Cured | Seconds until healthy | Values kept of 20 | The client's one connection |
|---|---|---|---|---|
| Search and heal | 9 of 9 | 45.2, 57.9, 47.4, 51.8, 53.1, **366.3**, 57.3, 45.9, 54.4 | 20 | kept, 9 of 9 |
| Heal with the certificate that is there, **same process only** | 27 of 27, one only when asked again | 4.2 to 7.6 | 20 | kept, 27 of 27 |
| Envoy alone started again | 27 of 27 | 0.1 to 0.8 | 20, by design: Redis is another program and was not restarted | ended, 27 of 27 |
| The same certificate after that restart | 0 of 9, refused | | | kept, 6 of the 6 where we looked. The machine was left sick |
| A new machine from the healthy point | 27 of 27 | 0.2 to 0.4 | 0 | ends by design, not measured |
| The whole machine stopped and started | 18 of 18 | 1.1 to 1.8 | 0 | ends by design, not measured |

## A search can take six minutes

Seconds until healthy, and in brackets how many machines the search tried:

| Run | Server 1 | Server 2 | Server 3 |
|---|---|---|---|
| [53274648403](https://github.com/koushikch17/splinter/actions/runs/53274648403), **red** | 45.2 (141) | 57.9 (185) | 47.4 (126) |
| [53276301380](https://github.com/koushikch17/splinter/actions/runs/53276301380), green | 51.8 (154) | 53.1 (166) | **366.3 (1,056)** |
| [53280078741](https://github.com/koushikch17/splinter/actions/runs/53280078741), green | 57.3 (170) | 45.9 (175) | 54.4 (169) |

It was the same bug and the same program each time. The search groups the words that differ in several ways, one after the other. On eight servers the first way gave a healthy machine, on the ninth only the fifth did. Nobody knows that beforehand, and nine searches are too few to say how often it happens. The machine lets no new client in all that time.

The first run is red because the test never came to stop the whole machine. That was a mistake in the test, not in virtax. Everything else in it was measured.

The 36 heals are counted from the rows that the test printed for each heal, not from the colour of the runs: the test of these three runs would have been green even if a heal had failed. Since then it is red in that case.

## What else was seen

- **One heal with the certificate was refused first.** The word changed in the copy it practises on, so nothing was written to the machine. Asked again, it healed: 7.6 s in all. The other 26 took 4.2 to 4.7 s.
- The client waited 64 to 702 ms for its next answer when Envoy was restarted, as it opened a new connection at once. In a heal without a search it waited 44 to 95 ms at most, with one 80 to 316 ms.
- `splinter heal` itself ends about 4.5 s after the machine is healthy, because it looks a second time.
- The new machine goes on from the healthy point, so it undid answers that the client already had: 5,409 to 9,895 on eight servers, and 19,040, 20,936 and 22,834 where the search took six minutes. A newer point would undo fewer.
- A heal and a new machine need that healthy point beforehand. It took 0.6 to 1.8 s, and the client waited 140 to 222 ms at most meanwhile (six servers). This is in no number above.
- What answered after a restart was new. The third run checked it 27 times: each Envoy had a later start time than the one before and ran at least 52 ms before the answer that was counted, with Redis still the same process. Each new machine had another id, and each machine started again had a new start of its Linux. The first two runs did not check this.

## When a restart is the better choice

When the clients can connect again and the program keeps nothing in its own memory, restart it: that is faster and simpler. A heal is for a program whose connections or memory must not be lost.

## What this does not show

- **Envoy's own hot restart was not tried here.** In this machine it is switched off ([`envoy/machine/run`](../../envoy/machine/run) starts Envoy with `--disable-hot-restart`). It is made to let open connections run out in the old process while a new one takes the new ones. What it does with this bug is measured in [a test of its own](hot-restart.md): it cures it, and much faster than a heal.
- After a restart the certificate is of no use, as the program's memory is elsewhere. A new search is needed.
- Envoy holds only connections here, and the values are in Redis. A program that holds its own values loses them in a restart.
- Redis saves nothing to the disk in this machine. One that does would keep more when the whole machine is started again.
- The client runs inside the machine and connects again at once. Others may take longer. That its connection ends with a new machine, or when the whole machine is stopped, is the nature of those ways. The test sets it and does not measure it.
- One bug, one program, one machine size. The bug is real. We set it off on purpose.
