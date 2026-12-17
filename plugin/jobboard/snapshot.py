"""collect: one snapshot of the board, written to <home>/out/snapshot.json.

Reads only: one scheduler call, the fit folders named in jobboard.toml, the registry, and sessions.json (the
Claude Code session list, written by the refresh skill when the board is refreshed from Claude; optional).
"""
import json
import os
import re

from . import config, fits, registry, schedulers
from .util import NOW, iso


def collect(cfg, write=True):
    jobs = schedulers.jobs(cfg)
    for j in jobs:
        j['project'] = next((p['id'] for p in cfg['projects'] if any(j['name'].startswith(x) for x in p['job_prefix'])),
                            'other')
    by_name = {}
    for j in jobs:                                   # a running job wins over a waiting one of the same name
        if j['name'] not in by_name or j['state'] == 'running':
            by_name[j['name']] = j

    out_dir = os.path.join(cfg['home'], 'out')
    os.makedirs(out_dir, exist_ok=True)
    times_file = os.path.join(out_dir, 'fit_times.json')
    try:
        with open(times_file) as f:
            times = json.load(f)
    except (OSError, ValueError):
        times = {}
    rows = []
    for pr in cfg['projects']:
        rows += fits.project_fits(pr, by_name, times)

    sessions = []
    sp = os.path.join(cfg['home'], cfg['sessions_file'])
    if os.path.exists(sp):
        try:
            with open(sp) as f:
                for s in json.load(f):
                    sessions.append({'session': s.get('title'), 'state': s.get('state'),
                                     'open_in_app': bool(s.get('live')), 'last_activity': s.get('lastActivityAt'),
                                     'projects': ', '.join(p['name'] for p in cfg['projects']
                                                           if p.get('session') == s.get('title')) or None})
        except (OSError, ValueError) as e:
            print('skipped %s: %s' % (cfg['sessions_file'], e))

    def counts(pid, name, what, folder, session, pj, pf):
        return {'project_id': pid, 'project': name, 'session': session, 'what': what, 'folder': folder,
                'jobs_running': sum(j['state'] == 'running' for j in pj),
                'jobs_waiting': sum(j['state'] == 'waiting' for j in pj),
                'slots_running': sum(j['slots'] or 0 for j in pj if j['state'] == 'running'),
                'fits_total': len(pf) or None,
                'fits_finished': sum(f['state'] == 'finished' for f in pf) if pf else None,
                'fits_running': sum(f['state'] in ('running', 'results') for f in pf) if pf else None,
                'fits_waiting': sum(f['state'] in ('waiting', 'not submitted') for f in pf) if pf else None,
                'fits_stopped': sum(f['state'] == 'stopped' for f in pf) if pf else None}
    projects = [counts(p['id'], p.get('name') or p['id'], p.get('what'), p.get('folder'), p.get('session'),
                       [j for j in jobs if j['project'] == p['id']], [f for f in rows if f['project'] == p['id']])
                for p in cfg['projects']]
    groups = {}                                      # jobs of no project: one card per job-name prefix
    for j in jobs:
        if j['project'] == 'other':
            groups.setdefault(registry.prefix_of(j['name']), []).append(j)
    for pre, pj in sorted(groups.items()):
        folders = [j['folder'] for j in pj if j['folder']]
        projects.append(counts('new-' + re.sub(r'[^A-Za-z0-9]', '', pre), 'New jobs: ' + pre + '…',
                               'Not in jobboard.toml yet: found by job name.',
                               max(set(folders), key=folders.count) if folders else None, None, pj, []))

    limits = {q['name']: q.get('core_limit') for q in cfg['queues']}
    for j in jobs:
        if j['queue'] and j['queue'] not in limits:
            limits[j['queue']] = None
    queues = [{'queue': q, 'slot_limit': lim,
               'slots_running': sum(j['slots'] or 0 for j in jobs if j['queue'] == q and j['state'] == 'running'),
               'jobs_running': sum(j['queue'] == q and j['state'] == 'running' for j in jobs),
               'jobs_waiting': sum(j['queue'] == q and j['state'] == 'waiting' for j in jobs)}
              for q, lim in limits.items()]

    tests = registry.load(cfg, jobs)
    snap = {'generated': iso(NOW), 'board': board_info(cfg), 'jobs': jobs, 'fits': rows,
            'timeline': fits.timeline(rows), 'projects': projects, 'queues': queues, 'tests': tests,
            'links': [{'project_id': l.get('project'), 'title': l['title'], 'url': l['url']} for l in cfg['links']],
            'sessions': sessions,
            'meta': [{'label': 'Made', 'value': iso(NOW)},
                     {'label': 'Read', 'value': '%s job list; the fit folders of %d projects; %d registry items'
                      % (schedulers.word(cfg), sum(1 for p in cfg['projects'] if p.get('fits')), len(tests))}]}
    if write:
        with open(times_file, 'w') as f:
            json.dump(times, f, indent=0)
        with open(os.path.join(out_dir, 'snapshot.json'), 'w') as f:
            json.dump(snap, f, indent=0, allow_nan=False)
    return snap


def board_info(cfg):
    """What the page needs to know about this board (its words and columns), also built into the page."""
    return {'title': cfg['title'], 'cluster': cfg['cluster'], 'scheduler': schedulers.word(cfg),
            'lines': [list(x) for x in config.lines(cfg)],
            'claude': bool(cfg.get('claude', True))}


def report(snap):
    stopped = [f['project'] + '/' + f['fit'] for f in snap['fits'] if f['state'] == 'stopped' and f.get('stop_reason') is None]
    paused = [f['project'] + '/' + f['fit'] for f in snap['fits'] if f['state'] == 'stopped' and f.get('stop_reason') is not None]
    waiting = [t['title'] for t in snap['tests'] if str(t.get('status', '')).lower() == 'waiting for you']
    unmapped = [p['project'] for p in snap['projects'] if str(p.get('project_id', '')).startswith('new-')]
    return ('snapshot %s: jobs %d, fits %d, registry items %d\nstopped without result: %s\nstopped on purpose: %s\n'
            'jobs of no project: %s\nwaiting for you: %s' % (
                snap['generated'], len(snap['jobs']), len(snap['fits']), len(snap['tests']),
                ', '.join(stopped) or 'none', '%d fit(s)' % len(paused) if paused else 'none',
                ', '.join(unmapped) or 'none', '; '.join(waiting) or 'nothing'))
