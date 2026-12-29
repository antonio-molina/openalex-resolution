"""Archive author-specific affiliations from independent public records."""
from collections import defaultdict
import os
from urllib.parse import urlencode

from .account_index import ROOT
from .compatible_names import compare
from .orcid_misalignment_evidence import batches, clean_doi
from .publish_2026 import read
from .representative_history_truth import CONTACT, PMC, fetch
from .scope_reconciliation import save


def main():
    focal=defaultdict(set)
    for r in read(ROOT/'validation-panel.json')['sample']:
        for key in ('left','right'):
            row=r[key]
            if doi:=clean_doi(row['doi']):
                focal[doi].add(row['raw_name'])
    evidence={}
    receipts=[]
    for group in batches(sorted(focal),18):
        url=PMC+'?'+urlencode({'query':' OR '.join(f'DOI:"{d}"' for d in group),
                                'format':'json','resultType':'core','pageSize':'35'})
        result=fetch(url)
        receipts.append(dict(dois=group,status=result['status']))
        for work in result.get('value',{}).get('resultList',{}).get('result',[]):
            doi=clean_doi(work.get('doi'))
            if doi not in focal:
                continue
            authors=work.get('authorList',{}).get('author',[])
            for name in sorted(focal[doi]):
                found=[a for a in authors if compare(name,' '.join(a.get(k,'') for k in ('firstName','lastName')))[0]=='compatible']
                if len(found)!=1:
                    continue
                a=found[0]
                affiliations=[x['affiliation'] for x in a.get('authorAffiliationDetailsList',{}).get('authorAffiliation',[])
                              if x.get('affiliation')]
                source='https://pubmed.ncbi.nlm.nih.gov/'+str(work['pmid'])+'/' if work.get('pmid') else 'https://doi.org/'+doi
                evidence.setdefault(doi,{})[name]=dict(source=source,name=a.get('fullName'),
                    account=(a.get('authorId') or {}).get('value'),
                    affiliations=[CONTACT.sub('[email redacted]',text) for text in affiliations])
    save(ROOT/'public-positions.json',dict(positions=evidence,requests=receipts))


if __name__=='__main__':
    os.umask(0o077)
    main()
