# Following fits: `[projects.fits]`

A project's fits are its result folders, one per fit (or per run, simulation, chain: any unit of work that
leaves a folder). The board finds them with a glob and reads their state from marker files, the tail of a log
and an optional JSON result file. Nothing in the fit code has to change, as long as it leaves something the
board can see.

```toml
[[projects]]
id = "scan"
name = "Prior-width scan"
job_prefix = ["scan_"]
folder = "~/work/scan"

  [projects.fits]
  glob = "runs/*/*"               # fit folders, relative to the project folder
  name = "{parent}/{name}"        # unique name of a fit (default: its path from the project folder)
  job = "scan_{parent}_{name}"    # the job name that runs this fit
  group = "{parent}"              # one row of tiles per group
  label = "{name}"                # the word on the tile
  done = "DONE"                   # exists once the fit has finished
  results = "SAMPLED"             # optional: work done, results still being written
  log = "run.log"                 # the log whose tail gives progress
  started = "run.log"             # optional: exists once the fit has started (default: the log)
  stopped = "STOPPED"             # optional: written when you stop a fit on purpose; its text is the reason
  progress = 'it (?P<done>\d+)/(?P<total>\d+) .*logZ=(?P<value>[-0-9.]+)'
  value_label = "log Z"           # what `value` in the progress line is
  result_file = "result.json"
  result_key = "logZ"             # dots for nested keys: "evidence.logZ"
  result_label = "log Z"
  show = ["logZ_err", "ncall"]    # more keys of the result file, shown in the fit's details
```

`{name}` is the folder's name, `{parent}` its parent folder's name, `{rel}` its path from the project folder.

## State of a fit

| state | when |
|---|---|
| finished | the `done` file exists |
| results being written | the `results` file exists and the job is still alive |
| running | its job (by `job` name) runs |
| waiting | its job waits in the queue |
| stopped on purpose | the `stopped` file exists and its job is gone (no `done` file) |
| stopped without result | it started (the `started` file or log exists), but has no job and no `done` file |
| not submitted | none of these |

A fit that "stopped without result" is what the refresh report and the board flag: usually a time limit, a
node failure or a crash. When you (or Claude) stop or pause fits on purpose, write the `stopped` file in each
fit folder with one line on why ("paused to free cores; checkpoint kept"): the tile still shows as stopped, its
details say "Stopped on purpose" with that reason, and the refresh report counts it apart from the crashes.
Delete the file when the fit is resubmitted.

## New runs, more than one project

A job belongs to the first project (in `jobboard.toml` order) whose `job_prefix` it starts with, so list a
longer prefix (`scan2_`) before a shorter one (`scan`). Each project with fits gets its own tab on the page, in
the same order, and the first tab is the one shown when the page opens.

When a test is run again with different settings (a new limit, a redo folder, a new job prefix), give the new
run its own `[[projects]]` entry, listed first, instead of widening the old one: its tiles and counts then stay
apart from the old run's, and the old run's name can say it was stopped or replaced. Jobs that no project
matches show up as "New jobs: <prefix>…" cards, and the refresh report names them.

## The progress regex

The board reads the last 8 kB of the log and takes the last match. Named groups it understands:

- `done` and `total`: progress = done / total (an iteration count, chains, samples);
- `percent`: progress in per cent;
- `phase`: a word shown as the running fit's phase ("burn-in", "sampling");
- `value`: a number shown as "<value_label> so far" (a running estimate).

Examples:

```toml
# dynesty (print_progress lines): iteration and running log Z
progress = 'iter: (?P<done>\d+) .*?logz: (?P<value>[-0-9.]+)'
# emcee with a progress bar written to the log
progress = '(?P<percent>\d+)%\|'
# a code that prints "step 1200 of 5000"
progress = 'step (?P<done>\d+) of (?P<total>\d+)'
```

Test a regex on a real log before relying on it: `python3 -c "import re,sys; print(re.findall(r'...', open(sys.argv[1]).read()[-8000:])[-1:])" run.log`.

## When there is no marker file

Add one line at the end of the job script: `touch DONE` after the fit returns successfully (`&& touch DONE`).
That is the most reliable signal, and costs nothing.
