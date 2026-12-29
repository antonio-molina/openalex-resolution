"""Explain blocked ORCID merges and serve the private review on loopback."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from itertools import product
import hashlib
import json
import os
from pathlib import Path
import secrets

from .evidence import key, orcid, read_extract, require

VERDICTS = {
    '': 'Unreviewed',
    'contradiction': 'Contradictory evidence',
    'missing_evidence': 'Missing corroboration',
    'uncertain': 'Needs more evidence',
}


def pair(a, b):
    return tuple(sorted((a, b)))


def build(pilot, splits):
    rows = {key(r): r for r in read_extract(pilot)}

    def load(name):
        return json.loads((pilot/'proposals'/f'{name}.json').read_text())

    edges = {pair(tuple(x['left']), tuple(x['right'])): x for x in load('decisions')}
    groups = {x['proposal']: x for x in load('groups')}
    final = {tuple(x['key']): x for x in load('assignments')}
    by_block = defaultdict(list)
    for k, row in rows.items():
        by_block[row['block']].append(k)
    targets = sorted((x for x in json.loads(splits.read_text()) if x['reason']=='account_supported'),
                     key=lambda x: (x['left'], x['right']))
    wanted = {pair(tuple(x['left']), tuple(x['right'])) for x in targets}
    attempts = {}

    # Reproduce the pilot's edge order and capture every failed cross-comparison.
    for block in {rows[a]['block'] for a, _ in wanted}:
        members = {k: {k} for k in by_block[block]}
        candidates = [p for p, e in edges.items() if p[0] in members and e['compatible']]
        candidates.sort(key=lambda p: (not edges[p]['same_account'], -len(edges[p]['shared_team']), p))
        for a,b in candidates:
            left, right = members[a], members[b]
            if left is right:
                continue
            cross = sorted(pair(i,j) for i,j in product(left,right))
            failures = [p for p in cross if not edges[p]['compatible']]
            if (a,b) in wanted:
                require(failures, 'Expected a rejected merge')
                attempts[a,b] = (left, right, failures)
            if not failures:
                merged = left | right
                for k in merged:
                    members[k] = merged
        for k, group in members.items():
            require(group=={tuple(m) for m in groups[final[k]['proposal']]['members']},
                    'Replay differs from saved proposal')

    def describe(k):
        r = rows[k]
        return dict(key=k, name=r['raw_name'], date=r['pub'], doi=r['doi'], offset=k[2],
                    byline_size=r['n'], account=r['raw_orcid'], seed=r['seed'],
                    affiliations=r['raw_affiliations'], guards=final[k]['guards'],
                    group=final[k]['proposal'])

    def comparison(p):
        a,b = p
        e = edges[p]
        return dict(left=describe(a), right=describe(b), reason=e['reason'],
                    same_account=e['same_account'], different_accounts=e['different_accounts'],
                    valid_accounts=sum(bool(orcid(rows[k]['raw_orcid'])) for k in p),
                    shared_team=e['shared_team'], shared_institutions=e['shared_institutions'],
                    same_topic=e['same_topic'])

    cases = []
    for number, item in enumerate(targets, 1):
        a,b = pair(tuple(item['left']), tuple(item['right']))
        left,right,failures = attempts[a,b]
        ending_left = [tuple(k) for k in groups[final[a]['proposal']]['members']]
        ending_right = [tuple(k) for k in groups[final[b]['proposal']]['members']]
        ending = {pair(i,j) for i,j in product(ending_left,ending_right)}
        blockers = [comparison(p) for p in failures]
        direct = [e for e in blockers if e['reason'] in ('same_work','same_doi_review') or e['different_accounts']]
        missing = all(e['reason'] in ('insufficient','account_only_review') for e in blockers)
        classification = 'contradiction' if direct else 'missing_evidence' if missing else 'uncertain'
        cases.append(dict(id=f'AS-{number:02}', support=comparison((a,b)), classification=classification,
                          attempt_sizes=[len(left),len(right)],
                          blockers=blockers, later_blockers=[comparison(p) for p in sorted(ending-set(failures))
                                                             if not edges[p]['compatible']]))
    require(len(cases)==22,'Expected 22 frozen pilot cases')
    unique = sorted({pair(tuple(b['left']['key']),tuple(b['right']['key']))
                     for c in cases for b in c['blockers']+c['later_blockers']})
    ids = {p:f'B-{i:02}' for i,p in enumerate(unique,1)}
    for c in cases:
        for b in c['blockers']+c['later_blockers']:
            b['id'] = ids[pair(tuple(b['left']['key']),tuple(b['right']['key']))]
    return cases


def serve(cases, feedback, port):
    dataset = hashlib.sha256(json.dumps(cases,sort_keys=True).encode()).hexdigest()
    state = json.loads(feedback.read_text()) if feedback.exists() else {
        'schema_version': 1, 'dataset_sha256': dataset, 'reviews': {},
    }
    require(state['dataset_sha256']==dataset,'Saved reviews belong to a different dataset')
    case_ids = {c['id'] for c in cases}
    csrf = secrets.token_urlsafe(24)
    html = Path(__file__).with_name('split_review.html').read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def send(self, data, kind='application/json', status=200):
            self.send_response(status)
            self.send_header('Content-Type', kind)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def json(self, body, status=200):
            self.send(json.dumps(body,ensure_ascii=False).encode(), status=status)

        def allowed_host(self):
            return self.headers.get('Host') == f'127.0.0.1:{port}'

        def do_GET(self):
            if not self.allowed_host():
                return self.json({'error':'Use the loopback URL printed at startup'},403)
            if self.path=='/':
                return self.send(html,'text/html; charset=utf-8')
            if self.path=='/api/cases':
                return self.json(dict(cases=cases,reviews=state['reviews'],verdicts=VERDICTS,csrf=csrf))
            self.json({'error':'Unknown path'},404)

        def do_POST(self):
            if (not self.allowed_host() or self.headers.get('X-Review-Token')!=csrf
                or self.headers.get('Origin') not in (None,f'http://127.0.0.1:{port}')):
                return self.json({'error':'Invalid local review request'},403)
            if self.path!='/api/review':
                return self.json({'error':'Unknown path'},404)
            try:
                length = int(self.headers.get('Content-Length','0'))
                require(0<length<=16000,'Invalid input size')
                data = json.loads(self.rfile.read(length))
                case_id,verdict,notes = data['id'],data['verdict'],data['notes']
                require(case_id in case_ids and verdict in VERDICTS,'Unknown case or verdict')
                require(isinstance(notes,str) and len(notes)<=3000,'Notes limited to 3,000 characters')
            except (KeyError,TypeError,ValueError) as exc:
                return self.json({'error':str(exc)},400)
            entry = dict(verdict=verdict,notes=notes,saved_at=datetime.now(timezone.utc).isoformat())
            updated = dict(state, reviews=dict(state['reviews'], **{case_id:entry}))
            tmp = feedback.with_suffix('.tmp')
            try:
                tmp.write_text(json.dumps(updated,ensure_ascii=False,indent=2)+'\n')
                tmp.replace(feedback)
            except OSError:
                return self.json({'error':'Could not save feedback to disk'},500)
            state.update(updated)
            self.json(entry)

    with HTTPServer(('127.0.0.1',port),Handler) as server:
        print(f'Review at http://127.0.0.1:{port}/',flush=True)
        print(f'Feedback file: {feedback}',flush=True)
        server.serve_forever()


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--export-only', action='store_true')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    base = Path(__file__).resolve().parents[1]
    review = base/'reports/validation-01'
    cases = build(base/'reports/pilot-01',review/'offline/split_pairs.json')
    (review/'offline/account_supported_review.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')
    print(dict(Counter(x['classification'] for x in cases)), flush=True)
    if not args.export_only:
        try:
            serve(cases, review/'review_feedback.json', args.port)
        except KeyboardInterrupt:
            pass
