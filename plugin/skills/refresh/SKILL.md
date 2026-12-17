---
name: refresh
description: Refresh the Job Board - read the cluster's jobs, the fit folders and the registry, rebuild the page, and update the shared copy (an HTML file or a claude.ai dashboard artifact). Use when the user asks to refresh or update their job board, or from a loop (/loop 10m /jobboard:refresh).
argument-hint: "[board folder]"
---

# Refresh the Job Board

JB = `python3 "${CLAUDE_PLUGIN_ROOT}/bin/jobboard" --home <folder>`; the folder is the argument, else
`$JOBBOARD_HOME`, else the one named in `CLAUDE.md` under "Job Board", else `~/jobboard`.
Never change the page's code, the registry items of other sessions' work, or any job during a refresh.

1. **Sessions (Claude Code only, optional)**: if `jobboard.toml` has `claude = true` and you have a tool that
   lists the user's Claude Code sessions, write `<folder>/sessions.json` as a list of
   `{"title", "state", "live", "lastActivityAt"}`, leaving side chats out.
2. **Collect**: `JB collect`. It prints the snapshot time, fits that stopped without a result, fits stopped on
   purpose, job prefixes no project matches, and the discussions waiting for the user.
   If it names job prefixes of no project, find out what those jobs are (their folder, the registry, the
   session that submitted them). When they are a new run of a followed test, add a `[[projects]]` entry for
   them (above the old run, see `docs/fits.md`) or tell the user you could not place them; do not call a
   refresh complete while a new run is shown only as a "New jobs" card.
3. **Update the page**:
   - *File*: `JB static` (or `JB static --fetch` if the board is served from a web folder that holds
     `out/snapshot.json`). Copy `out/board.html` where the user publishes it, if they set that up.
   - *claude.ai dashboard artifact* (the user gave you its URL, or it is noted in `<folder>/ARTIFACT`):
     a. upload `out/snapshot.json` to the artifact as an asset; note its `/_blob/<id>` url;
     b. `JB store /_blob/<id>`: writes `out/store/ds_<name>.json` for the data sets `jobs`, `fits`, `timeline`,
        `projects`, `queues`, `links`, `sessions`, `tests`, and `out/store/index.json` (the page);
     c. update each `datasets/<name>` document with `{"source": {"url": "/_blob/<id>"}, "updated": {"at":
        <snapshot time>}}` in one batch, each pinned to the version you last saw (on a conflict, list the
        datasets collection and retry once); update `files/index.html` from `out/store/index.json` only when
        `jobboard.toml` or the plugin changed since the last refresh (compare with `out/store/index.sha256`);
     d. delete the previous snapshot asset.
   - *First time on claude.ai*: create the artifact from the Dashboard artifact type (Artifact quickstart,
     intent "other") and follow the type's instructions; the page is `out/index.html` (`JB page`) and the data sets
     are the documents above. Save the artifact URL in `<folder>/ARTIFACT`.
4. **Report in one line**: the snapshot time, fits that stopped without a result, jobs of no project, and
   anything newly waiting for the user. If a step failed, say which.
