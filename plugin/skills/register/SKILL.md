---
name: register
description: Keep the Job Board's registry true. Use whenever you submit a batch of cluster jobs (sbatch, bsub, qsub), finish, adopt or drop a test or production run, commit a code change later work depends on, or leave the user a decision or question that changes what happens next - and when such a decision is answered. Writes one small JSON file per item in the board's registry folder.
argument-hint: "[what to register]"
---

# Register work on the Job Board

The board folder is `$JOBBOARD_HOME`, or the folder named in `CLAUDE.md` under "Job Board", or `~/jobboard`.
Its `registry/README.md` (also `${CLAUDE_PLUGIN_ROOT}/docs/registry.md`) has every field. The point: the user sees on one page what runs, what waits for them,
and what led to what, without reading the sessions. An item that is not registered is invisible; an item whose
status is stale misleads. Keep both true.

## When

| moment | what to write |
|---|---|
| you submit a batch of jobs | a new item: `kind` `test` or `run`, `status` `running`, `jobs_prefix` = the batch's job-name prefix (give every batch its own), `question`, `parents` (what it builds on), `folder`, `session` |
| it finishes, is taken up, or is dropped | update the item: `status` (`done`, `adopted`, `parked`, `dropped`), `end`, `outcome`, `impact`, `used_in`, `impact_note` |
| you stop or pause fits on purpose | update the item (`parked` or `dropped`, `outcome` = why), and if its project names a `stopped` file in `[projects.fits]`, write that file in each stopped fit's folder with one line on why |
| you start a new run of a test (new settings, redo folder, new job prefix) | a new item for the new run (`parents` = the old run), and a new `[[projects]]` entry above the old one so its fits get their own tab |
| you commit a code change, or the user decides something later work depends on | a `code` or `decision` item |
| you leave the user a choice, an approval or a question that changes what happens next, or take on a task you will not finish this turn | a `discussion` with `status` `waiting for you` (or `ongoing`), `raised_by`, `parents` = the test it is about, `evidence` = a short quote with its date |
| the user answers, or it is done or dropped | update the discussion: `adopted`, `not adopted` or `cancelled`, plus `outcome` and `updated` |

## How

- One file per item: `registry/<id>.json` (short kebab-case id). To change an item, write only the fields that
  change, with its `id`, in the same file or a new one; the board merges by id. To start one from a template:
  `python3 "${CLAUDE_PLUGIN_ROOT}/bin/jobboard" --home <folder> new <id> --kind test|discussion|...`.
- Dates as `YYYY-MM-DD`. Status words exactly as in the README (the board sorts by them).
- Run `python3 "${CLAUDE_PLUGIN_ROOT}/bin/jobboard" --home <folder> check` after writing; fix what it reports.
- Mention the item you wrote or updated in one line of your reply to the user.
- Never write secrets, passwords, tokens or email addresses into an item: the page shows every field.
