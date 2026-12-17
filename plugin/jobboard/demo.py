"""A demo board with made-up jobs, fits and registry items, dated around today, so people can see the board
before pointing it at their own work. Uses the 'file:' scheduler, so it runs anywhere."""
import datetime as dt
import json
import os

from .util import NOW, iso

CONFIG = '''title = "Job Board (demo)"
cluster = "a made-up cluster"
scheduler = "file:jobs.json"
claude = true

[[queues]]
name = "normal"
core_limit = 128

[[queues]]
name = "long"
core_limit = 64

[[lines]]
id = "analysis"
name = "Data analysis"
match = ["analysis"]

[[lines]]
id = "methods"
name = "Methods and code"
match = ["methods"]

[[projects]]
id = "scan"
name = "Prior-width scan"
job_prefix = ["scan_"]
folder = "{home}/work/analysis/scan"
what = "One fit per prior width and live-point setting; the result is log Z."
session = "Prior-width scan"

  [projects.fits]
  glob = "runs/*/*"
  name = "{parent}/{name}"
  job = "scan_{parent}_{name}"
  group = "{parent}"
  label = "{name}"
  done = "DONE"
  stopped = "STOPPED"
  log = "run.log"
  progress = 'it (?P<done>\\d+)/(?P<total>\\d+) +logZ=(?P<value>[-0-9.]+)'
  value_label = "log Z"
  result_file = "result.json"
  result_key = "logZ"
  result_label = "log Z"
  show = ["logZ_err", "hours"]

[[projects]]
id = "bench"
name = "Sampler speed benchmark"
job_prefix = ["bench_"]
folder = "{home}/work/methods/bench"
what = "The new sampler settings against the old ones, on three data sets."

  [projects.fits]
  glob = "runs/*"
  name = "{name}"
  job = "bench_{name}"
  group = "data set"
  label = "{name}"
  done = "DONE"
  log = "run.log"
  progress = '(?P<percent>[0-9.]+) %'
  result_file = "result.json"
  result_key = "minutes"
  result_label = "minutes"

[[products]]
id = "prod-pipeline"
title = "The analysis pipeline"

[[products]]
id = "prod-paper"
title = "Paper draft"

[[links]]
project = "scan"
title = "Scan notes"
url = "https://example.org/scan-notes"
'''


def _day(d):
    return (NOW - dt.timedelta(days=d)).date().isoformat()


def _t(h):
    return iso(NOW - dt.timedelta(hours=h))


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)


def make(home):
    os.makedirs(home, exist_ok=True)
    _write(os.path.join(home, 'jobboard.toml'), CONFIG.replace('{home}', home.replace('\\', '/')))
    jobs = []
    scan = os.path.join(home, 'work/analysis/scan/runs')
    # width x live points; finished, running, waiting, one stopped without result, one paused on purpose
    plan = {('narrow', 'n64'): 'done', ('narrow', 'n128'): 'done', ('narrow', 'n256'): 'done',
            ('medium', 'n64'): 'done', ('medium', 'n128'): 'run', ('medium', 'n256'): 'run',
            ('wide', 'n64'): 'stop', ('wide', 'n128'): 'wait', ('wide', 'n256'): 'pause'}
    logz = {'narrow': -1203.4, 'medium': -1201.9, 'wide': -1202.6}
    for i, ((g, n), st) in enumerate(sorted(plan.items())):
        d = os.path.join(scan, g, n)
        os.makedirs(d, exist_ok=True)
        name = 'scan_%s_%s' % (g, n)
        if st in ('done', 'run', 'stop', 'pause'):
            it = {'done': 4000, 'run': 1500 + 600 * i % 2000, 'stop': 900, 'pause': 1200}[st]
            _write(os.path.join(d, 'run.log'), ''.join('it %d/4000  logZ=%.2f\n' % (k, logz[g] - 40 + 40 * k / 4000)
                                                       for k in range(100, it + 1, 100)))
        if st == 'done':
            _write(os.path.join(d, 'result.json'), json.dumps({'logZ': round(logz[g] + 0.1 * i, 2), 'logZ_err': 0.15,
                                                               'hours': round(2 + i * 0.4, 1)}))
            _write(os.path.join(d, 'DONE'), '')
        if st == 'pause':
            _write(os.path.join(d, 'STOPPED'), 'Paused to free cores for the medium runs; checkpoint kept.\n')
        if st == 'run':
            jobs.append({'job_id': str(81000 + i), 'name': name, 'state': 'running', 'queue': 'normal',
                         'host': 'node%02d' % (3 + i), 'slots': 8, 'submitted': _t(9 + i), 'started': _t(6 + i),
                         'hours_running': 6 + i, 'hours_waiting': 3, 'folder': d, 'cpu_eff': 91 - 3 * (i % 4),
                         'cpu_hours': round(8 * (6 + i) * (0.91 - 0.03 * (i % 4)), 1), 'run_hours': 6 + i})
        if st == 'wait':
            jobs.append({'job_id': str(81000 + i), 'name': name, 'state': 'waiting', 'queue': 'normal', 'host': None,
                         'slots': 8, 'submitted': _t(2), 'started': None, 'hours_running': None,
                         'hours_waiting': 2, 'folder': d})
    bench = os.path.join(home, 'work/methods/bench/runs')
    for i, (n, st) in enumerate([('A-old', 'done'), ('A-new', 'done'), ('B-old', 'done'), ('B-new', 'run'),
                                 ('C-old', 'run'), ('C-new', 'wait')]):
        d = os.path.join(bench, n)
        os.makedirs(d, exist_ok=True)
        if st != 'wait':
            _write(os.path.join(d, 'run.log'), 'started\n%d %%\n' % (100 if st == 'done' else 30 + 25 * i % 60))
        if st == 'done':
            _write(os.path.join(d, 'result.json'), json.dumps({'minutes': [41, 17, 58][i // 2] if 'old' in n else 22}))
            _write(os.path.join(d, 'DONE'), '')
        if st in ('run', 'wait'):
            jobs.append({'job_id': str(82000 + i), 'name': 'bench_' + n, 'state': 'running' if st == 'run' else 'waiting',
                         'queue': 'long', 'host': 'node%02d' % (20 + i) if st == 'run' else None, 'slots': 16,
                         'submitted': _t(5), 'started': _t(4) if st == 'run' else None,
                         'hours_running': 4 if st == 'run' else None, 'hours_waiting': 1 if st == 'run' else 5,
                         'folder': d, 'cpu_eff': (96 if 'new' in n else 62) if st == 'run' else None,
                         'cpu_hours': (61.4 if 'new' in n else 39.7) if st == 'run' else None,
                         'run_hours': 4 if st == 'run' else None})
    for k in range(3):                                         # jobs nobody has described yet
        jobs.append({'job_id': str(83000 + k), 'name': 'mock_%d' % k, 'state': 'running', 'queue': 'normal',
                     'host': 'node40', 'slots': 4, 'submitted': _t(1), 'started': _t(0.5), 'hours_running': 0.5,
                     'hours_waiting': 0.5, 'folder': os.path.join(home, 'work/analysis/mocks'), 'cpu_eff': 88 + k,
                     'cpu_hours': round(4 * 0.5 * (0.88 + k / 100), 1), 'run_hours': 0.5})
    _write(os.path.join(home, 'jobs.json'), json.dumps(jobs, indent=1))
    times = {}
    for i, ((g, n), st) in enumerate(sorted(plan.items())):
        t = {'submitted': _t(40 - 2 * i)}
        if st in ('done', 'run', 'stop'):
            t['started'] = _t(36 - 2 * i)
        if st == 'done':
            t['finished'] = _t(30 - 4 * i)
        times['scan/%s/%s' % (g, n)] = t
    for i, (n, st) in enumerate([('A-old', 'done'), ('A-new', 'done'), ('B-old', 'done'), ('B-new', 'run'),
                                 ('C-old', 'run'), ('C-new', 'wait')]):
        t = {'submitted': _t(14 - i)}
        if st != 'wait':
            t['started'] = _t(12 - i)
        if st == 'done':
            t['finished'] = _t(8 - 2 * i)
        times['bench/' + n] = t
    _write(os.path.join(home, 'out', 'fit_times.json'), json.dumps(times, indent=0))

    reg = os.path.join(home, 'registry')
    items = [
        {'id': 'sampler-v2', 'title': 'Sampler v2: vectorised likelihood', 'kind': 'code', 'line': 'methods',
         'status': 'done', 'start': _day(20), 'end': _day(18), 'question': 'Can the likelihood run on whole batches?',
         'outcome': 'Three times faster on the test set; merged.', 'impact': 'code', 'used_in': ['prod-pipeline'],
         'impact_note': 'Every fit since uses it.'},
        {'id': 'bench-speed', 'title': 'Sampler speed benchmark', 'kind': 'test', 'line': 'methods', 'status': 'running',
         'start': _day(1), 'parents': ['sampler-v2'], 'relation': 'measures the speed-up of v2 on real data sets',
         'question': 'Is the new setting faster on all three data sets at the same log Z?', 'project': 'bench',
         'jobs_prefix': 'bench_', 'used_in': ['prod-pipeline'], 'session': 'Sampler benchmark'},
        {'id': 'width-pilot', 'title': 'Pilot: prior width on one data set', 'kind': 'test', 'line': 'analysis',
         'status': 'done', 'start': _day(9), 'end': _day(6), 'parents': ['sampler-v2'],
         'question': 'Does log Z depend on the prior width?', 'outcome': 'Yes, by about 1.5: worth a full scan.',
         'impact': 'lesson'},
        {'id': 'width-scan', 'title': 'Prior-width scan', 'kind': 'test', 'line': 'analysis', 'status': 'running',
         'start': _day(3), 'parents': ['width-pilot'], 'relation': 'the full grid the pilot asked for',
         'question': 'Which prior width gives the highest log Z, at which live-point setting does it settle?',
         'project': 'scan', 'jobs_prefix': 'scan_', 'used_in': ['prod-paper'], 'session': 'Prior-width scan'},
        {'id': 'rule-128-live', 'title': 'Use at least 128 live points', 'kind': 'decision', 'line': 'analysis',
         'status': 'adopted', 'start': _day(6), 'end': _day(6), 'parents': ['width-pilot'],
         'outcome': 'Below 128 the pilot\'s log Z moved by more than its error.', 'impact': 'rule',
         'used_in': ['prod-pipeline']},
        {'id': 'd-resubmit-wide', 'title': 'Resubmit wide/n64 with a longer time limit?', 'kind': 'discussion',
         'line': 'analysis', 'status': 'waiting for you', 'start': _day(0), 'updated': _day(0), 'raised_by': 'claude',
         'parents': ['width-scan'], 'question': 'The fit hit the 24 h limit at 22 %; resubmit it on the long queue?',
         'evidence': '"Shall I resubmit wide/n64 on the long queue with 72 h?" (Claude, %s)' % _day(0),
         'session': 'Prior-width scan'},
        {'id': 'd-drop-old', 'title': 'Drop the old sampler from the pipeline?', 'kind': 'discussion', 'line': 'methods',
         'status': 'ongoing', 'start': _day(1), 'updated': _day(1), 'raised_by': 'user', 'parents': ['bench-speed'],
         'question': 'Remove the old code path once the benchmark is in?',
         'outcome': 'Agreed in principle; waiting for data set C.', 'evidence': '"If C agrees, drop it." (user)'},
        {'id': 'd-plot-style', 'title': 'Corner plots in the paper style', 'kind': 'discussion', 'line': 'analysis',
         'status': 'adopted', 'start': _day(5), 'updated': _day(4), 'raised_by': 'user', 'parents': ['width-pilot'],
         'outcome': 'Done; the plotting script uses the journal style.', 'used_in': ['prod-paper']},
        {'id': 'gpu-try', 'title': 'Likelihood on the GPU', 'kind': 'test', 'line': 'methods', 'status': 'parked',
         'start': _day(15), 'end': _day(12), 'parents': ['sampler-v2'], 'question': 'Is a GPU faster for our sizes?',
         'outcome': 'Only above 10^5 points; our data sets are smaller.', 'impact': 'unused'},
    ]
    for it in items:
        _write(os.path.join(reg, it['id'] + '.json'), json.dumps(it, indent=2) + '\n')
    _write(os.path.join(home, 'sessions.json'), json.dumps([
        {'title': 'Prior-width scan', 'state': 'needs_input', 'live': True, 'lastActivityAt': _t(0.2)},
        {'title': 'Sampler benchmark', 'state': 'idle', 'live': False, 'lastActivityAt': _t(20)}], indent=1))
