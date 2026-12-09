"""jobboard [--home DIR] COMMAND

    init [DIR]        make a board folder: jobboard.toml (to edit), registry/ with its README, out/
    demo [DIR]        make a demo board with made-up jobs and fits (no cluster needed) and build it
    collect           read the scheduler, the fit folders and the registry; write out/snapshot.json
    page              write out/index.html (the page for a claude.ai dashboard artifact)
    static [--fetch]  write out/board.html, one file to open in a browser (--fetch: it reads snapshot.json)
    refresh           collect, then static (the usual cron or loop step without Claude)
    store URL         write out/store/*.json for a claude.ai dashboard artifact, URL = /_blob/<id> of the upload
    check             list problems in jobboard.toml and the registry
    new ID [--kind K] write registry/ID.json from a template, to fill in

The board folder: --home, else $JOBBOARD_HOME, else the current folder if it holds jobboard.toml, else ~/jobboard.
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys

from . import build, config, registry, snapshot

HERE = os.path.dirname(os.path.abspath(__file__))


def init(home):
    os.makedirs(os.path.join(home, 'registry'), exist_ok=True)
    os.makedirs(os.path.join(home, 'out'), exist_ok=True)
    made = []
    for src, dst in (('jobboard.toml', 'jobboard.toml'), ('registry_README.md', 'registry/README.md')):
        target = os.path.join(home, dst)
        if not os.path.exists(target):
            shutil.copy(os.path.join(HERE, 'templates', src), target)
            made.append(dst)
    print('board folder %s: %s' % (home, ', '.join(made) if made else 'already set up, nothing changed'))
    print('next: edit jobboard.toml, then run: jobboard --home %s check && jobboard --home %s refresh' % (home, home))


def new_item(cfg, item_id, kind):
    p = os.path.join(cfg['home'], cfg['registry'], item_id + '.json')
    if os.path.exists(p):
        raise SystemExit('%s exists already; edit it instead' % p)
    today = dt.date.today().isoformat()
    item = {'id': item_id, 'title': '', 'kind': kind, 'line': (cfg['lines'][0]['id'] if cfg['lines'] else 'other'),
            'status': 'waiting for you' if kind == 'discussion' else 'running', 'start': today,
            'parents': [], 'question': '', 'session': ''}
    if kind == 'discussion':
        item.update(updated=today, raised_by='claude', evidence='')
    else:
        item.update(folder='', jobs_prefix='', impact='open', used_in=[])
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        json.dump(item, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('wrote %s: fill in the empty fields' % p)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='jobboard', description=__doc__.split('\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('--home', help='the board folder')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('init', 'demo'):
        sp = sub.add_parser(name)
        sp.add_argument('dir', nargs='?')
    sub.add_parser('collect')
    sub.add_parser('page')
    sp = sub.add_parser('static')
    sp.add_argument('--fetch', action='store_true')
    sp = sub.add_parser('refresh')
    sp.add_argument('--fetch', action='store_true')
    sp = sub.add_parser('store')
    sp.add_argument('url')
    sub.add_parser('check')
    sp = sub.add_parser('new')
    sp.add_argument('id')
    sp.add_argument('--kind', default='test', choices=registry.KINDS)
    a = ap.parse_args(argv)

    if a.cmd == 'init':
        init(os.path.abspath(os.path.expanduser(a.dir or a.home or config.find_home())))
        return 0
    if a.cmd == 'demo':
        from . import demo
        home = os.path.abspath(os.path.expanduser(a.dir or a.home or 'jobboard-demo'))
        demo.make(home)
        cfg = config.load(home)
        print(snapshot.report(snapshot.collect(cfg)))
        print('open %s in a browser' % build.write_static(cfg))
        return 0

    cfg = config.load(config.find_home(a.home))
    if a.cmd == 'collect':
        print(snapshot.report(snapshot.collect(cfg)))
    elif a.cmd == 'page':
        print('wrote', build.write_page(cfg))
    elif a.cmd == 'static':
        print('wrote', build.write_static(cfg, fetch=a.fetch))
    elif a.cmd == 'refresh':
        print(snapshot.report(snapshot.collect(cfg)))
        print('wrote', build.write_static(cfg, fetch=a.fetch))
    elif a.cmd == 'store':
        print('wrote store documents in', build.write_store(cfg, a.url))
    elif a.cmd == 'check':
        problems = registry.check(cfg)
        for p in cfg['projects']:
            if p.get('fits') and not p.get('folder'):
                problems.append('project %s: [projects.fits] needs the project folder' % p['id'])
            elif p.get('folder') and not os.path.isdir(p['folder']):
                problems.append('project %s: folder %s does not exist' % (p['id'], p['folder']))
            if p.get('fits') and p.get('fits', {}).get('progress'):
                import re
                try:
                    re.compile(p['fits']['progress'])
                except re.error as e:
                    problems.append('project %s: progress regex: %s' % (p['id'], e))
        print('\n'.join(problems) if problems else 'jobboard.toml and the registry look fine')
        return 1 if problems else 0
    elif a.cmd == 'new':
        new_item(cfg, a.id, a.kind)
    return 0


if __name__ == '__main__':
    sys.exit(main())
