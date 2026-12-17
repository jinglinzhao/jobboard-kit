"""Fits (or any unit of work that leaves a folder): one row per folder matched by a project's [projects.fits] glob.

A fit's state comes from marker files and its job:
    finished       the `done` file exists
    results        the `results` file exists and the job is still alive (sampling over, results being written)
    running        its job runs
    waiting        its job waits in the queue
    stopped        it started (its `started` file or log exists) but has no job and no `done` file, or its `stopped`
                   file exists (stopped on purpose: the file's text is the reason, shown as stop_reason)
    not submitted  none of the above
Progress, a live value and the phase come from the last match of the `progress` regex in the log's tail; the final
result comes from `result_file` (JSON). See docs/fits.md.
"""
import glob
import json
import os
import re

from .util import NOW, iso, mtime, tail


def _fmt(tpl, path, root):
    rel = os.path.relpath(path, root)
    return tpl.format(name=os.path.basename(path), parent=os.path.basename(os.path.dirname(path)), rel=rel)


def _get(d, key):
    for k in key.split('.'):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def project_fits(pr, jobs_by_name, times):
    spec = pr.get('fits')
    if not spec or not pr.get('folder'):
        return []
    root = pr['folder']
    rx = re.compile(spec['progress']) if spec.get('progress') else None
    rows = []
    for path in sorted(glob.glob(os.path.join(root, spec.get('glob', '*')))):
        if not os.path.isdir(path):
            continue
        fit = _fmt(spec.get('name', '{rel}'), path, root)
        job = jobs_by_name.get(_fmt(spec['job'], path, root)) if spec.get('job') else None
        alive = job['state'] if job and job['state'] in ('running', 'waiting') else None
        done = mtime(os.path.join(path, spec.get('done', 'DONE')))
        res = mtime(os.path.join(path, spec['results'])) if spec.get('results') else None
        log = os.path.join(path, spec['log']) if spec.get('log') else None
        started_file = os.path.join(path, spec['started']) if spec.get('started') else log
        started = bool(started_file and os.path.exists(started_file))
        stop_file = os.path.join(path, spec['stopped']) if spec.get('stopped') else None
        stop_reason = None
        if stop_file and os.path.exists(stop_file) and not done and not alive:
            try:
                with open(stop_file, errors='replace') as f:
                    stop_reason = ' '.join(f.read(2000).split())[:300]
            except OSError:
                stop_reason = ''
        if done:
            state, phase = 'finished', 'done'
        elif stop_reason is not None:
            state, phase = 'stopped', 'stopped on purpose'
        elif res:
            state, phase = ('results', 'writing results') if alive else ('stopped', 'sampled, no results')
        elif alive == 'running':
            state, phase = 'running', 'running'
        elif alive == 'waiting':
            state, phase = 'waiting', 'in queue'
        elif started:
            state, phase = 'stopped', 'ended without result'
        else:
            state, phase = 'not submitted', 'not submitted'
        progress = value = None
        if rx and log and state in ('running', 'results', 'stopped'):
            m = None
            for m in rx.finditer(tail(log)):
                pass
            if m:
                g = m.groupdict()
                if g.get('phase') and state == 'running':
                    phase = g['phase'].strip()
                if _num(g.get('done')) is not None and _num(g.get('total')):
                    progress = min(1.0, _num(g['done']) / _num(g['total']))
                elif _num(g.get('percent')) is not None:
                    progress = min(1.0, _num(g['percent']) / 100.0)
                value = _num(g.get('value'))
        result, values = None, []
        rf = os.path.join(path, spec['result_file']) if spec.get('result_file') else None
        if rf and os.path.exists(rf):
            try:
                with open(rf) as f:
                    r = json.load(f)
                if spec.get('result_key'):
                    result = _get(r, spec['result_key'])
                for k in spec.get('show') or []:
                    v = _get(r, k)
                    if v is not None:
                        values.append([k, v if isinstance(v, str) else json.dumps(v)])
            except (OSError, ValueError):
                values.append(['result file', 'unreadable'])
        # remember when each fit was first seen waiting, running and finished, for the timeline
        key = pr['id'] + '/' + fit
        t = times.setdefault(key, {})
        if job and job.get('submitted'):
            t.setdefault('submitted', job['submitted'])
        if job and job.get('started') and alive == 'running':
            t.setdefault('started', job['started'])
        if done:
            t.setdefault('finished', iso(done))
        rows.append({'project': pr['id'], 'fit': fit, 'group': _fmt(spec.get('group', '{parent}'), path, root),
                     'label': _fmt(spec.get('label', '{name}'), path, root), 'state': state, 'phase': phase,
                     'progress': None if progress is None else round(progress, 4), 'value_now': value,
                     'value_label': spec.get('value_label') or spec.get('result_label'),
                     'result': result, 'result_label': spec.get('result_label') or spec.get('result_key'),
                     'values': values,
                     'job_id': (job or {}).get('job_id'), 'queue': (job or {}).get('queue'),
                     'host': (job or {}).get('host'), 'cores': (job or {}).get('slots'),
                     'submitted': t.get('submitted'), 'started': t.get('started'), 'finished': t.get('finished'),
                     'hours_running': (job or {}).get('hours_running') if alive == 'running' else None,
                     'cpu_hours': (job or {}).get('cpu_hours') if alive == 'running' else None,
                     'stop_reason': stop_reason,
                     'folder': path})
    return rows


def timeline(rows):
    """Waiting, running and finished fits at each submit, start and finish time."""
    ev = []
    for r in rows:
        if r['submitted']:
            ev.append((r['submitted'], 'waiting', +1))
        if r['started']:
            if r['submitted']:
                ev.append((r['started'], 'waiting', -1))
            ev.append((r['started'], 'running', +1))
        if r['finished']:
            if r['started']:
                ev.append((r['finished'], 'running', -1))
            elif r['submitted']:
                ev.append((r['finished'], 'waiting', -1))
            ev.append((r['finished'], 'finished', +1))
    ev.sort()
    n = {'waiting': 0, 'running': 0, 'finished': 0}
    out = []
    for t, k, d in ev:
        n[k] = max(0, n[k] + d)
        if out and out[-1]['t'] == t:
            out[-1].update(n)
        else:
            out.append(dict(t=t, **n))
    if out:
        out.append(dict(t=iso(NOW), **n))
    return out
