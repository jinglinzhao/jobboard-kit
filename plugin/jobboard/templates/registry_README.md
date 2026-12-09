# The registry

Every test, production run, code change, decision and discussion on the board is one small JSON file in this
folder, named after its id: `<id>.json`. The board reads them all at each refresh. Write one when you start
something, and update it when it changes; that is the whole method.

A file whose id is already known only changes the fields it gives. To close a test, three fields are enough:

```json
{"id": "scan-coarse", "status": "done", "end": "2026-12-10", "outcome": "logZ flat above 64 live points; use 64.", "impact": "rule"}
```

Check your files with `jobboard check`. A broken file is skipped and named at the next refresh.

## When

- You submit a batch of jobs for a test, a production run or a benchmark: add an item (give the batch its own
  job-name prefix and put it in `jobs_prefix`, so the board counts its jobs).
- You commit a code change, or a decision is made that later work depends on: add an item.
- A test finishes, its result is taken up (into code, a rule, a paper), or it is dropped: update its item.
- Something waits for a person (a choice, an approval, a question): add a discussion with status
  `waiting for you`. When it is answered, set `adopted`, `not adopted` or `cancelled`, with `outcome` and `updated`.

## Fields

| field | meaning |
|---|---|
| `id` | short, unique, kebab-case |
| `title` | a few words, as people would name it |
| `kind` | `test`, `run` (production), `code`, `decision`, `discussion`, `product` (a place work ends up in) |
| `line` | the line of work (an id from `[[lines]]` in jobboard.toml) |
| `status` | tests and runs: `planned`, `running`, `done`, `adopted`, `parked`, `dropped`. Discussions: `waiting for you`, `ongoing`, `adopted`, `not adopted`, `cancelled` |
| `start`, `end`, `updated` | `YYYY-MM-DD` |
| `parents` | ids this builds on; for a discussion, the test it is about |
| `relation` | one line: how it builds on them |
| `question` | what it asks, in plain words |
| `outcome` | what it found or what was decided |
| `impact` | where it ended up: `code` (code in use), `shelf` (in the code, not used), `rule` (a rule we follow), `result` (results used or reported), `lesson` (only steered the next step), `unused`, `open` (still running) |
| `used_in` | ids of the products it fed |
| `impact_note` | one line: what it changed, or why it was not used |
| `project` | the project id in jobboard.toml whose fits it runs (its progress then shows on the card) |
| `jobs_prefix` | job-name prefix of its jobs; the board counts the running and waiting ones |
| `folder`, `report`, `session` | where it lives, a report URL, the Claude Code session that runs it |
| `raised_by`, `evidence` | discussions: `user` or `claude`, and a short quote with its date |

Batches of running jobs that no item describes still appear, as "New jobs" cards, until someone writes their item.
