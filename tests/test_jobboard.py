"""python3 -m unittest discover -s tests"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'plugin'))

from jobboard import build, config, demo, minitoml, registry, schedulers, snapshot  # noqa: E402

try:
    import tomllib
except ImportError:                                   # Python < 3.11
    tomllib = None

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'data', 'tricky.toml'), encoding='utf-8') as _f:
    TRICKY = _f.read()
TRICKY_EXPECTED = {
    'title': 'Job "Board" \u00e9', 'n': 1000, 'f': -2500.0, 'h': 255, 'yes': True, 'path': r'C:\no\escape',
    'arr': ['a', 'b', 'c'], 'nested': [[1, 2], [3]], 'inline': {'a': 1, 'b': {'c': 'x'}},
    'ml': 'line1 still line1\nline2', 'lit': r'raw\n', 'quoted key': 1, 'a': {'b': {'c': 2}},
    'progress': r'it (?P<done>\d+)/(?P<total>\d+) .*logZ=(?P<value>[-0-9.]+)',
    'projects': [{'id': 'p1', 'fits': {'glob': 'runs/*'}}, {'id': 'p2'}], 'tbl': {'x': 1, 'sub': {'y': []}}}


class MiniToml(unittest.TestCase):
    """The built-in TOML reader (used on Python < 3.11) must read what tomllib reads."""

    def texts(self):
        out = [TRICKY, demo.CONFIG.replace('{home}', '/home/someone/board')]
        with open(os.path.join(HERE, '..', 'plugin', 'jobboard', 'templates', 'jobboard.toml')) as f:
            out.append(f.read())
        with open(os.path.join(HERE, '..', 'plugin', 'docs', 'fits.md')) as f:
            out.append(f.read().split('```toml')[1].split('```')[0])
        return out

    def test_expected(self):
        self.assertEqual(minitoml.loads(TRICKY), TRICKY_EXPECTED)

    def test_same_as_tomllib(self):
        if tomllib is None:
            self.skipTest('no tomllib before Python 3.11')
        for text in self.texts():
            self.assertEqual(minitoml.loads(text), tomllib.loads(text))

    def test_errors(self):
        for text, word in (('a = 2026-12-10\n', 'line 1: dates'), ('a = "open\n', 'line 1: a string'),
                           ('x = 1\nx = 2\n', "line 2: 'x' is set twice"), ('[t]\na = 1 b\n', 'line 2')):
            with self.assertRaises(minitoml.TOMLError) as e:
                minitoml.loads(text)
            self.assertIn(word, str(e.exception))


class Schedulers(unittest.TestCase):
    def test_lsf(self):
        text = json.dumps({'RECORDS': [
            {'JOBID': '1', 'STAT': 'RUN', 'QUEUE': 'hpc', 'JOB_NAME': 'scan_a', 'EXEC_HOST': '8*n-62-1',
             'NALLOC_SLOT': '8', 'SUBMIT_TIME': 'Dec  9 10:00:00 2026', 'START_TIME': 'Dec  9 11:00:00 2026 L',
             'RUN_TIME': '10:00:00', 'CPU_USED': '72:00:00', 'SUB_CWD': '/w'},
            {'JOBID': '2', 'STAT': 'PEND', 'QUEUE': 'hpc', 'JOB_NAME': 'scan_b', 'EXEC_HOST': '-',
             'NALLOC_SLOT': '', 'SUBMIT_TIME': 'Dec  9 10:00:00 2026', 'START_TIME': '-', 'SUB_CWD': '/w'}]})
        a, b = schedulers.parse_lsf(text)
        self.assertEqual((a['state'], a['host'], a['slots']), ('running', 'n-62-1', 8))
        self.assertEqual(a['hours_waiting'], 1.0)
        self.assertEqual((a['cpu_eff'], a['cpu_hours'], a['run_hours']), (90, 72.0, 10.0))
        self.assertEqual((b['state'], b['host'], b['started'], b['cpu_eff']), ('waiting', None, None, None))
        self.assertEqual((schedulers.secs('125:30:00'), schedulers.secs('42 second(s)'), schedulers.secs('-')),
                         (451800, 42.0, None))

    def test_slurm(self):
        text = ('11\tRUNNING\tnormal\tnode3\t16\t2026-12-09T10:00:00\t2026-12-09T10:30:00\t/w\tfit A|1\n'
                '12\tPENDING\tnormal\t\t4\t2026-12-09T10:00:00\tN/A\t/w\tfit_B\n')
        a, b = schedulers.parse_slurm(text)
        self.assertEqual((a['name'], a['state'], a['slots'], a['host']), ('fit A|1', 'running', 16, 'node3'))
        self.assertEqual(a['hours_waiting'], 0.5)
        self.assertEqual((b['state'], b['started'], b['host']), ('waiting', None, None))

    def test_pbs(self):
        text = json.dumps({'Jobs': {
            '7.srv': {'Job_Name': 'x_1', 'Job_Owner': 'me@login', 'job_state': 'R', 'queue': 'workq',
                      'exec_host': 'cn1/0*4', 'Resource_List': {'ncpus': 4}, 'qtime': 'Wed Dec  9 10:00:00 2026',
                      'stime': 'Wed Dec  9 10:06:00 2026', 'Variable_List': {'PBS_O_WORKDIR': '/w'},
                      'resources_used': {'cput': '03:00:00', 'walltime': '01:00:00'}},
            '8.srv': {'Job_Name': 'y', 'Job_Owner': 'other@login', 'job_state': 'Q'}}})
        jobs = schedulers.parse_pbs(text, 'me')
        self.assertEqual(len(jobs), 1)
        self.assertEqual((jobs[0]['job_id'], jobs[0]['host'], jobs[0]['slots'], jobs[0]['hours_waiting']),
                         ('7', 'cn1', 4, 0.1))
        self.assertEqual(jobs[0]['cpu_eff'], 75)


class Board(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix='jobboard-test-')
        demo.make(self.home)
        self.cfg = config.load(self.home)

    def tearDown(self):
        shutil.rmtree(self.home)

    def test_collect(self):
        snap = snapshot.collect(self.cfg)
        states = {(f['project'], f['fit']): f['state'] for f in snap['fits']}
        self.assertEqual(states[('scan', 'narrow/n64')], 'finished')
        self.assertEqual(states[('scan', 'medium/n128')], 'running')
        self.assertEqual(states[('scan', 'wide/n128')], 'waiting')
        self.assertEqual(states[('scan', 'wide/n64')], 'stopped')
        self.assertEqual(states[('scan', 'wide/n256')], 'stopped')
        reason = {(f['project'], f['fit']): f.get('stop_reason') for f in snap['fits']}
        self.assertIsNone(reason[('scan', 'wide/n64')])
        self.assertIn('checkpoint kept', reason[('scan', 'wide/n256')])
        run = next(f for f in snap['fits'] if f['fit'] == 'medium/n128')
        self.assertTrue(0 < run['progress'] < 1 and run['value_now'] is not None)
        done = next(f for f in snap['fits'] if f['fit'] == 'narrow/n64')
        self.assertIsInstance(done['result'], float)
        ids = {t['id'] for t in snap['tests']}
        self.assertIn('auto-mock', ids)                        # undescribed jobs get their own item
        self.assertIn('prod-pipeline', ids)
        scan = next(t for t in snap['tests'] if t['id'] == 'width-scan')
        self.assertEqual((scan['jobs_running'], scan['jobs_waiting']), (2, 1))   # wide/n256 is paused
        self.assertEqual(scan['live'], 'scan')
        self.assertEqual([q['slot_limit'] for q in snap['queues']], [128, 64])
        self.assertTrue(snap['timeline'])

    def test_merge_and_check(self):
        self.assertEqual(registry.check(self.cfg), [])
        with open(os.path.join(self.home, 'registry', 'zz-close.json'), 'w') as f:
            json.dump({'id': 'width-scan', 'status': 'finished', 'end': '10/12/2026'}, f)
        problems = registry.check(self.cfg)
        self.assertTrue(any("status 'finished'" in p for p in problems))
        self.assertTrue(any('YYYY-MM-DD' in p for p in problems))
        snap = snapshot.collect(self.cfg, write=False)
        scan = next(t for t in snap['tests'] if t['id'] == 'width-scan')
        self.assertEqual(scan['status'], 'finished')            # a known id only changes the fields it gives
        self.assertEqual(scan['title'], 'Prior-width scan')

    def test_pages(self):
        snapshot.collect(self.cfg)
        with open(build.write_page(self.cfg)) as f:
            page = f.read()
        self.assertIn('"title": "Job Board (demo)"', page)
        self.assertIn('["analysis", "Data analysis"]', page)
        with open(build.write_static(self.cfg)) as f:
            html = f.read()
        self.assertIn('window.JB_SNAPSHOT = {', html)
        self.assertNotIn('<meta name="dash-', html)
        self.assertNotIn('</script><', html.split('window.JB_SNAPSHOT = ', 1)[1].split(';\n', 1)[0])
        d = build.write_store(self.cfg, '/_blob/' + '0' * 32)
        self.assertEqual(len([n for n in os.listdir(d) if n.startswith('ds_')]), 8)
        with self.assertRaises(SystemExit):
            build.write_store(self.cfg, 'snapshot.json')


if __name__ == '__main__':
    unittest.main()
