"""Conservative institution review from exact byline evidence and archived ORCID claims."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import calendar
import json
import os
from pathlib import Path
import re
import unicodedata

from .extract import PROJECT, RATE, SOURCE, TIB, check
from .institution_extract import ORCID_ARCHIVE, PUBLISHED, ROOT, evidence_snapshots, literal, run
from .publish_2025 import save
from .publish_2026 import digest, read

CATALOG = f'{PROJECT}.{SOURCE}.institutions_raw'
ROR = re.compile(r'(?:https?://ror\.org/)?(0[0-9a-z]{6}[0-9]{2})/?$',re.I)
RAW_ROR = re.compile(r'https?://ror\.org/(0[0-9a-z]{6}[0-9]{2})\b',re.I)


def normalize(value):
    text = unicodedata.normalize('NFKC',value or '').casefold()
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in text).split())


def ror(value):
    match = ROR.fullmatch((value or '').strip())
    return match[1].lower() if match else None


def institution_id(value):
    if not value:
        return None
    candidate = value.rstrip('/').rsplit('/',1)[-1].upper()
    return candidate if re.fullmatch(r'I[0-9]+',candidate) else None


def pos(row):
    return row['work_id'],row['source_updated_at'],int(row['author_offset'])


def bounds(value):
    if not value or not (value.get('year') or {}).get('value'):
        return None
    year = int(value['year']['value'])
    month = (value.get('month') or {}).get('value')
    day = (value.get('day') or {}).get('value')
    if not month:
        return date(year,1,1),date(year,12,31)
    month = int(month)
    if not day:
        return date(year,month,1),date(year,month,calendar.monthrange(year,month)[1])
    exact = date(year,month,int(day))
    return exact,exact


def temporal_status(when, start, end):
    if not when:
        return 'date_unknown'
    paper = date.fromisoformat(when)
    try:
        begun = bounds(start)
        finished = bounds(end)
    except (ValueError,TypeError):
        return 'date_conflict'
    if begun and finished and begun[0]>finished[1]:
        return 'date_conflict'
    if (begun and paper<begun[0]) or (finished and paper>finished[1]):
        return 'outside'
    if begun and finished and begun[1]<=paper<=finished[0]:
        return 'supported'
    return 'uncertain'


def archived_claims(root,eligible_profiles):
    sample = read(root/'sample.json')
    hashes = dict((f,h) for h,f in (line.split(None,1) for line in
                                   (ORCID_ARCHIVE/'source-sha256.txt').read_text().splitlines()))
    claims, coverage = defaultdict(list), []
    for group in sample['profiles']:
        ref, account = group['profile_ref'],group['orcid']
        if ref not in eligible_profiles:
            continue
        file = f'records/{account}.employments.json'
        path = ORCID_ARCHIVE/file
        receipt = dict(profile_ref=ref,orcid=account,profile_url=f'https://orcid.org/{account}',status='no_archived_public_affiliations')
        if path.is_file():
            check(digest(path)==hashes[file],'Public ORCID archive changed')
            data = read(path)
            check(data.get('path')==f'/{account}/employments','ORCID archive account mismatch')
            for cluster in data.get('affiliation-group',[]):
                for wrapper in cluster.get('summaries',[]):
                    j = wrapper['employment-summary']
                    if j.get('visibility','').lower()!='public':
                        continue
                    org = j['organization']
                    authority = org.get('disambiguated-organization') or {}
                    source = j.get('source') or {}
                    origin = (source.get('assertion-origin-orcid') or {}).get('path')
                    asserted_by = (source.get('source-orcid') or {}).get('path')
                    owner = (origin or asserted_by)==account
                    id_kind = authority.get('disambiguation-source')
                    ext_id = authority.get('disambiguated-organization-identifier')
                    address = org.get('address') or {}
                    claims[ref].append(dict(profile_ref=ref,orcid=account,organization=org['name'],
                        department=j.get('department-name'),role=j.get('role-title'),country=address.get('country'),
                        city=address.get('city'),start=j.get('start-date'),end=j.get('end-date'),
                        orcid_path=j['path'],put_code=j.get('put-code'),public_url=receipt['profile_url'],
                        identifier_type=id_kind,identifier_value=ext_id,owner_asserted=owner,source=source,
                        evidence_sha256=hashes[file],evidence_path=f'{ORCID_ARCHIVE}/{file}'))
            receipt['status'] = 'archived_public_employment'
            receipt['claims'] = len(claims[ref])
            receipt['sha256'] = hashes[file]
        coverage.append(receipt)
    save(root/'public-orcid-coverage.json',coverage)
    return claims


def load_evidence(root):
    sample = read(root/'sample.json')
    eligible = {tuple(r[k] for k in ('work_id','source_updated_at')):r
                for r in read(root/'results/eligibility.json') if int(r['eligible_versions'])==1}
    selected = {pos(r):r for r in sample['rows'] if pos(r)[:2] in eligible}
    work_records = {}
    raw = {pos(r):r for r in read(root/'results/raw_strings.json')}
    linked = {pos(r):r for r in read(root/'results/linked_strings.json')}
    mapped = {pos(r):r for r in read(root/'results/linked_ids.json')}
    check(raw.keys()==linked.keys()==mapped.keys()==selected.keys(),'Raw and mapped position coverage differs')
    for key,entry in selected.items():
        by_string = {}
        for label,record in (('raw_offsets',raw[key]),('linked_offsets',linked[key])):
            for item in record['strings']:
                idx = int(item['idx'])
                value = item['raw']
                by_string.setdefault(value,dict(raw=value,raw_offsets=[],linked_offsets=[],linked_ids=[]))[label].append(idx)
        ids = {int(x['idx']):x['ids'] for x in mapped[key]['links']}
        check(ids.keys()=={int(x['idx']) for x in linked[key]['strings']},'Raw linkage offsets disagree')
        for claim in by_string.values():
            claim['linked_ids'] = sorted({i for off in claim['linked_offsets'] for i in ids[off]})
        selected_item = dict(entry,scope=eligible[key[:2]],
                             claims=list(by_string.values()))
        work_records[key] = selected_item
    claims = archived_claims(root,{r['profile_ref'] for r in selected.values() if r['profile_ref']})
    return work_records, claims


def catalog_query(records, claims):
    signals = set()
    known_ids = set()
    known_rors = set()
    for row in records.values():
        for item in row['claims']:
            text = item['raw'] or ''
            signals.add(normalize(text))
            known_rors.update(x.lower() for x in RAW_ROR.findall(text))
            known_ids.update(institution_id(x) for x in item['linked_ids'])
    for affiliations in claims.values():
        for item in affiliations:
            signals.add(normalize(item['organization']))
            if item['identifier_type']=='ROR':
                known_rors.add(ror(item['identifier_value']))
    def array(items):
        return 'ARRAY<STRING>['+', '.join(literal(x) for x in sorted(x for x in items if x))+']'
    return f"""WITH catalog AS (
 SELECT id,ror,display_name,country_code,type,geo.city AS city,
 ARRAY(SELECT x.element FROM UNNEST(display_name_alternatives.list) x WHERE x.element IS NOT NULL) AS aliases,
 ARRAY(SELECT x.element FROM UNNEST(lineage.list) x WHERE x.element IS NOT NULL) AS lineage
 FROM `{CATALOG}` WHERE id IS NOT NULL
 ), prepared AS (
 SELECT *,ARRAY(SELECT TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(name,NFKC),r'[^\\p{{L}}\\p{{N}}]+',' '))
   FROM UNNEST(ARRAY_CONCAT([IFNULL(display_name,'')],aliases)) name) AS labels
 FROM catalog
 )
 SELECT * EXCEPT(labels),COUNT(*) OVER() AS candidate_rows
 FROM prepared
 WHERE UPPER(REGEXP_EXTRACT(id,r'([^/]+)$')) IN UNNEST({array(known_ids)})
 OR LOWER(REGEXP_EXTRACT(ror,r'(0[0-9a-z]{{6}}[0-9]{{2}})/?$')) IN UNNEST({array(known_rors)})
 OR EXISTS (
   SELECT 1 FROM UNNEST(labels) label CROSS JOIN UNNEST({array(signals)}) signal
   WHERE LENGTH(label)>=5 AND (signal=label
      OR (ARRAY_LENGTH(SPLIT(label,' '))>=2 AND LENGTH(label)>=8
          AND STRPOS(CONCAT(' ',signal,' '),CONCAT(' ',label,' '))>0))
 )
 ORDER BY id,display_name,ror
 """


class Institutions:
    def __init__(self, rows):
        self.by_id = defaultdict(list)
        self.by_ror = defaultdict(set)
        self.by_label = defaultdict(set)
        for data in rows:
            row = {k:v for k,v in data.items() if k!='candidate_rows'}
            key = institution_id(row['id'])
            if key is None:
                continue
            if row not in self.by_id[key]:
                self.by_id[key].append(row)
            public_id = ror(row['ror'])
            if public_id:
                self.by_ror[public_id].add(key)
            for name in [row['display_name'],*row['aliases']]:
                token = normalize(name)
                if len(token)>=5:
                    self.by_label[token].add(key)

    def candidates(self,text):
        norm = normalize(text)
        exact = set(self.by_label.get(norm,()))
        literal_hits = set(exact)
        for label,ids in self.by_label.items():
            if ' ' in label and len(label)>=8 and f' {label} ' in f' {norm} ':
                literal_hits.update(ids)
        rors = set()
        for code in RAW_ROR.findall(text or ''):
            rors.update(self.by_ror.get(code.lower(),()))
        return literal_hits,exact,rors

    def snapshot_match(self, ids):
        return len(ids)==1 and len(self.by_id[next(iter(ids))])==1

    def orcid_org(self,item):
        exact = self.by_label.get(normalize(item['organization']),set())
        if item['identifier_type']=='ROR':
            ids = self.by_ror.get(ror(item['identifier_value']),set())
            rule = 'orcid_ror'
        else:
            ids = exact
            rule = 'unique_exact_catalog_name'
        if not self.snapshot_match(ids):
            return dict(item,institution_id=None,institution_status='unresolved',candidate_ids=sorted(ids),
                        organization_match_basis=rule)
        key = next(iter(ids))
        country = self.by_id[key][0]['country_code']
        different_country = country and item['country'] and country!=item['country']
        return dict(item,institution_id=None if different_country else key,
                    institution_status='hold_country_conflict' if different_country else 'proposed',
                    candidate_ids=sorted(ids),organization_match_basis=rule)


def decide(item, context, appointments, catalog):
    text = item['raw']
    if not normalize(text):
        return dict(item,status='unresolved',reason='missing_raw_affiliation',proposal=None,candidates=[],
                    orcid_context=[])
    named,exact,ror_ids = catalog.candidates(text)
    linked = {institution_id(v) or v for v in item['linked_ids']}
    supported = set()
    bridges = set()
    orcid_context = []
    for job in appointments:
        inst = job['institution_id']
        label = normalize(job['organization'])
        literal_org = len(label)>=8 and ' ' in label and f' {label} ' in f' {normalize(text)} '
        if inst is None or (inst not in named|linked|ror_ids and not literal_org):
            continue
        relation = temporal_status(context['scope']['publication_date'],job['start'],job['end'])
        eligible_corroboration = job['owner_asserted'] and relation=='supported'
        orcid_context.append(dict(put_code=job['put_code'],candidate=inst,owner_asserted=job['owner_asserted'],
                                  time=relation,literal_org=literal_org))
        if eligible_corroboration:
            supported.add(inst)
            if job['organization_match_basis']=='orcid_ror' and literal_org:
                bridges.add(inst)
    raw_candidates = named|ror_ids
    candidates = raw_candidates|linked|bridges
    status,reason,proposal = 'unresolved','insufficient_explicit_evidence',None
    if context['state']=='grouped_on_hold':
        status,reason = 'held','profile_identity_on_hold'
    elif any(context['scope'][k] in (True,'true') for k in ('retraction_notice','is_retracted','indexed_retraction_doi')):
        status,reason = 'held','sensitive_work_affiliation'
    elif linked and raw_candidates and linked.isdisjoint(raw_candidates):
        status,reason = 'held','raw_name_and_source_link_disagree'
    elif len(candidates)>1:
        status,reason = 'held','competing_institution_candidates'
    elif catalog.snapshot_match(candidates):
        key = next(iter(candidates))
        if key in ror_ids:
            status,reason,proposal = 'proposed','ror_in_raw_affiliation',key
        elif key in linked and key in named:
            status,reason,proposal = 'proposed','raw_link_and_catalog_name',key
        elif key in exact and len(normalize(text).split())>=2:
            status,reason,proposal = 'proposed','exact_unique_catalog_name',key
        elif key in supported and key in named|bridges:
            status,reason,proposal = 'proposed','raw_name_and_dated_public_orcid',key
    return dict(item,status=status,reason=reason,proposal=proposal,candidates=sorted(candidates),
                literal_catalog_candidates=sorted(named),exact_catalog_candidates=sorted(exact),
                orcid_context=orcid_context)



def summarize_profiles(root, decisions, public, catalog):
    sample = read(root/'sample.json')
    output = []
    for group in sample['profiles']:
        ref = group['profile_ref']
        observed = defaultdict(lambda:dict(work_ids=set(),publication_dates=set(),claims=0))
        flags = Counter()
        for row in decisions:
            if row['profile_ref']!=ref:
                continue
            for claim in row['claims']:
                flags[claim['status']] += 1
                inst = claim['proposal']
                if inst:
                    bucket = observed[inst]
                    bucket['work_ids'].add(row['work_id'])
                    bucket['publication_dates'].add(row['scope']['publication_date'])
                    bucket['claims'] += 1
        supported = []
        for inst,record in sorted(observed.items()):
            dates = sorted(d for d in record['publication_dates'] if d)
            supported.append(dict(institution_id=inst,institution=catalog.by_id[inst][0],
                                   observed_works=len(record['work_ids']),claims=record['claims'],
                                   publication_dates=dates,source_work_ids=sorted(record['work_ids'])))
        output.append(dict(group,work_affiliation_proposals=supported,public_orcid_claims=public.get(ref,[]),
                           affiliation_decisions=dict(flags)))
    save(root/'profile-affiliations.json',output)

def resolve(root):
    records,public = load_evidence(root)
    check(read(root/'sources-before.json')==evidence_snapshots(),'Evidence sources changed before catalog query')
    values = run(root,'institution_catalog',catalog_query(records,public))
    check(not values or all(int(r['candidate_rows'])==len(values) for r in values),
          'Institution catalog candidates were truncated')
    check(read(root/'sources-before.json')==evidence_snapshots(),'Evidence sources changed during institution lookup')
    catalog = Institutions(values)
    public = {key:[catalog.orcid_org(item) for item in items] for key,items in public.items()}
    save(root/'public-orcid-affiliations.json',public)
    decisions = []
    for context in records.values():
        jobs = public.get(context['profile_ref'],[])
        items = context['claims'] or [dict(raw=None,linked_ids=[],raw_offsets=[],linked_offsets=[])]
        row = dict(context)
        row['claims'] = []
        for item in items:
            comparison = decide(item,context,[],catalog)
            combined = decide(item,context,jobs,catalog)
            row['claims'].append(dict(combined,raw_only_status=comparison['status'],
                                      raw_only_reason=comparison['reason'],raw_only_proposal=comparison['proposal']))
        decisions.append(row)
    save(root/'decisions.json',decisions)
    summarize_profiles(root,decisions,public,catalog)
    columns = ('work_id','source_updated_at','author_offset','profile_ref','state','stratum',
               'disposition','raw','status','reason','proposal','candidates','raw_only_status','orcid_context')
    with (root/'review.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=columns,extrasaction='ignore')
        writer.writeheader()
        for row in decisions:
            for a in row['claims']:
                flat = dict(row,**a)
                for field in ('candidates','orcid_context'):
                    flat[field] = json.dumps(flat[field],ensure_ascii=False,separators=(',',':'))
                writer.writerow(flat)
    actual = [a for row in decisions for a in row['claims']]
    check(len(records)==len(decisions) and all(not a['proposal'] or a['status']=='proposed' for a in actual),
          'Institution decision lost a position or produced a held assignment')
    entries = [json.loads(line) for line in (root/'publication-ledger.jsonl').read_text().splitlines()]
    costs = [e for e in entries if e['event']=='query_actual']
    known = {e['stage']:e for e in entries if e['event']=='query_plan'}
    check({e['job'] for e in costs}=={e['job'] for e in entries if e['event']=='query_submitted'}
          and all(e['billed_bytes']<=known[e['stage']]['cap'] and not e['error'] for e in costs),
          'Unreconciled or over-cap pilot query')
    check(all(digest(root/'sql'/f'{k}.sql')==v['query_hash'] for k,v in known.items()),
          'Recorded pilot query definition changed')
    billed = sum(e['billed_bytes'] for e in costs)
    prior = read(PUBLISHED/'audit.json')['estimated_cumulative_with_first_month_usd']
    estimates = dict(query_jobs=len(costs),billed_bytes=billed,estimated_usd=billed*RATE/TIB,
                     estimate_cumulative_usd=prior+billed*RATE/TIB)
    audit = dict(**estimates,positions=len(records),works=len({k[:2] for k in records}),
                 profiles=len({r['profile_ref'] for r in decisions if r['profile_ref']}),
                 raw_claims=sum(a['raw'] is not None for a in actual),
                 claim_decisions=len(actual),states=dict(Counter(a['status'] for a in actual)),
                 reasons=dict(Counter(a['reason'] for a in actual)),
                 raw_only_states=dict(Counter(a['raw_only_status'] for a in actual)),
                 proposed_with_orcid=sum(a['reason']=='raw_name_and_dated_public_orcid' for a in actual),
                 claim_decisions_with_orcid_context=sum(bool(a['orcid_context']) for a in actual),
                 claim_decisions_with_date_supported_owner_orcid=sum(
                   any(c['owner_asserted'] and c['time']=='supported' for c in a['orcid_context']) for a in actual),
                 public_affiliation_accounts=sum(bool(x) for x in public.values()),
                 archive_accounts=sum(r['status']=='archived_public_employment' for r in read(root/'public-orcid-coverage.json')),
                 public_affiliation_claims=sum(map(len,public.values())),
                 public_organization_matches=sum(j['institution_status']=='proposed' for jobs in public.values() for j in jobs),
                 candidate_rows=len(values))
    save(root/'audit.json',audit)
    print(audit,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    resolve(parser.parse_args().root)
