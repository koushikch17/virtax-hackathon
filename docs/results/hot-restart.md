# Envoy's own hot restart, a restart and a heal

Envoy can restart itself without dropping the connections that are open: a new process takes the new connections, and the old one goes on with its own for a while. Our other tests start Envoy with `--disable-hot-restart`, so [the comparison with a restart](restart.md) left this out. Does it work when Envoy is stuck with [issue 50320](../bugs.md#a-real-bug-envoy-issue-50320), and how does it compare with a heal?

**It works, and where Envoy was started for it, we would take it first.** A new connection was admitted after about 0.3 s, where the heal with its search took about 53 s. The old clients stay until Envoy ends the old process: 15 minutes by its defaults. The heals kept them in the same process, to the end of our watch of 40 s.

## Rules

Each try has a new machine with Envoy 1.40.0 in front of Redis, a limit of 50 connections and 11 clients that stay connected and never connect again. All machines are the same. Only how Envoy is started differs from our other tests ([`run-hot`](../../envoy/machine/run-hot): without `--disable-hot-restart`, with a base id). The bug is the same one, set off the same way, and the same [health check](../../envoy/health_envoy.py) must say healthy before it and sick after it, or the try is void.

The clock starts when the order is given, with the machine known to be sick. What each word in the table counts is written at the top of [`proof/hot_restart.py`](../../proof/hot_restart.py), from before the run that counts. The order of the ways changes from round to round.

Envoy ends the old process after `--parent-shutdown-time-s`, 900 seconds if nothing is said. We tried that, and 20 seconds, where the clients want to stay longer than they may.

## Result

|  | Restart | Hot restart, old Envoy ends after 20 s | Hot restart, Envoy's defaults | Heal, with its search | Heal, word known |
|---|---|---|---|---|---|
| Cured | 8 of 8 | 8 of 8 | 9 of 9 | 8 of 8 | 8 of 8 |
| New connection admitted after, s | 0.37 (0.34 to 0.45) | 0.29 (0.23 to 0.31) | 0.29 (0.24 to 0.31) | 52.7 (36.9 to 64.5) | 4.0 (3.8 to 7.5) |
| of that the search, s | none needed | none needed | none needed | 48.6 (33.0 to 60.6) | none needed |
| Machine paused to write, ms | not paused | not paused | not paused | 0.61 (0.50 to 0.73) | 0.60 (0.51 to 1.36) |
| Clients alive 40 s later, of 11 | 0 each time | 0 each time | 11 each time | 11 each time | 11 each time |
| First client ended after, s | at once | 20.3 (20.2 to 20.3) | 900.3 in the one try that was watched for 960 s | none ended | none ended |
| Longest wait of the clients while all lived, ms | - | 56 (53 to 60) | 57 (54 to 59) | 154 (82 to 222) | 101 (87 to 135) |
| Connections at once, the limit is 50 | 50 | 61, and 50 once the old Envoy has ended | 61 | 50 | 50 |
| Envoy's process | new | old and new, then new | old and new, then new | the same | the same |
| Envoy's statistic of open connections is right 40 s later | 8 of 8 | 8 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |

Medians, and in brackets from the lowest to the highest. All of it is from [run 53302218024](https://github.com/koushikch17/splinter/actions/runs/53302218024), which is green: four servers with two rounds each, and a fifth for the long try. The 41 rows are 33 machines: each of the eight that were healed got the bug once more, for "word known". No try was void, and none failed.

- **In a hot restart no client waited longer than 60 ms** before the old process ended, and 50 of these are the rest that the test takes between two rounds of questions. After that end 50 were let in again, and the statistic was right.
- **Two of the eight heals with a known word were refused first**, as the word changed in the copy they practise on. Nothing was written to the machine. Asked again, both healed. These are the two slowest, 7.3 and 7.5 s.
- From the moment when nobody was let in any more, each way takes 1.0 to 1.1 s longer. That is the time in which the test looks at the sick machine.
- The pause in the table is the one for writing. virtax also stops the machine a moment for each snapshot, which is in the longest wait only.
- Envoy's count of refused connections goes on in a heal, and starts again in a restart. After a hot restart it was sometimes lower than before, so not all of it is handed over.
- **Before this run**, in a try on our own server that does not count, one of the 11 clients was lost while the search ran, before anything was written. Our client gave up after 2 s without an answer, and that server stalls for longer at times. We think that was the reason, and have not shown it. Since then the client waits 10 s, and the test tells whether a connection was closed or silent. In this run nobody was lost in a heal.

## What Envoy's source says

Read in version 1.40.0, to know what to measure:

- The new process asks the old one for its listening sockets over a unix socket. The main thread of the old one answers, and this bug does not stop that thread.
- The count that goes wrong is a plain number in the memory of the [connection limit](https://github.com/envoyproxy/envoy/blob/v1.40.0/source/extensions/filters/network/connection_limit/connection_limit.cc). It starts at 0 in the new process and is not handed over.
- Of each counter the new process gets [what was added since the last time it was flushed](https://github.com/envoyproxy/envoy/blob/v1.40.0/source/server/hot_restart.proto), not always the whole total. Gauges are [added to its own](https://github.com/envoyproxy/envoy/blob/v1.40.0/source/common/stats/stat_merger.cc) while the old process lives. So the new process may show the wrong number of open connections until then, although it does not decide by it.
- The number that the statistics show is another word than the one the limit goes by, and the bug makes both wrong. A heal writes only the word that lets clients in again, so the statistic can stay wrong until Envoy is started again.
- Each process counts for itself. While both live, more than 50 connections can be open together.
- [Connections are not handed over](https://github.com/envoyproxy/envoy/blob/v1.40.0/docs/root/intro/arch_overview/operations/hot_restart.rst). Those that are still open when the old process ends are closed.

## Which one to take

**Take Envoy's hot restart when you can.** It let new clients in after 0.2 to 0.3 s. It needs no search, no healthy point and no virtual machine, and it can bring in a repaired Envoy, which a heal cannot. Its statistics are right again once the old process has ended. Two things must be so: Envoy was started in a way that allows it, and the clients can end or connect again before the old process ends. That time can be set longer than 15 minutes, which we did not try.

**A heal is for what is left:**

- a client that must stay longer than the old process may. The hot restart ended all 11 after 20 or 900 s, the heals none
- a limit that must hold all the time. With two processes 61 connections were open at once, with a heal 50
- a program that was not started for a hot restart, or has none. Many have none

It costs more: a healthy point from before, and a search of 33 to 61 s here, in which nobody new is let in. In [another test](restart.md#a-search-can-take-six-minutes) one search of nine took six minutes. And it leaves Envoy's statistic of open connections wrong.

**An ordinary restart** is the simplest, where clients may be dropped. It was nearly as fast as a hot restart for new clients, and ended all old ones at once.

## What this does not show

- The clients run inside the machine and send a small question all the time. Redis is not restarted in any of the ways, so its values are not compared here.
- One bug, one program, one worker thread, one machine size. We set the bug off on purpose. None of the ways repairs Envoy's code: the same steps break it again.
- The configuration is a plain TCP proxy, which does not ask its clients to leave while the old process drains. With HTTP Envoy does ask them to.
- One hot restart for each machine. A second one while the old process still lives was not tried.
- Envoy's defaults were watched to their end once.

## Run it again

The workflow [`result-hot-restart`](../../.github/workflows/result-hot-restart.yml) starts by hand only: fork the repository, open Actions, choose it and press "Run workflow". The run above was started by a push, from the same file before that was taken out.
