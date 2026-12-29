"""Export every protected anchor that appeared in the historical slice."""
from collections import Counter
import hashlib
import json
import os

from .extract import bq, check
from .full_export import temporary_table
from .match_history import ROOT, read

FLAGS = ('name_or_work_conflict','cross_year_doi','reviewed_2025_flag','multiple_orcid_hold')


def export(root):
    job = read(root,'29anchor_review_temp')['job']
    table = temporary_table(job)
    expected = {int(r['origin_year']):r for r in read(root,'35hold_summary')}
    total = sum(int(r['flagged_groups']) for r in expected.values())
    target = root/'anchor_review.jsonl'
    check(not target.exists(),'Hold archive already exists')
    working = root/'anchor_review.incomplete.jsonl'
    counts = Counter()
    seen = set()
    with working.open('w') as f:
        for index in range(0,total,10000):
            size = min(10000,total-index)
            response = bq('head','--table','--start_row='+str(index),'--max_rows='+str(size),table)
            check(response.returncode==0,f'Could not read hold page {index}')
            rows = json.loads(response.stdout)
            check(len(rows)==size,'Hold page truncated')
            for row in rows:
                ref = row['published_ref']
                year = int(row['origin_year'])
                check(ref not in seen and year in expected and int(row['accepted_positions'])==0,
                      'Unexpected or accepted held anchor')
                seen.add(ref)
                counts[year,'flagged_groups'] += 1
                for flag in FLAGS:
                    counts[year,flag] += row[flag] is True or row[flag]=='true'
                f.write(json.dumps(row,separators=(',',':'))+'\n')
    check(len(seen)==total and all(counts[year,k]==int(row[k]) for year,row in expected.items()
                                  for k in ('flagged_groups',*FLAGS)), 'Hold archive count mismatch')
    working.replace(target)
    with target.open('rb') as f:
        digest = hashlib.file_digest(f,'sha256').hexdigest()
    receipt = dict(job=job,rows=total,sha256=digest,by_year=list(expected.values()))
    (root/'anchor-review-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(f'Archived {total:,} held group references',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    export(ROOT)
