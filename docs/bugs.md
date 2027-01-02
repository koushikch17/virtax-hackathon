# Three real bugs, found and healed

Each was found without telling the search what the bug is. How it works: [the search](search.md).

## A real bug: Envoy issue 50320

Envoy 1.40.0 stands in front of Redis and lets in at most 50 connections. A connection that comes while that limit is switched off is not counted, but is taken off the count when it closes. The count goes below zero, which reads as the largest number there is, and Envoy lets nobody in any more. Both programs still run.

```bash
proof/run.sh envoy/test_envoy.py     # mostly about 2 minutes, sometimes 6
```

The test captures one machine while it is healthy and again once it is sick. The search gets those two points and a health check, and is not told what the bug is. Result on our server ([log](../envoy/results/found-and-healed.txt)):

| Step | Result |
|---|---|
| Memory that differs | 1226 pages, 169157 words |
| Search | 361 machines, one word found: `ffffffffffffffff` in the sick machine, `1` in the healthy one |
| The healthy value in the sick machine | cured 8 of 8 |
| The sick value in the healthy machine | broken 8 of 8 |
| One other word in the sick machine | cured 0 of 8 |
| [Safe heal](search.md#practise-first) of the running machine | the bug came again during the first practice and moved the count from -1 to -3, so nothing was written. The second try healed it, held for 1.2 ms |
| The client connected since before the bug, which runs inside the machine | still connected, and `1` is right: it is the one client |
| Redis | 20 of 20 values stored after the healthy point are there, no program was restarted |

What this does not do:

- It does not fix Envoy. The same steps break it again.
- A restart of Envoy cures it too, but it drops the clients connected through it. Envoy's own hot restart is switched off in these machines. Tried in [a test of its own](results/hot-restart.md), it cured this too, much faster than a heal, and kept the old clients until the old process ended.
- That run was made with an earlier order of the search. With [the order it has now](search.md#the-search), ten runs on GitHub's servers tried 94 to 146 machines ([53213161486](https://github.com/koushikch17/splinter/actions/runs/53213161486)). We changed the order because of this bug and [virtax issue 3139](#a-second-bug-virtax-issue-3139), so other bugs may take longer.
- A cure is only as good as the health check. Nobody looks at what the check does not ask.

## A second bug: virtax issue 3139

[Issue 3139](https://github.com/boxd-sh/virtax/issues/3139) was reported by LSUDOKO and is fixed after virtax 0.1.28. virtax's fabric speaker learns routes from a network switch and checks that the switch is there (BFD). When the switch falls silent, the routes are taken away. When it comes back without that check, it tells its routes again, but the speaker still counts the check as failed and installs none of them.

```bash
sudo bash speaker/get-speaker.sh
proof/run.sh speaker/test_speaker.py     # mostly 4 to 12 minutes, sometimes 35
```

One machine holds the speaker of the released 0.1.28, which we did not compile, and a switch (FRR 10.5.0) in a network namespace of its own. The health check makes the switch tell one new route and looks whether the host installs it. The search is the one used for Envoy. This run was made with an earlier order of it ([log](../speaker/results/found-and-healed.txt)):

| Step | Result |
|---|---|
| Memory that differs | 1889 pages, 216016 words |
| Search | 751 machines, one word found, in which one byte differs: `0000010100000008` in the sick machine, `0001010100000008` in the healthy one |
| The healthy value in the sick machine | cured 8 of 8 |
| The sick value in the healthy machine | broken 8 of 8 |
| One other word in the sick machine | cured 0 of 8 |
| Safe heal of the running machine | healed at the first try, held for 4.1 ms |
| The route told before the heal | installed without being told again |
| Programs | none was restarted |

By reading the code, that byte fits `checked` in the speaker's `LinkRoutes`. We did not confirm it with debug symbols. Starting the speaker again should cure it too; we did not try that.

## A third bug: nginx's limit_conn after a worker died

nginx counts the connections of `limit_conn` in memory that its processes share. A worker that is killed cannot take its connections off the count, so they stay counted although they are gone. The new worker goes on with the old count, and nginx answers 503 to new clients. A reload does not help. This is known: [a message on nginx's mailing list from 2012](https://mailman.nginx.org/pipermail/nginx/2012-April/033371.html) says that the numbers are not lowered when a worker crashes, and that an online upgrade clears them. We know of no ticket for it, and it is still so in nginx 1.29.8.

```bash
proof/run.sh nginx/test_nginx.py     # 1.5 to 8 minutes, depending on how soon the search finds it
```

The machine runs nginx from its own image with `limit_conn all 50`. One client is connected all the time and comes back when it is cut off. The healthy point is taken with only that client. Then 48 more come, the worker is killed with `kill -9`, and the first client comes back and gets the last place. From then on it is the only one connected, and every other client gets 503. The search is the one used for Envoy, without a change. This run was made with an earlier order of it ([log](../nginx/results/found-and-healed.txt)):

| Step | Result |
|---|---|
| Memory that differs | 1825 pages, 283069 words |
| Search | 345 machines, one word found: `656c696600320500` in the sick machine, `656c696600010500` in the healthy one |
| The healthy value in the sick machine | cured 8 of 8 |
| The sick value in the healthy machine | broken 8 of 8 |
| One other word in the sick machine | cured 0 of 8 |
| `nginx -s reload`, on a copy | still sick |
| A restart of nginx, on a copy | cures it, but cuts the connected client off |
| Safe heal of the running machine | healed at the first try, held for 1.3 ms |
| The limit afterwards | exact: with the one client, 49 more are let in and the 51st gets 503. A later one is let in |
| The connected client, which runs inside the machine, and nginx's processes | never cut off, none restarted |

By reading nginx's code, the word fits its entry for this server: the length of the name (5), the count (50, or 1), and the first letters of the name (`file`).

The same test on new GitHub servers:

| Run | Servers that passed | |
|---|---|---|
| [53092499800](https://github.com/koushikch17/splinter/actions/runs/53092499800) | 3 of 3 | With an earlier order of the search: 97, 130 and 672 machines |
| [53194031609](https://github.com/koushikch17/splinter/actions/runs/53194031609) | 2 of 3 | The third took a wrong word for the cure, see below |
| [53213161294](https://github.com/koushikch17/splinter/actions/runs/53213161294) | 3 of 3 | The search goes on when the proof does not hold: 98, 122 and 504 machines |
| [53218300841](https://github.com/koushikch17/splinter/actions/runs/53218300841) | 3 of 3 | The health check also asks whether the limit still holds: 97, 124 and 173 machines |
| [53218853549](https://github.com/koushikch17/splinter/actions/runs/53218853549) | 3 of 3 | The same, and a copy with the limit switched off is tried too: 95, 96 and 96 machines |

Three things to know:

- **The cure is the count of the healthy point.** It is right here because one client is connected in both points. With another number of clients, the count would be wrong by the difference after the heal. nginx also removes the entry when the count falls to 0, so a healthy point with nobody connected would have no entry, and one word could not be the cure.
- **Our first health check could be fooled.** It asked three clients one after another. Some wrong mixes cut off the connected client, which frees one place, and that looked healthy. In one look at a whole round, all four groups that passed were of this kind. Since then the check asks three clients at the same time.
- **Our second health check could be fooled too.** In run 53194031609 the search took another word, where the healthy machine has `0`. It "cured" 8 of 8, but the sick value did not break a healthy machine, so the proof failed: the word does not repair the count, it switches the limit off. We tried each word that held 100 in nginx outside virtax, and exactly one does this. By reading nginx's code it is `ngx_http_variable_depth`. Now the check lets more clients come until one is refused, and a machine that refuses nobody is not healthy. The test also takes the limit out of nginx's settings on a copy, and the check noticed it on 3 of 3 servers. In the runs with this check no search met that word again, so this is the only proof of it on virtax. This check takes all free places for some milliseconds.
