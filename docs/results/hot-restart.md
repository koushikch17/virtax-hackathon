# Envoy's own hot restart, a restart and a heal

Envoy can restart itself without dropping the connections that are open: a new process takes the new connections, and the old one goes on with its own for a while. Our other tests start Envoy with `--disable-hot-restart`, so [the comparison with a restart](restart.md) left this out. Does it work when Envoy is stuck with [issue 50320](../bugs.md#a-real-bug-envoy-issue-50320), and how does it compare with a heal?

**The numbers that count are not there yet: the run on GitHub's servers is still to come.**

## Rules

Each try has a new machine with Envoy 1.40.0 in front of Redis, a limit of 50 connections and 11 clients that stay connected and never connect again. All machines are the same. Only how Envoy is started differs from our other tests ([`run-hot`](../../envoy/machine/run-hot): without `--disable-hot-restart`, with a base id). The bug is the same one, set off the same way, and the same [health check](../../envoy/health_envoy.py) must say healthy before it and sick after it, or the try is void.

The clock starts when the order is given, with the machine known to be sick. What each word in the table counts is written at the top of [`proof/hot_restart.py`](../../proof/hot_restart.py), from before the runs. The order of the ways changes from round to round.

Envoy ends the old process after `--parent-shutdown-time-s`, 900 seconds if nothing is said. We try that, and 20 seconds, where the clients want to stay longer than they may.

## Result

| | Restart | Hot restart, old Envoy ends after 20 s | Hot restart, Envoy's defaults | Heal, with its search | Heal, word known |
|---|---|---|---|---|---|
| Cured | not run yet | not run yet | not run yet | not run yet | not run yet |
| New connection admitted after, s | not run yet | not run yet | not run yet | not run yet | not run yet |
| of that the search, s | none needed | none needed | none needed | not run yet | none needed |
| Machine paused, ms | not paused | not paused | not paused | not run yet | not run yet |
| Clients alive 40 s later, of 11 | not run yet | not run yet | not run yet | not run yet | not run yet |
| First client ended after, s | not run yet | not run yet | not run yet (watched for 960 s in one try) | not run yet | not run yet |
| Connections at once, the limit is 50 | not run yet | not run yet | not run yet | not run yet | not run yet |
| Envoy's process | not run yet | not run yet | not run yet | not run yet | not run yet |
| Envoy's statistic of open connections is right at the end | not run yet | not run yet | not run yet | not run yet | not run yet |

## What Envoy's source says

Read in version 1.40.0, to know what to measure:

- The new process asks the old one for its listening sockets over a unix socket. The main thread of the old one answers, and this bug does not stop that thread.
- The count that goes wrong is a plain number in the memory of the [connection limit](https://github.com/envoyproxy/envoy/blob/v1.40.0/source/extensions/filters/network/connection_limit/connection_limit.cc). It starts at 0 in the new process and is not handed over.
- Of each counter the new process gets [what was added since the last time it was flushed](https://github.com/envoyproxy/envoy/blob/v1.40.0/source/server/hot_restart.proto), not always the whole total. Gauges are [added to its own](https://github.com/envoyproxy/envoy/blob/v1.40.0/source/common/stats/stat_merger.cc) while the old process lives. So the new process may show the wrong number of open connections until then, although it does not decide by it.
- The number that the statistics show is another word than the one the limit goes by, and the bug makes both wrong. A heal writes only the word that lets clients in again, so the statistic can stay wrong until Envoy is started again.
- Each process counts for itself. While both live, more than 50 connections can be open together.
- [Connections are not handed over](https://github.com/envoyproxy/envoy/blob/v1.40.0/docs/root/intro/arch_overview/operations/hot_restart.rst). Those that are still open when the old process ends are closed.

## Which one to take

By how the three are made. The measured part is still to come.

**Hot restart is the better choice** when Envoy was started in a way that allows it, and the clients can end or connect again within the time the old process is given. It needs no search, no healthy point and no virtual machine, and it can bring in a repaired Envoy, which a heal cannot. The time for the old process can also be set longer than 15 minutes. We did not try that.

**A heal is for what is left:** a client that must stay longer than the old process may, a limit that must hold all the time, a program that was not started for a hot restart, or one that has none. Many programs have none. A heal needs a healthy point from before and a search that can take minutes, in which nobody new is let in.

**An ordinary restart** is the simplest, where clients may be dropped.

## What this does not show

- The clients run inside the machine and send a small question all the time. Redis is not restarted in any of the ways, so its values are not compared here.
- One bug, one program, one worker thread, one machine size. We set the bug off on purpose. None of the ways repairs Envoy's code: the same steps break it again.
- The configuration is a plain TCP proxy, which does not ask its clients to leave while the old process drains. With HTTP Envoy does ask them to.
- One hot restart for each machine. A second one while the old process still lives was not tried.
