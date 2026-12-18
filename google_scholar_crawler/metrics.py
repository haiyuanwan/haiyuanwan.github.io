"""Read public research metrics. Each source succeeds or falls back independently."""
import argparse
import json
import os
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / '_data' / 'metrics.json'
AUTHOR = 'V0IEW0QAAAAJ'
REPOS = (
    'FoundationAgents/VR-Bench', 'PRIME-RL/P1', 'PRIME-RL/P1-VL',
    'SciYu/HiPhO', 'jd-opensource/AnyDive',
    'lujiaxuan0520/Test-Time-Tool-Evol', 'open-compass/VLMEvalKit',
)


def get(url, token=None):
    headers = {'User-Agent': 'HaiyuanWan-Homepage/1.0 (+https://haiyuanwan.github.io/)'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    with urlopen(Request(url, headers=headers), timeout=20) as r:
        return r.read().decode('utf-8')


class Profile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture = None
        self.cells, self.ids = [], []
        self.end = self.name = self.range_text = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = a.get('class','').split()
        if a.get('id') == 'gsc_prf_in':
            self.capture = 'name'
            self.name = ''
        elif a.get('id') == 'gsc_a_nn':
            self.capture = 'range_text'
            self.range_text = ''
        elif 'gsc_rsb_std' in classes and tag == 'td':
            self.cells.append('')
            self.capture = 'cell'
        elif 'gsc_a_at' in classes and tag == 'a':
            query = parse_qs(urlsplit(a['href']).query)
            self.ids.append(query['citation_for_view'][0])
        elif a.get('id') == 'gsc_bpf_more':
            self.end = 'disabled' in a

    def handle_data(self, value):
        if self.capture == 'cell':
            self.cells[-1] += value
        elif self.capture:
            setattr(self, self.capture, getattr(self, self.capture) + value)

    def handle_endtag(self, tag):
        if tag in ('div', 'td', 'span'):
            self.capture = None


def scholar():
    seen = set()
    for page in range(50):
        url = f'https://scholar.google.com/citations?user={AUTHOR}&hl=en&pagesize=100'
        if seen:
            url += f'&cstart={len(seen)}'
        p = Profile()
        p.feed(get(url))
        p.close()
        if not page:
            if (p.name or '').strip() != 'Haiyuan Wan' or len(p.cells) < 6:
                raise ValueError('Scholar profile unavailable or wrong author')
            citations, h = [int(p.cells[i].strip().replace(',', '')) for i in (0, 2)]
        if not p.ids or p.end is None or any(not s.startswith(AUTHOR + ':') for s in p.ids):
            raise ValueError('Missing, blocked, or incomplete Scholar page')
        bounds = [int(n) for n in re.findall(r'\d+', p.range_text or '')]
        if bounds != [len(seen)+1, len(seen)+len(p.ids)]:
            raise ValueError('Unexpected publication range')
        if len(seen.union(p.ids)) != len(seen)+len(p.ids):
            raise ValueError('Duplicate publication or repeated page')
        seen.update(p.ids)
        if p.end:
            if h <= 0 or h > len(seen) or h*h > citations:
                raise ValueError('Inconsistent Scholar data')
            return dict(publications=len(seen), citations=citations, h_index=h)
    raise ValueError('Incomplete pagination')


def github():
    counts = []
    for repo in REPOS:
        obj = json.loads(get('https://api.github.com/repos/'+repo, os.getenv('GH_TOKEN')))
        n = obj['stargazers_count']
        if type(n) is not int or n < 0 or obj['full_name'].lower() != repo.lower():
            raise ValueError('Invalid repository data')
        counts.append(n)
    if not sum(counts):
        raise ValueError('No valid stars')
    return dict(stars=sum(counts), projects=len(REPOS))


def update(output, mode):
    data = json.loads((output if output.exists() else SEED).read_text())
    now = datetime.now(timezone.utc)
    stamp = now.isoformat(timespec='seconds')
    failures = []
    for key, load in [('github', github), ('scholar', scholar)]:
        previous = data[key]
        if key == 'scholar' and mode == 'hourly' and previous.get('attempted',previous.get('checked',''))[:10] == stamp[:10]:
            continue
        try:
            values = load()
            changed = any(previous.get(k) != v for k,v in values.items())
            if changed or previous.get('checked','')[:10] != stamp[:10] or mode == 'manual':
                data[key] = {**values, 'checked':stamp}
            print(key, values)
        except Exception as exc:
            if key == 'scholar':
                previous['attempted'] = stamp
            failures.append(key)
            print(f'::warning::{key} unavailable ({type(exc).__name__}). Keeping previous values.')
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
    temp.replace(output)
    return failures


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('output', type=Path)
    ap.add_argument('--mode', choices=('hourly','manual'), default='manual')
    args = ap.parse_args()
    if update(args.output, args.mode):
        raise SystemExit(2)
