"""The user's batch jobs, read from the scheduler. Each job becomes one dict:

    job_id, name, state ('running' | 'waiting' | other words in lower case), queue, host, slots,
    submitted, started (ISO times), hours_running, hours_waiting, folder (working directory),
    cpu_eff (CPU time used / (run time x cores), in %), cpu_hours, run_hours

CPU efficiency comes from LSF and PBS Pro; squeue does not report CPU time, so Slurm jobs show none.

Supported: lsf (bjobs -json), slurm (squeue), pbs (PBS Pro: qstat -f -F json), none, and file:<path> (a JSON list of
jobs in the format above, for tests, demos, or a scheduler you read with your own script).
"""
import datetime as dt
import json
import os
import re
import subprocess

from .util import NOW, TZ, hours, iso


BIN = None   # jobboard.toml scheduler_bin: the folder of bjobs / squeue / qstat, when the shell has no scheduler profile


def _run(cmd):
    env = None
    if BIN:
        env = dict(os.environ, PATH=os.path.expanduser(BIN) + os.pathsep + os.environ.get('PATH', ''))
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=90, env=env)
    except FileNotFoundError:
        raise SystemExit('%s not found: is the scheduler set right in jobboard.toml (scheduler = ...)? If the command '
                         'works in your login shell but not here, set scheduler_bin to its folder (run: dirname $(which '
                         '%s) in the login shell).' % (cmd[0], cmd[0]))
    if res.returncode != 0 and not res.stdout.strip():
        msg = (res.stderr or '').strip()
        if re.search(r'no (unfinished )?job found|No jobs', msg, re.I):
            return ''
        raise SystemExit('%s failed: %s' % (' '.join(cmd), msg[:400]))
    return res.stdout


def secs(s):
    """Seconds from a scheduler time: HH:MM:SS (hours may pass 99) or 'N second(s)'."""
    s = str(s or '').strip()
    m = re.match(r'^(\d+):(\d+):(\d+)', s)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    m = re.match(r'^([\d.]+)\s*sec', s)
    return float(m.group(1)) if m else None


def _finish(job):
    s, r = job.get('_submit'), job.get('_start')
    job['submitted'], job['started'] = iso(s), iso(r)
    job['hours_running'] = hours(r, NOW) if job['state'] == 'running' and r else None
    job['hours_waiting'] = hours(s, r or NOW) if s else None
    # CPU efficiency: CPU time over run time times cores, once a job has run for ten minutes
    cpu, run, n = job.get('_cpu_s'), job.get('_run_s'), job.get('slots')
    job['cpu_eff'] = round(100.0 * cpu / (run * n)) if cpu is not None and run and run >= 600 and n else None
    job['cpu_hours'] = round(cpu / 3600.0, 1) if cpu is not None else None
    job['run_hours'] = round(run / 3600.0, 1) if run else None
    for k in ('_submit', '_start', '_cpu_s', '_run_s'):
        job.pop(k, None)
    return job


# ---------------------------------------------------------------- LSF
def parse_lsf(text):
    recs = json.loads(text).get('RECORDS', []) if text.strip() else []

    def t(s):
        s = re.sub(r'\s+[A-Z]$', '', (s or '').strip())      # LSF appends E or L (estimated, late)
        try:
            return dt.datetime.strptime(re.sub(r'\s+', ' ', s), '%b %d %H:%M:%S %Y').replace(tzinfo=TZ)
        except ValueError:
            return None
    out = []
    for r in recs:
        host = (r.get('EXEC_HOST') or '').split(':')[0]
        host = host.split('*')[-1] if host and host != '-' else None
        out.append(_finish({'job_id': r.get('JOBID'), 'name': r.get('JOB_NAME', ''),
                            'state': {'RUN': 'running', 'PEND': 'waiting'}.get(r.get('STAT'), (r.get('STAT') or '').lower()),
                            'queue': r.get('QUEUE'), 'host': host, 'slots': int(r.get('NALLOC_SLOT') or 0) or None,
                            '_submit': t(r.get('SUBMIT_TIME')), '_start': t(r.get('START_TIME')),
                            '_cpu_s': secs(r.get('CPU_USED')), '_run_s': secs(r.get('RUN_TIME')),
                            'folder': r.get('SUB_CWD')}))
    return out


def lsf(user):
    fields = 'jobid stat queue job_name exec_host nalloc_slot submit_time start_time run_time cpu_used sub_cwd'
    return parse_lsf(_run(['bjobs', '-u', user, '-json', '-o', fields]))


# ---------------------------------------------------------------- Slurm
SLURM_FMT = '%i\t%T\t%P\t%N\t%C\t%V\t%S\t%Z\t%j'      # job name last: it may hold anything but a tab


def parse_slurm(text):
    def t(s):
        try:
            return dt.datetime.strptime(s.strip(), '%Y-%m-%dT%H:%M:%S').replace(tzinfo=TZ)
        except ValueError:
            return None
    out = []
    for line in text.splitlines():
        p = line.split('\t', 8)
        if len(p) < 9:
            continue
        st = p[1].strip().upper()
        out.append(_finish({'job_id': p[0].strip(), 'name': p[8].strip(),
                            'state': {'RUNNING': 'running', 'PENDING': 'waiting'}.get(st, st.lower()),
                            'queue': p[2].strip() or None, 'host': (p[3].strip() or None) if st == 'RUNNING' else None,
                            'slots': int(p[4]) if p[4].strip().isdigit() else None,
                            '_submit': t(p[5]), '_start': t(p[6]) if st == 'RUNNING' else None,
                            'folder': p[7].strip() or None}))
    return out


def slurm(user):
    return parse_slurm(_run(['squeue', '-h', '-u', user, '-o', SLURM_FMT]))


# ---------------------------------------------------------------- PBS Pro
def parse_pbs(text, user):
    data = json.loads(text) if text.strip() else {}

    def t(s):
        try:
            return dt.datetime.strptime(re.sub(r'\s+', ' ', (s or '').strip()), '%a %b %d %H:%M:%S %Y').replace(tzinfo=TZ)
        except ValueError:
            return None
    out = []
    for jid, j in (data.get('Jobs') or {}).items():
        if user and not str(j.get('Job_Owner', '')).startswith(user + '@'):
            continue
        st = j.get('job_state', '')
        host = (j.get('exec_host') or '').split('/')[0] or None
        out.append(_finish({'job_id': jid.split('.')[0], 'name': j.get('Job_Name', ''),
                            'state': {'R': 'running', 'Q': 'waiting', 'H': 'held', 'E': 'exiting'}.get(st, st.lower()),
                            'queue': j.get('queue'), 'host': host,
                            'slots': int((j.get('Resource_List') or {}).get('ncpus') or 0) or None,
                            '_submit': t(j.get('qtime')), '_start': t(j.get('stime')),
                            '_cpu_s': secs((j.get('resources_used') or {}).get('cput')),
                            '_run_s': secs((j.get('resources_used') or {}).get('walltime')),
                            'folder': (j.get('Variable_List') or {}).get('PBS_O_WORKDIR')}))
    return out


def pbs(user):
    return parse_pbs(_run(['qstat', '-f', '-F', 'json']), user)


# ----------------------------------------------------------------
def read_file(path):
    with open(path) as f:
        jobs = json.load(f)
    for j in jobs:
        for k in ('job_id', 'name', 'state', 'queue', 'host', 'slots', 'submitted', 'started', 'hours_running',
                  'hours_waiting', 'folder', 'cpu_eff', 'cpu_hours', 'run_hours'):
            j.setdefault(k, None)
    return jobs


def jobs(cfg):
    global BIN
    BIN = cfg.get('scheduler_bin')
    s = cfg['scheduler']
    if s == 'lsf':
        return lsf(cfg['user'])
    if s == 'slurm':
        return slurm(cfg['user'])
    if s == 'pbs':
        return pbs(cfg['user'])
    if s == 'none':
        return []
    if s.startswith('file:'):
        return read_file(os.path.join(cfg['home'], os.path.expanduser(s[5:])))
    raise SystemExit('Unknown scheduler %r in jobboard.toml: use lsf, slurm, pbs, none or file:<path>.' % s)


WORDS = {'lsf': 'LSF', 'slurm': 'Slurm', 'pbs': 'PBS', 'none': 'no scheduler'}


def word(cfg):
    s = cfg['scheduler']
    return WORDS.get(s, 'jobs file' if s.startswith('file:') else s)
