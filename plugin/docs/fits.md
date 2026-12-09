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
| stopped without result | it started (the `started` file or log exists), but has no job and no `done` file |
| not submitted | none of these |

A fit that "stopped without result" is what the refresh report and the board flag: usually a time limit, a
node failure or a crash.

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
