"""Reading jobboard.toml (or jobboard.json). Python 3.11 and newer read TOML with tomllib; older Python with the
small reader in minitoml.py.

The board folder ("home") holds the config, the registry folder and out/. It is found from, in order:
--home, $JOBBOARD_HOME, the current folder if it has a config, ~/jobboard.
"""
import getpass
import json
import os

try:
    import tomllib
except ImportError:                                  # Python < 3.11
    tomllib = None

from . import minitoml

NAMES = ('jobboard.toml', 'jobboard.json')

DEFAULTS = {
    'title': 'Job Board',
    'cluster': 'the cluster',
    'scheduler': 'lsf',            # lsf | slurm | pbs | none | file:<path to a JSON list of jobs>
    'scheduler_bin': None,         # folder of the scheduler's commands, when they are not on PATH (no login profile)
    'user': None,                  # whose jobs; default: the current user
    'registry': 'registry',        # folder of the tests and discussions, relative to home
    'sessions_file': 'sessions.json',
    'queues': [],                  # [{name, core_limit}]
    'lines': [],                   # [{id, name, match: [folder substrings]}]
    'projects': [],                # [{id, name, job_prefix: [..], folder, what, session, fits: {...}}]
    'links': [],                   # [{project, title, url}]
    'products': [],                # [{id, title}] places work ends up in (also allowed as registry items)
}


def find_home(arg=None):
    for cand in (arg, os.environ.get('JOBBOARD_HOME')):
        if cand:
            return os.path.abspath(os.path.expanduser(cand))
    if any(os.path.exists(n) for n in NAMES):
        return os.getcwd()
    return os.path.expanduser('~/jobboard')


def config_path(home):
    for n in NAMES:
        p = os.path.join(home, n)
        if os.path.exists(p):
            return p
    return None


def load(home):
    p = config_path(home)
    if p is None:
        raise SystemExit('No jobboard.toml in %s. Run "jobboard init" there first.' % home)
    if p.endswith('.toml'):
        try:
            if tomllib is not None:
                with open(p, 'rb') as f:
                    raw = tomllib.load(f)
            else:
                with open(p, encoding='utf-8') as f:
                    raw = minitoml.loads(f.read())
        except (ValueError, minitoml.TOMLError) as e:     # tomllib.TOMLDecodeError is a ValueError
            raise SystemExit('%s: %s' % (p, e))
    else:
        with open(p) as f:
            raw = json.load(f)
    cfg = dict(DEFAULTS)
    cfg.update(raw)
    cfg['home'] = home
    cfg['config_file'] = p
    cfg['user'] = cfg.get('user') or getpass.getuser()
    for pr in cfg['projects']:
        pre = pr.get('job_prefix') or []
        pr['job_prefix'] = [pre] if isinstance(pre, str) else list(pre)
        if pr.get('folder'):
            pr['folder'] = os.path.expanduser(pr['folder'])
    return cfg


def lines(cfg):
    """[(id, name)] of the lines of work, always ending with 'other' and 'new' (jobs nobody has described yet)."""
    out = [(l['id'], l.get('name') or l['id']) for l in cfg['lines']]
    ids = {i for i, _ in out}
    for i, n in (('other', 'Other work'), ('new', 'New, not described yet')):
        if i not in ids:
            out.append((i, n))
    return out


def line_of(cfg, folder):
    f = folder or ''
    for l in cfg['lines']:
        if any(m and m in f for m in l.get('match') or []):
            return l['id']
    return 'new'
