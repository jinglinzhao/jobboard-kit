# Job Board

**One page for a research project's batch jobs, fits, tests and open decisions.** It shows what is running on the
cluster, which fits have finished or died, what each test asked and found, what led to what, where the work ended
up (code in use, a rule, a result, or nothing), and which decisions still wait for you.

![The map of the demo](assets/board.png)

It is three small things:

1. **A collector** (`jobboard collect`): reads one job listing from the scheduler (LSF, Slurm or PBS Pro), the
   fit folders you name, and the registry. Read-only, standard-library Python, safe on a login node.
2. **A registry**: one small JSON file per test, production run, code change, decision or discussion. This is the
   part that makes the board more than a queue monitor: each item says what it asks, what it builds on and where
   it ended up. With the Claude Code plugin, Claude writes these as it works.
3. **A page**: a map of what led to what (each place work ended up is a trunk; tests, code changes and decisions
   grow out of it as branches over time, and adopted work grafts back in), the board (five columns: waiting for
   you, ongoing, adopted, not adopted, stopped), a timeline, threads, one tile per fit, queues, and jobs with their
   CPU efficiency. One self-contained HTML file, or a claude.ai dashboard artifact.

## Try it (one minute, no cluster needed)

```bash
git clone https://github.com/jinglinzhao/jobboard-kit.git
python3 jobboard-kit/plugin/bin/jobboard demo ~/jobboard-demo
```

Open `~/jobboard-demo/out/board.html` in a browser. The demo has made-up jobs, fits and decisions dated around today.

## Use it on your cluster

```bash
alias jobboard="python3 $PWD/jobboard-kit/plugin/bin/jobboard"
jobboard init ~/jobboard          # writes ~/jobboard/jobboard.toml and registry/
$EDITOR ~/jobboard/jobboard.toml  # scheduler, lines of work, projects and their fit folders
jobboard --home ~/jobboard check
jobboard --home ~/jobboard refresh   # writes out/board.html
```

Then refresh it every 10 to 30 minutes: a cron line where login-node cron is allowed, or Slurm's `scrontab`.
`jobboard static --fetch` writes a page that reads `out/snapshot.json` beside it, for a web folder or shared drive.

**Opening the page from your laptop.** `out/board.html` is one file with its data inside, so it opens in any
browser once you can reach it: through the cluster's home drive if your laptop mounts it, or by copying it after
each refresh, for example `scp <login node>:jobboard/out/board.html ~/Desktop/` (the page needs internet for d3).

Registry items are plain JSON files; `jobboard new <id> --kind test|discussion` starts one from a template.
The fields and status words are in [plugin/docs/registry.md](plugin/docs/registry.md); following fit folders
(markers, progress regexes for dynesty, emcee and others, result files) in [plugin/docs/fits.md](plugin/docs/fits.md).

Python 3.8 or newer, with no packages to install (tested on 3.9, the default on many clusters, and 3.11). Python
3.11 and newer read `jobboard.toml` with the standard `tomllib`; older Python uses a small reader built into the
kit. The page loads d3 from cdnjs.

## With Claude Code

This repository is also a Claude Code plugin marketplace:

```
/plugin marketplace add jinglinzhao/jobboard-kit
/plugin install jobboard@jobboard-kit
/jobboard:setup
```

`/jobboard:setup` builds the board with you; the `register` skill makes Claude write a registry item whenever it
submits jobs, closes a test or leaves you a decision; `/jobboard:refresh` (or `/loop 10m /jobboard:refresh`)
keeps the page current, as an HTML file or a claude.ai dashboard artifact you can share in your organisation.
See [plugin/docs/claude.md](plugin/docs/claude.md).

## Before you share a board

The page shows folder paths, job names, host names and every registry field. Before sending a board outside your
group, look through it for paths with user names, unpublished results, and anything copied from a session. Never
put passwords, tokens or email addresses into `jobboard.toml` or the registry.

## Layout

```
.claude-plugin/marketplace.json   the marketplace (one plugin: ./plugin)
plugin/.claude-plugin/plugin.json the plugin
plugin/skills/{setup,register,refresh}/SKILL.md
plugin/bin/jobboard               the command line
plugin/jobboard/                  collector (schedulers, fits, registry, snapshot), page builder, demo
plugin/jobboard/page/             the board page, and the small runtime for the standalone file
plugin/docs/                      registry fields, fit folders, Claude Code use
tests/                            python3 -m unittest discover -s tests
```

## Licence

MIT. See [LICENSE](LICENSE).
