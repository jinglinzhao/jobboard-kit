"""Turning a snapshot into something people open.

page    out/index.html: the board page with this board's words and lines of work built in (for a claude.ai
        dashboard artifact, which loads the snapshot itself)
static  out/board.html: one self-contained file (page, runtime, snapshot) to open in a browser or put on a web
        server; --fetch makes it read snapshot.json next to it instead of carrying the data inside
store   out/store/*.json: the documents of a claude.ai dashboard artifact for one uploaded snapshot (see the
        refresh skill)
"""
import hashlib
import json
import os
import re

from .snapshot import board_info

HERE = os.path.dirname(os.path.abspath(__file__))
D3 = 'https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js'
DATASETS = {
    'jobs': ('Batch jobs', 'Every running and waiting job of the user at snapshot time.'),
    'fits': ('Fits', 'One row per fit folder of the projects in jobboard.toml, with its state, progress and result.'),
    'timeline': ('Fits over time', 'Waiting, running and finished fits at each submit, start and finish time.'),
    'projects': ('Projects', 'Each project with its job and fit counts, folder and Claude session.'),
    'queues': ('Cores per queue', 'Cores held by running jobs in each queue, against the limits in jobboard.toml.'),
    'links': ('Report pages', 'Links to the report pages of each project.'),
    'tests': ('Tests and discussions', 'The registry: tests, production runs, code changes, decisions and discussions, '
              'with what each built on and where it ended up.'),
    'sessions': ('Claude sessions', 'The Claude Code sessions on this machine at snapshot time (side chats left out).'),
}


def page_text(cfg):
    with open(os.path.join(HERE, 'page', 'index.html')) as f:
        text = f.read()
    info = board_info(cfg)
    info['projects'] = [[p['id'], p.get('name') or p['id']] for p in cfg['projects']]
    blob = json.dumps(info, ensure_ascii=False).replace('</', '<\\/')
    text, n = re.subn(r'/\*JB_CONFIG\*/.*?/\*JB_CONFIG_END\*/', lambda m: '/*JB_CONFIG*/' + blob + '/*JB_CONFIG_END*/',
                      text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit('page/index.html has no JB_CONFIG marker')
    return text


def write_page(cfg):
    out = os.path.join(cfg['home'], 'out', 'index.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w') as f:
        f.write(page_text(cfg))
    return out


def write_static(cfg, fetch=False, name='board.html'):
    page = page_text(cfg)
    page = re.sub(r'(?m)^<meta name="dash-[^>]*>\n?', '', page)
    with open(os.path.join(HERE, 'page', 'standalone.js')) as f:
        runtime = f.read()
    with open(os.path.join(HERE, 'page', 'standalone.css')) as f:
        css = f.read()
    if fetch:
        data = 'window.JB_SNAPSHOT_URL = "snapshot.json";'
    else:
        with open(os.path.join(cfg['home'], 'out', 'snapshot.json')) as f:
            snap = json.load(f)
        data = 'window.JB_SNAPSHOT = ' + json.dumps(snap, ensure_ascii=False, allow_nan=False).replace('</', '<\\/') + ';'
    title = cfg['title'].replace('&', '&amp;').replace('<', '&lt;')
    html = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s</title>\n<style>\n%s</style>\n<script src="%s"></script>\n<script>\n%s\n%s\n</script>\n'
            '</head>\n<body>\n<main class="jb-standalone">\n%s\n</main>\n</body>\n</html>\n'
            % (title, css, D3, data, runtime, page))
    out = os.path.join(cfg['home'], 'out', name)
    with open(out, 'w') as f:
        f.write(html)
    return out


def write_store(cfg, url):
    """Documents of a claude.ai dashboard artifact: datasets/<id> for each data set, files/index.html for the page."""
    if not re.match(r'^/_blob/[0-9a-f]{32}$', url):
        raise SystemExit('store needs the /_blob/<id> url that the snapshot upload returned, not %r' % url)
    with open(os.path.join(cfg['home'], 'out', 'snapshot.json')) as f:
        snap = json.load(f)
    d = os.path.join(cfg['home'], 'out', 'store')
    os.makedirs(d, exist_ok=True)
    for k, (title, desc) in DATASETS.items():
        doc = {'title': title, 'description': desc,
               'source': {'kind': 'file', 'url': url, 'name': 'snapshot.json', 'format': 'json'},
               'updated': {'at': snap['generated'], 'by': 'jobboard collect'},
               'schedule': 'Made again at each refresh of the board.', 'staleAfterHours': 6}
        with open(os.path.join(d, 'ds_%s.json' % k), 'w') as f:
            json.dump(doc, f)
    text = page_text(cfg)
    with open(os.path.join(d, 'index.json'), 'w') as f:
        json.dump({'text': text}, f)
    with open(os.path.join(d, 'index.sha256'), 'w') as f:      # to tell whether the page needs publishing again
        f.write(hashlib.sha256(text.encode('utf-8')).hexdigest() + '\n')
    return d
