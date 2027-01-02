# Taking over virtax's module while it runs

`attach.py` takes over the kernel module of a virtax server that is already running, `virtax_host`, with the machines on it. virtax's module stays as it was released and is not told of it. From then on

- failed pages of the memory that machines share are rebuilt ([module/repair](../repair/README.md)),
- and the module's code can be replaced, on trial and with a way back ([module/live](../live/README.md)).

`off` gives the server back to virtax's own code. Both happen under running machines.

It works with virtax 0.1.30 on x86-64.

## Before you try it

Read [what it cannot do](#what-it-cannot-do) first. In short:

- **No Secure Boot.** Linux then only loads signed modules, and ours is not signed.
- **The server must be able to build modules**: virtax's source in `/usr/src` (its package puts it there), a compiler and the headers of the running Linux.
- **Code that hangs cannot be taken out.** If a call never comes back from our code, its machine stands still and the others go on. But only a restart of the server takes our module out. virtax cannot unload its own module until then either.

## How to try it

```sh
sudo module/attach/attach.py on         # the first time it builds the module, which takes a while
sudo module/attach/attach.py status
sudo module/attach/attach.py off
```

`on` takes at least ten seconds: so long our code is on trial. It may be asked again at any time and goes on from where things stand. Ctrl-C, or a connection that breaks, takes everything back.

| Ends with | It means |
|---|---|
| 0 | Done. For `status`: attached, and the repair is on |
| 3 | Refused. Nothing is changed, or all was taken back |
| 1 | It failed on the way, and something of ours is still there. The text says what, and `off` goes on with it. For `status`: not attached, or only half way |

With `on --strict` our code is kept only when the trial compared at least one page and every look could tell that its page was right; else all is taken back, with 3. That is a rule of `attach.py`, not of the kernel: it looks just before the confirm and once just after. A wrong page that is counted later is missed, and after the confirm no wrong page brings virtax's own code back by itself; a `check_trial` that is switched off and on again between two looks is missed too.

`on` says what it found and not more: how many pages were compared in the trial, also when it was none, and which layers have no spares yet. The number of machines is the number of processes named `virtax-vmm`. virtax may keep one of them ready that has no machine yet.

The test needs a server that may be thrown away: `module/attach/stock.sh`, then `proof/run.sh module/attach/test_attach.py`.

## How it works

1. **Is it the code we know?** The places of virtax's records are fixed when a module is compiled. So virtax's source is built again on this server, and its build ID must be the one of the module that runs. The module looks at the ID itself too. Any other build is refused.
2. **The records are used where they are.** virtax's variables are found by name. Nothing is copied and nothing is converted, and our code takes virtax's own locks.
3. **Linux's live patching sends virtax's 17 ways in to our shell.** The shell calls virtax's own code for now, just past the place where Linux put the jump. Linux changes one task after the other, each when it is not inside one of these functions.
4. **Our build of the code answers on trial.** Each page that it gives to a machine is compared first, except when the machine writes to a page that it already owns ([limits of the check](../live/README.md#what-it-cannot-do)). virtax's own code is still there, on the same records, so going back means only that the next call goes there. When no machine asks for a page, the first 64 MiB of one machine are taken out of sight once, so that it asks.
5. **The repair goes on last.** First it hears of failures. Then, under virtax's big lock, it counts the pages that failed before. With one of those it refuses: virtax lets a machine read such a page, and our code would end the machine.

`off` goes the same way back: the repair, the code, the patch, the module.

These end the repair first, before the memory is touched by code that does not know it: the patch is taken off by hand, virtax unloads its module, or another live patch is loaded.

When the repair goes off, a failed page may still be on its way to virtax's put-away file. The repair then waits until the disk has it, as virtax's own code would read the page and not the file. On three servers with a disk that took nothing for a while, it waited and nobody read a wrong byte; without the wait every look was wrong (runs [53244194345](https://github.com/koushikch17/splinter/actions/runs/53244194345) and [53244980918](https://github.com/koushikch17/splinter/actions/runs/53244980918)).

## What it cannot do

- **Only what machines share is protected**, and only once it has spares: not a machine's own memory, and not the first seconds of a new layer. Spares take at most a sixteenth of the server's memory. Layers over that have none. `status` counts the layers without.
- **A page that fails at the very moment when the repair is switched on** may be missed: Linux had begun with it before we heard. `on` looks for such pages and says how many there are. They are not protected.
- **It lasts until the server starts again**, or until `off`.
- **Another live patch that replaces all others**, as Canonical Livepatch uses, takes ours off. The repair lets go before that patch begins, and virtax's own code answers. `on` is refused while another live patch is there. We tried this with a small patch of our own (run [53240735772](https://github.com/koushikch17/splinter/actions/runs/53240735772)), not with Canonical's.
- **After somebody wrote to `force`** (we only read the code for this, and did not run it) of a live patch nobody knows which code a task runs. Then neither the repair nor other code can be switched on. `off` and `on` again put it right. After a `force` on the way out, our module stays loaded until the server starts again.
- **Code that hangs or crashes** in the middle of a call: see above. When it holds virtax's big lock, all calls that need that lock wait, as they would with virtax's own code.
- **Detach before you update virtax.** If a virtax_host is loaded while we are attached and misses one of the 17 functions, Linux refuses to load it.
- **Giving back is not instant.** Linux waits until each task has left our code.
- **A Linux built with IBT** is refused. So is a virtax_host whose functions do not begin with the place that Linux keeps for a jump.
- **A processor that cannot copy a broken page safely** gets no repair, and `on` is then refused.
- Failures in the tests are simulated: Linux is told that a page failed. No chip was broken.
