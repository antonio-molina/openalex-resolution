"""Compare archived public ORCID assertions with the fixed pilot bylines."""
import argparse
import json
import os
from pathlib import Path
import re

from .evidence import key, norm, orcid, read_extract, require


def doi(value):
    return re.sub(r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)', '', norm(value))


def orcid_path(compact):
    return '-'.join(compact[i:i+4] for i in range(0,16,4))


def source_info(row):
    return {k:v for k,v in (row.get('source') or {}).items() if v is not None}


def date_parts(obj):
    return '-'.join(obj[k]['value'] for k in ('year','month','day') if obj and obj.get(k))


def timeline(pub, start, end):
    if (start and pub[:len(start)]<start) or (end and pub[:len(end)]>end):
        return 'outside_dates'
    if not start or (end and len(end)<10 and pub.startswith(end)) or (len(start)<10 and pub.startswith(start)):
        return 'date_uncertain'
    return 'date_compatible_open_end' if not end else 'date_compatible'


def record(root, account):
    path = orcid_path(account)
    works = json.loads((root/f'{path}.works.json').read_text())
    jobs = json.loads((root/f'{path}.employments.json').read_text())
    require(works['path']==f'/{path}/works' and jobs['path']==f'/{path}/employments', 'Record path mismatch')
    values = {}
    for group in works['group']:
        for work in group['work-summary']:
            for ref in (work.get('external-ids') or {}).get('external-id', []):
                if ref['external-id-type']=='doi' and ref['external-id-relationship']=='self':
                    d = doi(ref['external-id-value'])
                    if d:
                        values.setdefault(d,{})[work['put-code']] = dict(
                            path=work['path'], source=source_info(work),
                            title=work['title']['title']['value'], publication_date=date_parts(work.get('publication-date')))
    employment = []
    for group in jobs['affiliation-group']:
        for entry in group['summaries']:
            job = entry['employment-summary']
            employment.append(dict(organization=job['organization']['name'],
                                   organization_ids=job['organization'].get('disambiguated-organization'),
                                   department=job['department-name'], role=job['role-title'],
                                   start=date_parts(job['start-date']), end=date_parts(job['end-date']),
                                   path=job['path'], source=source_info(job)))
    return dict(works=values, groups=len(works['group']), employment=employment)


def matches(row, rec):
    affiliations = row['raw_affiliations']
    def tokens(text):
        return ' '+' '.join(re.findall(r'\w+', norm(text)))+' '
    institutions = []
    for item in rec['employment']:
        name = tokens(item['organization'])
        literal = [a for a in affiliations if name in tokens(a)]
        if literal:
            institutions.append(dict(employment=item, raw_matches=literal,
                                     timing=timeline(row['pub'],item['start'],item['end'])))
    return dict(doi=doi(row['doi']), raw_name=row['raw_name'], key=key(row), publication_date=row['pub'],
                work_matches=list(rec['works'].get(doi(row['doi']),{}).values()),
                raw_affiliations=affiliations, affiliation_matches=institutions)


def crossref_rows(root):
    results = {}
    for line in (root/'crossref-status.tsv').read_text().splitlines():
        index, identifier, status = line.split('\t')
        require(status=='200','Missing Crossref response')
        message = json.loads((root/'crossref'/f'{index}.json').read_text())['message']
        require(doi(message['DOI'])==identifier,'Crossref DOI mismatch')
        results[identifier] = message.get('author',[])
    return results


def byline(row, authors, account):
    names = [norm(' '.join(a.get(field,'') for field in ('given','family'))) for a in authors]
    name = norm(row['raw_name'])
    matches = [i for i,n in enumerate(names) if n==name]
    offset = int(row['k'])
    direct = [i for i in matches if orcid(authors[i].get('ORCID'))==account]
    authenticated = [i for i in direct if authors[i].get('authenticated-orcid') is True]
    equal_size = len(authors)==int(row['n'])
    return dict(name_offsets=matches, account_and_name_offsets=direct, authenticated_offsets=authenticated,
                aligns=equal_size and matches==direct==[offset], crossref_count=len(authors),
                openalex_count=int(row['n']), openalex_offset=offset)


def compare(root, pilot, archive):
    rows = {key(r):r for r in read_extract(pilot)}
    cases = json.loads((root/'account_supported_review.json').read_text())
    blockers = {b['id']:b for c in cases for b in c['blockers']}
    multiple = json.loads((root/'multiple_accounts.json').read_text())
    require(len(blockers)==10 and len(multiple)==4,'Unexpected case scope')
    pairs = [(i,tuple(b['left']['key']),tuple(b['right']['key'])) for i,b in sorted(blockers.items())]
    pairs.extend((f"M-{c['case']:02}",tuple(c['left']),tuple(c['right'])) for c in multiple)
    ids = {orcid(rows[k]['raw_orcid']) for _,l,r in pairs for k in (l,r)}
    require(None not in ids and len(ids)==8,'Unexpected accounts')
    records = {a:record(archive,a) for a in sorted(ids)}
    bylines = crossref_rows(archive.parent)
    require(set(bylines)=={doi(rows[k]['doi']) for _,l,r in pairs for k in (l,r)},'Unexpected DOI scope')
    results = []
    for label,l,r in pairs:
        left,right = rows[l],rows[r]
        left_id,right_id = [orcid(x['raw_orcid']) for x in (left,right)]
        checks = [byline(row,bylines[doi(row['doi'])],account)
                  for row,account in ((left,left_id),(right,right_id))]
        left_matches = [matches(left,records[a]) for a in (left_id,right_id)]
        right_matches = [matches(right,records[a]) for a in (left_id,right_id)]
        direct = left_matches[0]['work_matches'] and right_matches[1]['work_matches']
        supported = left_id==right_id and bool(direct) and all(c['aligns'] for c in checks)
        disposition = ('corroboration_gap_resolved_for_review' if supported else
                       'multiple_accounts_unresolved' if left_id!=right_id else 'insufficient_corroboration')
        results.append(dict(case=label, accounts=[orcid_path(left_id),orcid_path(right_id)],
                            disposition=disposition,crossref_byline=checks,
                            left=left_matches,right=right_matches,
                            joint_self_dois=sorted(records[left_id]['works'].keys() & records[right_id]['works'].keys())
                            if left_id!=right_id else []))
    inventory = {orcid_path(a):dict(work_groups=r['groups'], self_dois=len(r['works']),
                                   employment=r['employment']) for a,r in records.items()}
    proposal_groups = {g['proposal']:g for g in json.loads((pilot/'proposals/groups.json').read_text())}
    joins = {}
    for case in cases:
        support = case['support']
        pair = tuple(sorted(support[side]['group'] for side in ('left','right')))
        account = orcid(support['left']['account'])
        if pair not in joins:
            members = [rows[tuple(k)] for group in pair for k in proposal_groups[group]['members']]
            joins[pair] = dict(groups=pair, account=orcid_path(account), attempts=[],
                               members=[matches(r,records[account]) for r in members])
        joins[pair]['attempts'].append(case['id'])
    return dict(cases=results, inventory=inventory, proposed_group_joins=list(joins.values()))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('--pilot',type=Path,default=Path('reports/pilot-01'))
    parser.add_argument('--validation',type=Path,default=Path('reports/validation-01'))
    args=parser.parse_args()
    root=args.validation/'orcid'
    output=compare(args.validation/'offline',args.pilot,root/'records')
    (root/'comparisons.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
