---
name: setup
description: Set up a Job Board for the user's research project - a page of their batch jobs (LSF, Slurm or PBS), fit folders, tests and the decisions that wait for them. Use when the user asks for a job board, a dashboard of their cluster jobs and tests, or to start tracking their tests and open questions.
argument-hint: "[board folder]"
---

# Set up a Job Board

The board has three parts. Explain them to the user in two sentences, then build it with them:

1. **A board folder** (default `~/jobboard`) with `jobboard.toml`: the scheduler, the lines of work, the projects
   whose jobs and fit folders to follow.
2. **The registry**: one small JSON file per test, run, code change, decision or discussion, in `registry/`. You
   (Claude) write these as you work; that is what makes the board useful. The `register` skill of this plugin says when.
3. **A page**: either a self-contained HTML file (`out/board.html`, opens anywhere), or a claude.ai dashboard
   artifact that the user can share inside their organisation.

The command line is `python3 "${CLAUDE_PLUGIN_ROOT}/bin/jobboard"` (call it JB below). It needs only Python 3
(3.11+ for TOML; with an older Python, write `jobboard.json` with the same keys instead). It only reads: it never
submits, stops or changes a job, so it is safe to run on a login node.

## Steps

1. **Show the demo first** if the user has not seen the board: `JB demo <scratch folder>/jobboard-demo`, then
   send them `out/board.html` (it embeds made-up data and opens in any browser).
2. **Find the scheduler**: run `command -v squeue bjobs qstat` and look at the user's recent job scripts
   (`#SBATCH`, `#BSUB`, `#PBS`). PBS support needs PBS Pro (`qstat -f -F json`).
3. **Make the folder**: `JB init <folder>` (default `~/jobboard`; use the argument if the user gave one).
4. **Fill `jobboard.toml` with the user**, from what you can see, and ask only what you cannot find:
   - `cluster`, `scheduler`, queue core limits if the cluster has per-user limits.
   - `[[lines]]`: two to five lines of work (topics), with `match` words found in their folder paths.
   - `[[projects]]`: each batch of jobs worth following, with its job-name prefix(es) and folder. If its jobs
     leave one folder per fit, add `[projects.fits]`: look at one finished and one running fit folder to find the
     `done` marker, the log, a progress line for the `progress` regex, and the result file. The options
     and examples (dynesty, emcee, progress regexes) are in `${CLAUDE_PLUGIN_ROOT}/docs/fits.md`.
   - `claude = true` keeps the Claude Code parts (session list).
5. **Seed the registry**: for each project, and for the tests and decisions you can see in the project notes,
   write `registry/<id>.json` (fields in `registry/README.md`). Ask the user before writing more than ten.
   Put discussions that wait for the user in with status `waiting for you`.
6. **Check and build**: `JB --home <folder> check` until it reports no problems, then `JB --home <folder> refresh`
   and send the user `out/board.html`.
7. **Choose how people see it**:
   - *File*: `out/board.html` holds everything; `JB static --fetch` instead writes a page that reads
     `out/snapshot.json`, for a web folder (e.g. `~/public_html`) or a shared drive.
   - *claude.ai artifact*: follow the `refresh` skill's artifact steps once to create it.
8. **Keep it fresh**: offer one of these and set it up only with the user's yes:
   - from Claude: `/loop 10m /jobboard:refresh` in a session that stays open;
   - without Claude: a cron line (where the cluster allows cron on login nodes) or a Slurm `scrontab` entry
     running `python3 <plugin>/bin/jobboard --home <folder> refresh` every 10 to 30 minutes.
9. **Make every session register its work**: with the user's yes, add these lines to the project's `CLAUDE.md`
   (or the user's `~/.claude/CLAUDE.md`):

   ```
   ## Job Board
   The Job Board lives in <folder>. Follow the jobboard:register skill: write registry/<id>.json when you submit a
   batch of jobs, finish or adopt a test, or leave me a decision; give each job batch its own job-name prefix.
   ```

Never put the user's email, passwords or tokens in `jobboard.toml` or registry files: they end up in the page.
