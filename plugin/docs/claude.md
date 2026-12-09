# The board with Claude Code

The plugin turns the board from a status page into a record of the work: Claude writes a registry item each time
it submits a batch of jobs, finishes or adopts a test, or leaves you a decision, and the board shows which
decisions still wait for you and what led to what.

## Install

```
/plugin marketplace add <git URL or local path of this repository>
/plugin install jobboard@jobboard-kit
```

Then `/jobboard:setup` walks you through the board folder, the config and the first refresh.

## The three skills

| skill | does |
|---|---|
| `/jobboard:setup` | makes the board folder, fills `jobboard.toml` with you, seeds the registry, builds the page, and (with your yes) adds the "register your work" lines to `CLAUDE.md` |
| `jobboard:register` | Claude loads it by itself whenever it submits jobs, closes a test, or leaves you a decision, and writes the registry file |
| `/jobboard:refresh` | collects a snapshot and updates the page: the HTML file, or a claude.ai dashboard artifact |

Keep the board current from an open session with `/loop 10m /jobboard:refresh`, or without Claude with a cron or
`scrontab` line running `jobboard refresh`.

## Sharing inside your organisation

On claude.ai the board can live as a dashboard artifact: private by default, shareable with colleagues in your
organisation, refreshed by the `refresh` skill. The page is the same file as the standalone one; only the data
loading differs.

## Telling every session

The register skill only helps if every session uses it. `/jobboard:setup` offers to add this to `CLAUDE.md`:

```
## Job Board
The Job Board lives in <folder>. Follow the jobboard:register skill: write registry/<id>.json when you submit a
batch of jobs, finish or adopt a test, or leave me a decision; give each job batch its own job-name prefix.
```
