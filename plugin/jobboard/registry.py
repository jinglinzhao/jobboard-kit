"""The registry: tests, production runs, code changes, decisions and discussions, one JSON file per item.

<home>/registry/<id>.json holds one object (or a list). A file whose id is already known only changes the fields it
gives, so closing a test is a three-field file. See docs/registry.md for the fields and the status words.
"""
import datetime as dt
import glob
import json
import os
import re

from . import config
from .util import NOW, TZ, iso

KINDS = ('test', 'run', 'code', 'decision', 'discussion', 'product')
STATUS = {
    'discussion': ('waiting for you', 'ongoing', 'adopted', 'not adopted', 'cancelled'),
    'other': ('planned', 'running', 'waiting for you', 'done', 'adopted', 'not adopted', 'parked', 'dropped',
              'cancelled', 'in use'),
}
IMPACT = ('code', 'shelf', 'rule', 'result', 'lesson', 'unused', 'open')
LISTS = ('parents', 'used_in', 'source')


def prefix_of(name):
    """Job-name prefix that groups a batch: 'E4nc_DS6_0p' -> 'E4nc_', 'scan-12' -> 'scan-'."""
    m = re.match(r'^([A-Za-z][A-Za-z0-9]*?[_-])', name)
    return m.group(1) if m else re.sub(r'[0-9].*$', '', name) or name


def read(cfg):
    """[(file, item)] in file order: registry.json first (if any), then registry/*.json by name."""
    out, bad = [], []
    files = [os.path.join(cfg['home'], 'registry.json')]
    files += sorted(glob.glob(os.path.join(cfg['home'], cfg['registry'], '*.json')))
    for f in files:
        if not os.path.exists(f):
            continue
        try:
            with open(f) as fh:
                data = json.load(fh)
        except (OSError, ValueError) as e:
            bad.append((f, str(e)))
            continue
        for n in data if isinstance(data, list) else [data]:
            if isinstance(n, dict) and n.get('id'):
                out.append((f, n))
            else:
                bad.append((f, 'an item without an id'))
    return out, bad


def load(cfg, jobs):
    items, bad = read(cfg)
    for f, e in bad:
        print('skipped %s: %s' % (os.path.relpath(f, cfg['home']), e))
    tests, by_id = [], {}
    for p in cfg.get('products') or []:
        node = {'id': p['id'], 'title': p.get('title') or p['id'], 'kind': 'product', 'status': p.get('status', 'in use'),
                'line': p.get('line', 'other'), 'start': p.get('start')}
        tests.append(node)
        by_id[node['id']] = node
    for f, n in items:
        if n['id'] in by_id:
            by_id[n['id']].update(n)
            continue
        day = dt.datetime.fromtimestamp(os.path.getmtime(f), TZ).strftime('%Y-%m-%d')
        node = {'title': n['id'], 'line': config.line_of(cfg, n.get('folder')), 'kind': 'test', 'status': 'running',
                'start': day, 'end': None, 'parents': [], 'relation': None, 'question': None, 'outcome': None,
                'session': None, 'folder': None, 'report': None, 'jobs_prefix': None, 'project': None,
                'source': [os.path.relpath(f, cfg['home'])], 'impact': None, 'used_in': [], 'impact_note': None}
        node.update(n)
        tests.append(node)
        by_id[n['id']] = node
    for n in tests:
        n['live'] = n.get('project') or n.get('live')          # the page links an item to its project's fit counts
        if n.get('impact') is None and n.get('status') == 'running':
            n['impact'] = 'open'
    live = [j for j in jobs if j['state'] in ('running', 'waiting')]
    for n in tests:                                            # live job counts of items that are not closed
        pre = n.get('jobs_prefix')
        if pre and not n.get('end') and n.get('kind') != 'product':
            mine = [j for j in live if j['name'].startswith(pre)]
            n['jobs_running'] = sum(j['state'] == 'running' for j in mine)
            n['jobs_waiting'] = sum(j['state'] == 'waiting' for j in mine)
    # batches of live jobs that no item describes get an item of their own, so nothing runs unseen
    prefixes = [n['jobs_prefix'] for n in tests if n.get('jobs_prefix')]
    prefixes += [p for pr in cfg['projects'] for p in pr['job_prefix']]
    groups = {}
    for j in live:
        if not any(j['name'].startswith(p) for p in prefixes):
            groups.setdefault(prefix_of(j['name']), []).append(j)
    for pre, pj in sorted(groups.items()):
        folders = [j['folder'] for j in pj if j['folder']]
        cwd = max(set(folders), key=folders.count) if folders else None
        first = min((j['submitted'] for j in pj if j['submitted']), default=iso(NOW))
        tests.append({'id': 'auto-' + re.sub(r'[^A-Za-z0-9]', '', pre), 'title': 'New jobs ' + pre + '…',
                      'line': config.line_of(cfg, cwd), 'kind': 'test', 'status': 'running', 'start': first[:10],
                      'end': None, 'parents': [], 'relation': None, 'auto': True,
                      'question': 'Not described on the board yet: %d jobs named %s… from %s. Add a registry item '
                                  'that says what this tests and what it builds on.' % (len(pj), pre, cwd or '?'),
                      'outcome': None, 'session': None, 'folder': cwd, 'report': None, 'jobs_prefix': pre,
                      'live': None, 'source': [], 'impact': 'open', 'used_in': [], 'impact_note': None,
                      'jobs_running': sum(j['state'] == 'running' for j in pj),
                      'jobs_waiting': sum(j['state'] == 'waiting' for j in pj)})
    for n in tests:                                            # lists as comma-separated text (table cells stay plain)
        for k in LISTS:
            if isinstance(n.get(k), list):
                n[k] = ', '.join(n[k])
    return tests


DATE = re.compile(r'^\d{4}-\d\d-\d\d$')


def check(cfg):
    """Problems in the registry, as text lines (empty when all is well)."""
    items, bad = read(cfg)
    out = ['%s: %s' % (os.path.relpath(f, cfg['home']), e) for f, e in bad]
    merged = {p['id']: {'kind': 'product'} for p in cfg.get('products') or []}
    where = {}
    for f, n in items:
        merged.setdefault(n['id'], {}).update(n)
        where.setdefault(n['id'], os.path.relpath(f, cfg['home']))
    lines = {i for i, _ in config.lines(cfg)}
    projects = {p['id'] for p in cfg['projects']}
    for i, n in merged.items():
        if n.get('kind') == 'product' and i not in where:
            continue
        at = '%s (%s)' % (i, where.get(i, 'jobboard.toml'))
        kind = n.get('kind', 'test')
        if kind not in KINDS:
            out.append('%s: kind %r is not one of %s' % (at, kind, ', '.join(KINDS)))
        st = n.get('status')
        words = STATUS['discussion' if kind == 'discussion' else 'other']
        if st and st not in words:
            out.append('%s: status %r is not one of: %s' % (at, st, ', '.join(words)))
        if n.get('impact') and n['impact'] not in IMPACT:
            out.append('%s: impact %r is not one of %s' % (at, n['impact'], ', '.join(IMPACT)))
        if n.get('line') and n['line'] not in lines:
            out.append('%s: line %r is not in jobboard.toml [[lines]] (it gets a column of its own)' % (at, n['line']))
        if n.get('project') and n['project'] not in projects:
            out.append('%s: project %r is not in jobboard.toml [[projects]]' % (at, n['project']))
        for k in ('start', 'end', 'updated'):
            if n.get(k) and not DATE.match(str(n[k])):
                out.append('%s: %s should be YYYY-MM-DD, not %r' % (at, k, n[k]))
        for k in ('parents', 'used_in'):
            v = n.get(k) or []
            for q in [v] if isinstance(v, str) else v:
                if q and q not in merged:
                    out.append('%s: %s names %r, which is not in the registry' % (at, k, q))
        if not n.get('title'):
            out.append('%s: no title (the board shows the id instead)' % at)
    return out
