"""Verify frozen proposals against public Crossref and PubMed records."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError
import xml.etree.ElementTree as ET

from . import orcid_misalignment_evidence as registry
from .compatible_names import compare
from .established_retrieval_followup import ROOT, PILOT
from .established_retrieval_truth import inputs, position
from .evidence import orcid
from .extract import check
from .likely_match_truth import FrozenService
from .publish_2026 import read
from .representative_history_truth import contacts, pmc_group
from .scope_reconciliation import save

CROSSREF = 'https://api.crossref.org/works/'
MATCH = 'verified_match'
MISMATCH = 'verified_mismatch'
SUPPORTED = 'publisher_supported_match'
UNVERIFIED = 'unverified'


def crossref_message(body):
    record = body.get('message', {})
    titles=record.get('title') or []
    title=titles[0] if isinstance(titles,list) and titles else (titles or None)
    return dict(doi=registry.clean_doi(record.get('DOI')),title=title,authors=[
        dict(first=row.get('given'),last=row.get('family'),account=orcid(row.get('ORCID')),
             authenticated=row.get('authenticated-orcid') is True,
             affiliations=[re.sub(r'[\w.+-]+@[\w.-]+','[email redacted]',a['name'])
                           for a in (row.get('affiliation') or []) if a.get('name')],
             unique_contacts=contacts([a['name'] for a in (row.get('affiliation') or []) if a.get('name')]))
        for row in record.get('author', [])])


def gather(dois):
    registry.ROOT = ROOT
    service = FrozenService('crossref', .24)

    def crossref(doi):
        return doi,service.fetch(CROSSREF+quote(doi,safe='/'),crossref_message)

    def pubmed(part):
        cache = ROOT/'public-cache'/'pubmed'/f'{dois.index(part[0]):04d}.json'
        found = pmc_group(part)
        found['found'] = {d:r for d,r in found['found'].items() if r['source'].startswith('https://pubmed.ncbi.nlm.nih.gov/')}
        cache.parent.mkdir(parents=True,exist_ok=True)
        save(cache,found)
        return found

    records = defaultdict(list)
    with ThreadPoolExecutor(max_workers=8) as pool:
        batches = [pool.submit(pubmed,part) for part in registry.batches(dois,12)]
        crossrefs = dict(pool.map(crossref,dois))
        groups = [f.result() for f in batches]
    for doi,response in crossrefs.items():
        data=response.get('data') or {}
        if data.get('doi')==doi:
            records[doi].append(dict(source=response['url'],authors=data['authors'],index='Crossref'))
    for batch in groups:
        for doi,record in batch['found'].items():
            records[doi].append(dict(record,index='PubMed'))
    return records,dict(requested_dois=len(dois),crossref_records=sum(any(r['index']=='Crossref' for r in records[d]) for d in dois),
        crossref_status=dict(Counter(r['status'] for r in crossrefs.values())),
        pubmed_records=sum(any(r['index']=='PubMed' for r in records[d]) for d in dois),
        pubmed_status=dict(Counter(b['status'] for b in groups)))


def aligned(row,records):
    result = []
    for record in records:
        authors=record['authors']
        matches=[i for i,a in enumerate(authors) if compare(row['raw_name'],
                 ' '.join(x for x in (a.get('first'),a.get('last')) if x))[0]=='compatible']
        if len(matches)!=1:
            continue
        index=matches[0]
        if index!=row['k']:
            if row.get('raw_name_occurrences')!=1:
                continue
            aligned_neighbors=0
            offset=index-row['k']
            for neighbor in row.get('neighbors',()):
                peer_index=neighbor['k']+offset
                if 0<=peer_index<len(authors):
                    other=authors[peer_index]
                    full_name=' '.join(x for x in (other.get('first'),other.get('last')) if x)
                    aligned_neighbors+=compare(neighbor['name'],full_name)[0]=='compatible'
            if aligned_neighbors<2:
                continue
        a=authors[index]
        account=a['account']
        if account and sum(x['account']==account for x in authors)>1:
            continue
        shared=Counter(c for author in authors for c in author['unique_contacts'])
        result.append(dict(source=record['source'],index=record['index'],account=account,
             authenticated=a['authenticated'],unique_contacts=[c for c in a['unique_contacts'] if shared[c]==1],
             authenticated_accounts=sorted({x['account'] for x in authors if x['account'] and x['authenticated']})))
    return result


def pubmed_xml(public):
    """Read PubMed XML by the already DOI-matched PubMed identifiers."""
    links = {r['source'].rstrip('/').rsplit('/',1)[1]:d for d,rows in public.items() for r in rows if r['index']=='PubMed'}
    recovered = {}
    failed = []
    for group in registry.batches(sorted(links),20):
        url = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?' + urlencode(
            dict(db='pubmed',id=','.join(group),retmode='xml'))
        try:
            with urlopen(Request(url,headers={'Accept':'application/xml','User-Agent':'OpenAlex authorship evidence review'}),timeout=15) as result:
                content=ET.fromstring(result.read())
        except (URLError,TimeoutError,ET.ParseError) as error:
            failed.append(dict(url=url,error=type(error).__name__,http=getattr(error,'code',None)))
            continue
        for article in content.findall('PubmedArticle'):
            pid=article.findtext('./MedlineCitation/PMID')
            d=links.get(pid)
            ids={registry.clean_doi(x.text) for x in article.findall('./PubmedData/ArticleIdList/ArticleId') if x.get('IdType')=='doi'}
            if d not in ids or not d:
                continue
            authors=[]
            for row in article.findall('./MedlineCitation/Article/AuthorList/Author'):
                accounts={orcid(x.text) for x in row.findall('Identifier') if x.get('Source','').upper()=='ORCID'}-{None}
                authors.append(dict(first=row.findtext('ForeName'), last=row.findtext('LastName'),
                    account=next(iter(accounts)) if len(accounts)==1 else None, authenticated=False,
                    unique_contacts=contacts([''.join(a.itertext()) for a in row.findall('./AffiliationInfo/Affiliation')])))
            pmc=next((x.text for x in article.findall('./PubmedData/ArticleIdList/ArticleId')
                      if x.get('IdType')=='pmc'),None)
            recovered[d]=dict(source=f'https://pubmed.ncbi.nlm.nih.gov/{pid}/',index='PubMed XML',authors=authors,pmc=pmc)
    return dict(records=recovered,errors=failed,requested=len(links))


def compare_public(left,right,public):
    observations=[]
    doi=registry.clean_doi(left['doi'])
    aa=aligned(left,public[doi])
    for peer in right:
        peer_doi=registry.clean_doi(peer['doi'])
        if not doi or not peer_doi or doi==peer_doi:
            continue
        bb=aligned(peer,public[peer_doi])
        observed_left={x['account'] for x in aa if x['account']}
        observed_right={x['account'] for x in bb if x['account']}
        verified_left={x['account'] for x in aa if x['account'] and x['authenticated']}
        verified_right={x['account'] for x in bb if x['account'] and x['authenticated']}
        coauthor_record=[x['source'] for x in aa+bb if verified_left|verified_right <= set(x['authenticated_accounts'])]
        unique_contacts={c for a in aa for c in a['unique_contacts']}&{c for b in bb for c in b['unique_contacts']}
        verdict,reason=UNVERIFIED,'no_independent_binding'
        if len(verified_left)==len(verified_right)==1 and verified_left!=verified_right and coauthor_record:
            verdict,reason=MISMATCH,'distinct_authenticated_authors_coauthor_one_checked_paper'
        elif len(verified_left)==1 and observed_left==verified_left==observed_right==verified_right:
            verdict,reason=MATCH,'same_authenticated_orcid_at_both_published_author_positions'
        elif unique_contacts and len(observed_left|observed_right)<=1:
            verdict,reason=MATCH,'same_contact_unique_to_both_published_author_positions'
        elif len(observed_left)==1 and observed_left==observed_right:
            verdict,reason=SUPPORTED,'same_published_orcid_authentication_incomplete'
        elif observed_left and observed_right and not observed_left&observed_right:
            reason='different_published_orcids_identity_conflict_requires_confirmation'
        elif not aa or not bb:
            reason='one_or_both_published_author_positions_not_uniquely_aligned'
        observations.append(dict(verdict=verdict,reason=reason,incoming_doi=doi,witness_doi=peer_doi,
            published_incoming_accounts=sorted(observed_left),published_witness_accounts=sorted(observed_right),
            aligned_incoming_sources=[x['source'] for x in aa],aligned_witness_sources=[x['source'] for x in bb],
            sources=sorted({x['source'] for x in aa+bb})))
    outcomes={r['verdict'] for r in observations}
    if {MATCH,MISMATCH}<=outcomes:
        return dict(verdict=UNVERIFIED,reason='individual_public_checks_conflict',pairs=observations)
    for result in (MISMATCH,MATCH,SUPPORTED):
        if result in outcomes:
            chosen=next(r for r in observations if r['verdict']==result)
            return dict(chosen,pairs=observations)
    return dict(verdict=UNVERIFIED,reason='public_records_do_not_confirm_identity',pairs=observations)


def panel():
    cases,evidence=inputs()
    original={tuple(r['key']):r for r in read(PILOT/'independent-truth.json')}
    selected=[c for c in cases if c['result']=='held_profile' or
              (c['result']=='newly_established' and original[position(c)]['verdict']==UNVERIFIED)]
    check(len(selected)==19,'Unexpected verification panel')
    return selected,evidence


def witnesses(case,evidence):
    if not case.get('best'):
        return []
    return [evidence[position(w)] for w in case['best']['witnesses'] if position(w) in evidence]


def collect():
    original,evidence=panel()
    items=original
    receipt=ROOT/'results'/'34cases.json'
    if receipt.exists():
        items=original+[json.loads(r['payload']) for r in read(receipt)]
    dois=sorted({registry.clean_doi(r['doi']) for c in items
                 for r in [evidence[position(c)],*witnesses(c,evidence)]}-{None})
    public,counts=gather(dois)
    save(ROOT/'publisher-evidence.json',dict(records=public,coverage=counts))


if __name__ == '__main__':
    os.umask(0o077)
    ROOT.mkdir(parents=True,exist_ok=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pubmed-xml',action='store_true')
    if parser.parse_args().pubmed_xml:
        save(ROOT/'pubmed-xml-evidence.json',pubmed_xml(read(ROOT/'publisher-evidence.json')['records']))
    else:
        collect()
