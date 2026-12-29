"""Loopback review server and durable assignment decisions for future batches."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import sqlite3
from uuid import uuid4

from .authorship_review_cases import ROOT, archived_batch, prepare_batch, read
from .evidence import require


class DecisionConflict(ValueError):
    """The authorship has a saved decision for other evidence or a different choice."""


def connect_store(path):
    db = sqlite3.connect(path)
    try:
        db.execute('''CREATE TABLE IF NOT EXISTS authorship_decisions_v1 (
            sequence INTEGER PRIMARY KEY, case_id TEXT NOT NULL, evidence_sha256 TEXT NOT NULL,
            decision_json TEXT NOT NULL
        )''')
        db.execute('CREATE INDEX IF NOT EXISTS review_case_v1 ON authorship_decisions_v1(case_id, sequence)')
    except BaseException:
        db.close()
        raise
    return closing(db)


def saved_decisions(db):
    return {case_id: json.loads(value) for case_id, value in db.execute(
        'SELECT case_id, decision_json FROM authorship_decisions_v1 ORDER BY sequence')}


def latest_decision(db, case_id):
    row = db.execute('''SELECT decision_json FROM authorship_decisions_v1
                        WHERE case_id=? ORDER BY sequence DESC LIMIT 1''', (case_id,)).fetchone()
    return json.loads(row[0]) if row else None


def decision_for(db, case):
    """Return a reviewed decision for this exact input, or flag it for re-review."""
    decision = latest_decision(db, case['case_id'])
    if decision and decision['evidence_sha256'] != case['evidence_sha256']:
        raise DecisionConflict('This authorship has a decision based on different evidence. Re-review is required.')
    return decision


def save_decision(db, case, batch_id, payload):
    action = payload['action']
    reviewer, rationale = payload['reviewer'].strip(), payload['rationale'].strip()
    require(action in ('assign_candidate', 'create_profile'), 'Choose an assignment')
    require(0 < len(reviewer) <= 120 and 0 < len(rationale) <= 3000, 'Enter a reviewer and rationale')
    require(payload['evidence_sha256'] == case['evidence_sha256'], 'Reload the case before saving')
    ref = payload.get('profile_ref')
    candidates = {c['profile_ref']: c for c in case['candidates']}
    if action == 'assign_candidate':
        require(isinstance(ref, str) and ref in candidates, 'Choose a candidate shown for this authorship')
    else:
        require(ref is None, 'A new profile cannot have an existing reference')
    request = dict(action=action, requested_profile_ref=ref, reviewer=reviewer, rationale=rationale)
    with db:
        db.execute('BEGIN IMMEDIATE')
        existing = latest_decision(db, case['case_id'])
        if existing and existing['evidence_sha256'] == case['evidence_sha256']:
            if all(existing[field] == value for field, value in request.items()):
                return existing
            raise DecisionConflict('A decision is already recorded for this authorship')
        supersedes = existing['decision_id'] if existing else None
        if payload.get('supersedes') != supersedes:
            raise DecisionConflict('The prior decision changed. Reload and review the current evidence.')
        prior_new_ref = existing['profile_ref'] if existing and existing['action'] == 'create_profile' else None
        provisional = case.get('automation_review', {}).get('profile_ref')
        destination = ref or prior_new_ref or provisional or f'scitility-local:{uuid4()}'
        result = dict(
            request, schema_version=1, decision_id=str(uuid4()), batch_id=batch_id,
            case_id=case['case_id'], occurrence=case['occurrence'], profile_ref=destination,
            evidence_sha256=case['evidence_sha256'], catalog_revision=case['catalog_revision'],
            supersedes=supersedes,
            saved_at=datetime.now(timezone.utc).isoformat(),
            new_profile=dict(profile_ref=destination, initial_name=case['raw_author'].get('name'))
            if action == 'create_profile' else None,
            evidence=case,
        )
        db.execute('INSERT INTO authorship_decisions_v1(case_id,evidence_sha256,decision_json) VALUES (?, ?, ?)',
                   (case['case_id'], case['evidence_sha256'], json.dumps(result, ensure_ascii=False)))
    return result


def make_handler(batch, db):
    cases = prepare_batch(batch)
    token = secrets.token_urlsafe(24)
    assets = {
        '/': ('authorship_review.html', 'text/html; charset=utf-8'),
        '/review.js': ('authorship_review.js', 'text/javascript; charset=utf-8'),
    }
    assets = {url: (Path(__file__).with_name(name).read_bytes(), kind)
              for url, (name, kind) in assets.items()}

    class Handler(BaseHTTPRequestHandler):
        def send(self, body, kind, status=200):
            self.send_response(status)
            self.send_header('Content-Type', kind)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy',
                             "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def json(self, body, status=200):
            self.send(json.dumps(body, ensure_ascii=False).encode(), 'application/json', status)

        def host(self):
            return f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if self.headers.get('Host') != self.host():
                return self.json({'error': 'Use the local URL printed at startup'}, 403)
            if self.path in assets:
                return self.send(*assets[self.path])
            if self.path == '/api/review':
                decisions, stale = {}, {}
                for case_id, case in cases.items():
                    try:
                        if decision := decision_for(db, case):
                            decisions[case_id] = decision
                    except DecisionConflict:
                        prior = latest_decision(db, case_id)
                        stale[case_id] = {field: prior[field] for field in ('decision_id', 'action', 'profile_ref', 'rationale')}
                return self.json(dict(batch_id=batch['batch_id'], token=token, cases=list(cases.values()),
                                      decisions=decisions, stale=stale))
            self.json({'error': 'Unknown path'}, 404)

        def do_POST(self):
            if (self.headers.get('Host') != self.host()
                    or self.headers.get('Origin') not in (None, 'http://' + self.host())
                    or self.headers.get('X-Review-Token') != token):
                return self.json({'error': 'Invalid local review request'}, 403)
            if self.path != '/api/decision':
                return self.json({'error': 'Unknown path'}, 404)
            try:
                length = int(self.headers.get('Content-Length', '0'))
                require(0 < length <= 32000, 'Invalid request size')
                payload = json.loads(self.rfile.read(length))
                decision = save_decision(db, cases[payload['case_id']], batch['batch_id'], payload)
            except DecisionConflict as exc:
                return self.json({'error': str(exc)}, 409)
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                return self.json({'error': f'Invalid decision input. {exc}'}, 400)
            except sqlite3.Error:
                return self.json({'error': 'Could not save the decision locally'}, 500)
            self.json(decision)

    return Handler


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, help='JSON evidence batch. Defaults to the archived 2026 pilot.')
    parser.add_argument('--store', type=Path, default=ROOT/'reports/authorship-review/decisions.sqlite3')
    parser.add_argument('--port', type=int, default=8767)
    parser.add_argument('--export', action='store_true', help='Print the saved decisions as JSON and exit')
    args = parser.parse_args()
    args.store.parent.mkdir(parents=True, exist_ok=True)
    with connect_store(args.store) as db:
        if args.export:
            print(json.dumps(dict(schema_version=1, decisions=list(saved_decisions(db).values())),
                             ensure_ascii=False, indent=2))
            return
        batch = read(args.batch) if args.batch else archived_batch(ROOT/'reports')
        with HTTPServer(('127.0.0.1', args.port), make_handler(batch, db)) as server:
            print(f'Review at http://127.0.0.1:{server.server_port}/', flush=True)
            print(f'Decision store: {args.store}', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == '__main__':
    main()
