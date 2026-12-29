"""Cache exact DOI author lists and public account names for the hold census."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
from hashlib import sha256
import io
import json
import os
import re
from threading import Lock
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from .compatible_names import compare
from .evidence import orcid
from .extract import REGION, bq, check
from .full_export import temporary_table
from .orcid_misalignment_extract import ROOT
from .orcid_review import doi, orcid_path
from .publish_2026 import digest, now, read, show
from .scope_reconciliation import save

CROSSREF = 'https://api.crossref.org/works'
ORCID = 'https://pub.orcid.org/v3.0/'
PMC = 'https://www.ebi.ac.uk/europepmc/webservices/rest/search'
COLUMNS = ('profile_ref','w','ts','doi','account','canonical_name','decision','distinct_name',
           'coauthor_candidate','raw_names_json','observations_json','blockers_json','held_bylines')
TARGET = '10.21603/2308-4057-2024-1-599'


def pages(ref,n,columns,*,page=1500,start=0,workers=8):
    csv.field_size_limit(16*2**20)

    def fetch(offset):
        count = min(page,start+n-offset)
        collected = []
        while len(collected) < count:
            position, remaining = offset + len(collected), count - len(collected)
            for _ in range(3):
                response = bq('--format=csv','head','--table',f'--start_row={position}',f'--max_rows={remaining}',ref)
                if response.returncode!=0:
                    continue
                data = csv.reader(io.StringIO(response.stdout))
                check(tuple(next(data,[]))==columns,'Export archive columns changed')
                rows = list(data)
                if 0 < len(rows) <= remaining:
                    collected.extend(rows)
                    break
            else:
                raise RuntimeError(f'Export archive page at offset {position} was incomplete')
        return collected

    with ThreadPoolExecutor(max_workers=workers) as pool:
        yield from pool.map(fetch,range(start,start+n,page))


def export_assignments():
    out = ROOT/'published-position-evidence.csv.gz'
    receipt = ROOT/'published-position-archive.json'
    if receipt.exists():
        check(digest(out)==read(receipt)['sha256'],'Published position archive changed')
        return out
    ref = temporary_table(read(ROOT/'results/45misalignment_published_positions_temp.json')['job'])
    meta = show(ref)
    check(meta['location']==REGION,'Position evidence is in an unexpected region')
    n = int(meta['numRows'])
    columns = ('work_id','ts','author_offset','profile_ref','profile_state','reason_code')
    tmp = out.with_suffix('.partial.gz')
    seen = set()
    with gzip.open(tmp,'wt',encoding='utf-8',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for rows in pages(ref,n,columns):
            for row in rows:
                key = tuple(row[:3])
                check(key not in seen and row[3],'Missing or duplicate published byline')
                seen.add(key)
            writer.writerows(rows)
    check(len(seen)==n,'Position count changed during export')
    tmp.replace(out)
    save(receipt,dict(table=ref,rows=n,sha256=digest(out)))
    return out


def export_context():
    out = ROOT/'paper-review-context.csv.gz'
    receipt = ROOT/'paper-review-context-archive.json'
    if receipt.exists():
        check(digest(out)==read(receipt)['sha256'],'Paper review context changed')
        return out
    ref = temporary_table(read(ROOT/'results/47misalignment_review_context_temp.json')['job'])
    meta = show(ref)
    check(meta['location']==REGION,'Paper evidence is in an unexpected region')
    n = int(meta['numRows'])
    columns = ('work_number','ts','title','publication_date','affiliations_json')
    seen = set()
    tmp = out.with_suffix('.partial.gz')
    with gzip.open(tmp,'wt',encoding='utf-8',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for rows in pages(ref,n,columns,page=700):
            for row in rows:
                key = tuple(row[:2])
                check(key not in seen,'Duplicate exact work version in paper review context')
                seen.add(key)
            writer.writerows(rows)
    check(len(seen)==n,'Paper context count changed during export')
    tmp.replace(out)
    save(receipt,dict(table=ref,rows=n,sha256=digest(out)))
    return out


def export():
    out = ROOT/'candidate-history.ndjson.gz'
    receipt = ROOT/'candidate-history-archive.json'
    if receipt.exists():
        check(digest(out)==read(receipt)['sha256'],'Candidate history archive changed')
        return out
    ref = temporary_table(read(ROOT/'results/44misalignment_export_temp.json')['job'])
    meta = show(ref)
    check(meta['location']==REGION,'Candidate evidence is in an unexpected region')
    n = int(meta['numRows'])
    tmp = out.with_suffix('.partial.gz')
    unique = set()
    candidate_pairs = 0
    with gzip.open(tmp,'wt',encoding='utf-8') as stream:
        for rows in pages(ref,n,COLUMNS):
            for values in rows:
                item = dict(zip(COLUMNS,values,strict=True))
                k = (item['profile_ref'],item['w'],item['ts'])
                check(k not in unique,'Duplicate candidate work version')
                unique.add(k)
                for name in ('distinct_name','coauthor_candidate'):
                    item[name] = item[name].casefold()=='true'
                for name in ('raw_names','observations','blockers'):
                    item[name] = json.loads(item.pop(name+'_json'))
                item['held_bylines'] = int(item['held_bylines'])
                item['doi'] = clean_doi(item['doi'])
                candidate_pairs += item['coauthor_candidate']
                stream.write(json.dumps(item,ensure_ascii=False,separators=(',',':'))+'\n')
    expected = sum(int(r['candidate_profile_work_pairs']) for r in read(ROOT/'results/43misalignment_counts.json'))
    check(len(unique)==n and candidate_pairs==expected,'Export differs from census')
    tmp.replace(out)
    save(receipt,dict(table=ref,rows=n,candidate_pairs=candidate_pairs,sha256=digest(out)))
    return out


def clean_doi(value):
    value = doi(value)
    return value if value and re.fullmatch(r'10\.\d{4,9}/\S+',value) and len(value)<=300 else None


class Service:
    def __init__(self,name,pace):
        self.name = name
        self.pace = pace
        self.next = 0
        self.guard = Lock()
        self.cache = ROOT/'public-cache'/name
        self.cache.mkdir(mode=0o700,parents=True,exist_ok=True)

    def fetch(self,url,project):
        artifact = self.cache/(sha256(url.encode()).hexdigest()+'.json')
        if artifact.exists() and (record:=read(artifact))['status'] in {'ok','not_found'}:
            return record
        attempts = []
        body = None
        code = None
        for retry in range(3):
            with self.guard:
                sleep(max(0,self.next-monotonic()))
                self.next = monotonic()+self.pace
            try:
                request = Request(url,headers={'Accept':'application/json','User-Agent':'OpenAlex authorship evidence review'})
                with urlopen(request,timeout=18) as response:
                    body = json.load(response)
                    attempts.append(dict(at=now(),http=response.status))
                    break
            except HTTPError as error:
                code = error.code
                attempts.append(dict(at=now(),http=code))
                if code not in {429,500,502,503,504}:
                    break
                retry_after = error.headers.get('Retry-After','')
                pause = min(60,int(retry_after)) if retry_after.isdigit() else 2**(retry+1)
                with self.guard:
                    self.next = max(self.next,monotonic()+pause)
            except (URLError,TimeoutError,ValueError) as error:
                attempts.append(dict(at=now(),error=type(error).__name__))
        record = dict(url=url,attempts=attempts,status='ok' if body is not None else 'not_found' if code==404 else 'unavailable',
                      data=project(body) if body is not None else None)
        save(artifact,record)
        return record


def normalize_author(given,family,account=None,authenticated=False):
    return dict(name=' '.join(s for s in (given,family) if s),account=orcid(account),authenticated=authenticated)


def crossref_items(payload):
    records = {}
    for article in payload.get('message',{}).get('items',[]):
        d = clean_doi(article.get('DOI'))
        if d:
            records[d] = dict(source=CROSSREF+'/'+quote(d,safe='/'),title=(article.get('title') or [''])[0],
                              authors=[normalize_author(a.get('given'),a.get('family'),a.get('ORCID'),
                                                        a.get('authenticated-orcid') is True)
                                       for a in article.get('author',[])])
    return records


def pubmed_items(payload):
    records = {}
    for article in payload.get('resultList',{}).get('result',[]):
        d = clean_doi(article.get('doi'))
        if d and article.get('source')=='MED' and article.get('pmid'):
            records[d] = dict(source='https://pubmed.ncbi.nlm.nih.gov/'+str(article['pmid'])+'/',
                              title=article.get('title',''),authors=[normalize_author(
                                  a.get('firstName'),a.get('lastName'),(a.get('authorId') or {}).get('value'))
                                  for a in article.get('authorList',{}).get('author',[])])
    return records


def expanded_owners(payload):
    out = {}
    for row in payload.get('expanded-result') or []:
        account = orcid(row.get('orcid-id'))
        name = ' '.join(x for x in (row.get('given-names'),row.get('family-names')) if x)
        if account:
            out[account] = [name] if name else []
    return out


def batches(items,size):
    for i in range(0,len(items),size):
        yield items[i:i+size]


def compatible(left,right):
    return compare(left,right)[0]=='compatible'


def unique_position(authors,name):
    positions = [i for i,a in enumerate(authors) if compatible(a['name'],name)]
    return positions[0] if len(positions)==1 else None


def align(row, record, names):
    """Find unique name matches for distinct people on the same DOI."""
    authors = record['authors']
    raw = row['raw_names']
    correct = {i for i,a in enumerate(authors) if any(compatible(a['name'],name) for name in names)}
    raw_correct = {i for i,name in enumerate(raw) if any(compatible(name,alias) for alias in names)}
    if len(correct)!=1 or len(raw_correct)!=1:
        return {}
    owner = next(iter(correct))
    owner_offset = next(iter(raw_correct))
    if unique_position(authors,raw[owner_offset])!=owner or authors[owner]['account'] not in (None,row['account']):
        return {}
    out = {}
    for observed in row['observations']:
        k = observed['k']
        name = observed['raw_name']
        if observed['account']!=row['account'] or k==owner_offset or not name:
            continue
        wrong = unique_position(authors,name)
        if wrong is None or wrong==owner or sum(compatible(name,x) for x in raw)!=1:
            continue
        if authors[wrong]['account']==row['account'] and authors[wrong]['authenticated']:
            continue
        if not any(compare(name,alias)[0]=='conflict' for alias in names) or any(compatible(name,alias) for alias in names):
            continue
        out[k] = dict(raw_offset=k,owner_offset=owner_offset,raw_name=name,owner_name=raw[owner_offset],
                      public_offset=wrong,public_owner_offset=owner,published_name=authors[wrong]['name'],
                      published_owner_name=authors[owner]['name'],published_account=authors[wrong]['account'],
                      published_owner_account=authors[owner]['account'],source=record['source'],title=record['title'])
    return out


def download(archive,limit=None):
    rows = []
    with gzip.open(archive,'rt',encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row['coauthor_candidate'] and row['doi']:
                rows.append(row)
    work_ids = sorted({r['doi'] for r in rows},key=lambda d:(d!=TARGET,d))
    if limit is not None:
        work_ids = work_ids[:limit]
    cross = Service('crossref',1.05)
    pmc = Service('pubmed',0.4)
    owners = Service('orcid',0.14)
    public = defaultdict(list)
    missing = []
    previously_requested = set()
    for path in cross.cache.glob('*.json'):
        cached = read(path)
        if cached['status']!='ok':
            continue
        filters = parse_qs(urlsplit(cached['url']).query).get('filter',[''])[0]
        previously_requested.update(part[4:] for part in filters.split(',') if part.startswith('doi:'))
        for d,record in cached['data'].items():
            if record['authors']:
                public[d].append(record)

    def crossref(group):
        params = dict(filter=','.join('doi:'+d for d in group),select='DOI,title,author',rows=len(group))
        url = CROSSREF+'?'+urlencode(params)
        answer = cross.fetch(url,crossref_items)
        if answer['status']!='ok' and len(group)>1 and answer['attempts'][-1].get('http') in {400,414}:
            mid = len(group)//2
            crossref(group[:mid])
            crossref(group[mid:])
            return
        documents = answer['data'] or {}
        for d in group:
            if d in documents and documents[d]['authors']:
                public[d].append(documents[d])
            else:
                missing.append(d)

    missing.extend(d for d in work_ids if d in previously_requested and not public[d])
    remaining = [d for d in work_ids if d not in previously_requested]
    for index,group in enumerate(batches(remaining,160),1):
        crossref(group)
        if index%20==0:
            print(f'Crossref exact DOI batches processed {index:,}/{(len(remaining)+159)//160:,}',flush=True)
    eligible = set(work_ids)
    shortlist = [row for row in rows if row['doi'] in eligible]
    fallback = set(missing)
    fallback.update(r['doi'] for r in shortlist if not any(align(r,record,[r['canonical_name']])
                    for record in public[r['doi']]))
    for index,group in enumerate(batches(sorted(fallback),75),1):
        params = dict(query='SRC:MED AND ('+' OR '.join(f'DOI:"{d}"' for d in group)+')',
                      resultType='core',format='json',pageSize=100)
        answer = pmc.fetch(PMC+'?'+urlencode(params),pubmed_items)
        for d,record in (answer['data'] or {}).items():
            if d in group and record['authors']:
                public[d].append(record)
        if index%20==0:
            print(f'PubMed fallback DOI batches processed {index:,}/{(len(fallback)+74)//75:,}',flush=True)
    save(ROOT/'public-doi-evidence.json',dict(public))
    candidates = sorted({r['account'] for r in shortlist if orcid(r['account']) and
                         any(align(r,record,[r['canonical_name']]) for record in public[r['doi']])},
                        key=lambda account:(account!='0000000290611256',account))
    print(dict(requested_dois=len(work_ids),dois_with_author_lists=sum(bool(public[d]) for d in work_ids),
               pubmed_fallback_dois=len(fallback),account_lookups=len(candidates)),flush=True)

    def owner_group(group):
        params = dict(q=' OR '.join('orcid:'+orcid_path(a) for a in group),rows=len(group))
        result = owners.fetch(ORCID+'expanded-search/?'+urlencode(params),expanded_owners)
        observed = result['data'] or {}
        return {a:dict(names=observed.get(a,[]),status='ok' if a in observed else
                       ('no_public_name' if result['status']=='ok' else result['status']),
                       source='https://orcid.org/'+orcid_path(a)) for a in group}

    names = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for index,result in enumerate(pool.map(owner_group,batches(candidates,80)),1):
            names.update(result)
            if index%20==0:
                print(f'Public ORCID records checked {len(names):,}/{len(candidates):,}',flush=True)
    save(ROOT/'public-orcid-evidence.json',names)
    save(ROOT/'lookup-coverage.json',dict(candidate_dois=len({r['doi'] for r in rows}),requested_dois=len(work_ids),
         crossref_author_lists=sum(any(x['source'].startswith(CROSSREF) for x in public[d]) for d in work_ids),
         pubmed_author_lists=sum(any(x['source'].startswith('https://pubmed.') for x in public[d]) for d in work_ids),
         pubmed_fallback_dois=len(fallback),candidate_accounts=len(candidates),
         public_account_names=sum(bool(row['names']) for row in names.values())))


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export-only',action='store_true')
    parser.add_argument('--assignments-only',action='store_true')
    parser.add_argument('--context-only',action='store_true')
    parser.add_argument('--limit',type=int)
    args = parser.parse_args()
    if args.assignments_only:
        export_assignments()
    elif args.context_only:
        export_context()
    else:
        archive = export()
        if not args.export_only:
            download(archive,args.limit)
