"""Export the reviewed established-profile overlay as deterministic BigQuery payloads."""
import json
import os
from pathlib import Path
import sqlite3

from .extract import check
from .publish_2026 import digest, read
from .scope_reconciliation import save

REVIEW = Path('reports/established-subsets-01')
BASELINE = Path('reports/publish-provisional-2014-2026-v1')
ROOT = Path('reports/publish-established-subsets-2014-2026-v1')
APPROVED = {
    'review-reports.json':'abca1124344107de85d0d15e77ef206fb839f9a04abfd1c583e86197c969d092',
    'draft-audit.json':'55eb2d65a07c0837d5ab28d6b56db29ec4d40bb94b6b6f9d48bfc680de3c2ff9',
    'graph-audit.json':'d96df0b0337e32027ae3b9bb8e312b23913904dc9ab7c066f9f09477cbc8608e',
    'review-constraints.json':'b4339bd49fbb28194d09fe10ae3756031103145a017dcef9aa92332adc8898ba',
    'draft.sqlite3':'c2fb36ea53f766a714192ad3578cbc3339b8d1bf180f9da9f847139d6d3da716',
}
PAYLOADS = {
    'assignment_delta': ('SELECT * FROM assignments ORDER BY work_id,source_updated_at,author_offset',
                         [('work_id','STRING'),('source_updated_at','TIMESTAMP'),('author_offset','INTEGER'),
                          ('previous_ref','STRING'),('profile_ref','STRING'),('profile_state','STRING'),
                          ('reason_code','STRING'),('evidence_json','STRING')]),
    'merge_redirects': ('SELECT * FROM redirects ORDER BY old_ref',
                        [('old_ref','STRING'),('new_ref','STRING'),('evidence_json','STRING')]),
    'merge_membership': ("""SELECT g.profile_ref AS survivor,m.value AS member,g.positions,g.works
                            FROM groups g,json_each(g.members) m ORDER BY survivor,member""",
                         [('survivor','STRING'),('member','STRING'),('positions','INTEGER'),('works','INTEGER')]),
    'redirect_target_updates': ('SELECT * FROM alias_updates ORDER BY previous_ref',
                                [('previous_ref','STRING'),('previous_target','STRING'),('new_ref','STRING')]),
}


def verify_review():
    check(all(digest(REVIEW/file)==sha for file,sha in APPROVED.items()),'Reviewed draft changed')
    summary = read(REVIEW/'review-reports.json')
    audit = read(REVIEW/'draft-audit.json')
    check(summary['state']=='audited_unpublished' and not any(audit['violations'].values())
          and summary['cost']['vertex_ai_calls']==0,'Missing clean rules-only review')
    return summary


def export():
    summary = verify_review()
    expected = dict(assignment_delta=summary['moved_bylines'],merge_redirects=summary['retired_profiles'],
                    merge_membership=summary['groups']+summary['retired_profiles'],
                    redirect_target_updates=summary['graph']['existing_alias_targets_updated'])
    directory = ROOT/'payload'
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    with sqlite3.connect((REVIEW/'draft.sqlite3').resolve().as_uri()+'?mode=ro',uri=True) as db:
        receipts = {}
        for name,(sql,schema) in PAYLOADS.items():
            path = directory/f'{name}.ndjson'
            count = 0
            if (directory/'manifest.json').exists():
                receipt = read(directory/'manifest.json')['tables'][name]
                check(path.stat().st_size==receipt['bytes'] and digest(path)==receipt['sha256']
                      and receipt['rows']==expected[name],'Draft payload changed')
                receipts[name] = receipt
                continue
            temporary = path.with_suffix('.incomplete')
            with temporary.open('w') as stream:
                for row in db.execute(sql):
                    document = {key:value for (key,_),value in zip(schema,row,strict=True)}
                    stream.write(json.dumps(document,ensure_ascii=False,separators=(',',':'))+'\n')
                    count += 1
            check(count==expected[name],f'Unexpected reviewed payload count: {name}')
            temporary.replace(path)
            receipts[name] = dict(rows=count,bytes=path.stat().st_size,sha256=digest(path))
    save(directory/'manifest.json',dict(approved=APPROVED,tables=receipts))
    return receipts


if __name__ == '__main__':
    os.umask(0o077)
    export()
