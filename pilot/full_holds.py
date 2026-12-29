"""Generate a private exact-key check for the four prior multiple-ORCID cases."""
import argparse
import json
from pathlib import Path
import re
from .extract import check
from .evidence import key, orcid, read_extract


def sql(holds, frozen):
    fields = []
    for hold in holds:
        label = hold['id']
        check(re.fullmatch(r'M-[0-9]+',label),'Unexpected label')
        for side in ('left','right'):
            work,ts,offset = hold[side]
            check(re.fullmatch(r'https://openalex.org/W[0-9]+',work),'Unexpected work ID')
            check(re.fullmatch(r'[0-9-]+ [0-9:]+(?:\.[0-9]+)?',ts),'Unexpected timestamp')
            check(type(offset) is int and offset>=0,'Unexpected offset')
            raw = frozen[tuple(hold[side])]
            account = orcid(raw['raw_orcid'])
            check(account is not None,'Missing reviewed account')
            name = json.dumps(raw['raw_name'],ensure_ascii=False)
            fields.append(f"STRUCT('{label}' AS case_id,'{side}' AS side,'{work}' AS id,"
                          f"TIMESTAMP '{ts}' AS ts,{offset} AS k,'{account}' AS compact,{name} AS raw_name)")
    return """WITH prior AS (SELECT * FROM UNNEST([\n"""+',\n'.join(fields)+"""
]))
SELECT case_id, COUNTIF(c.id IS NOT NULL AND nearby_versions=1) endpoints,
 COUNT(DISTINCT IF(c.id IS NOT NULL AND nearby_versions=1,a.proposal,NULL)) distinct_proposals,
 COUNT(DISTINCT c.compact) distinct_valid_accounts,
 ARRAY_AGG(STRUCT(side,a.status,a.proposal,
   TIMESTAMP_DIFF(a.ts,p.ts,MICROSECOND) AS offset_microseconds,nearby_versions) ORDER BY side) results
FROM prior p LEFT JOIN assignments a
 ON p.id=a.id AND p.k=a.k AND ABS(TIMESTAMP_DIFF(a.ts,p.ts,MICROSECOND))<1000000
LEFT JOIN classified_account c
 ON c.id=a.id AND c.ts=a.ts AND c.k=a.k AND c.compact=p.compact AND c.raw_name=p.raw_name
LEFT JOIN (
 SELECT v.case_id,v.side,COUNT(*) nearby_versions
 FROM prior v JOIN history h ON h.id=v.id AND ABS(TIMESTAMP_DIFF(h.ts,v.ts,MICROSECOND))<1000000
 GROUP BY 1,2
) USING(case_id,side)
GROUP BY case_id ORDER BY case_id
"""


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('approvals',type=Path)
    parser.add_argument('run',type=Path)
    parser.add_argument('--evidence',type=Path,default=Path('reports/pilot-01'))
    parser.add_argument('--filename',default='36prior_holds.sql',choices=('36prior_holds.sql','36prior_holds_reconciled.sql'))
    opt = parser.parse_args()
    frozen = {key(r):r for r in read_extract(opt.evidence)}
    with (opt.run/opt.filename).open('x') as out:
        out.write(sql(json.loads(opt.approvals.read_text())['holds'],frozen))
