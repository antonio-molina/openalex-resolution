"""Extract only DOI-matched public author metadata from PubMed Central XML."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from urllib.error import URLError
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from .evidence import orcid
from .orcid_misalignment_evidence import clean_doi
from .publish_2026 import read
from .representative_history_truth import contacts
from .scope_reconciliation import save


def project(article,doi,pmc):
    metadata=article.find('./front/article-meta')
    if metadata is None or not any(clean_doi(node.text)==doi
        for node in metadata.findall('article-id') if node.get('pub-id-type')=='doi'):
        return None
    references={node.get('id'):node for node in metadata.iter() if node.get('id')}
    authors=[]
    for row in metadata.findall('./contrib-group/contrib'):
        if row.get('contrib-type','author')!='author':
            continue
        identifiers=[(value,node.get('authenticated','').lower()=='true')
                     for node in row.findall('contrib-id') if node.get('contrib-id-type','').lower()=='orcid'
                     if (value:=orcid(node.text))]
        ids={value for value,_ in identifiers}
        account=next(iter(ids)) if len(ids)==1 else None
        name=row.find('name')
        if name is None:
            name=row.find('./name-alternatives/name')
        links=[references[rid] for x in row.findall('xref') if x.get('ref-type') in ('corresp','aff')
               for rid in x.get('rid','').split() if rid in references]
        contact_text=[''.join(n.itertext()) for section in [row,*links] for n in section.findall('.//email')]
        authors.append(dict(first=name.findtext('given-names') if name is not None else None,
                            last=name.findtext('surname') if name is not None else None,
                            account=account,authenticated=bool(account and any(v==account and a for v,a in identifiers)),
                            unique_contacts=contacts(contact_text)))
    return dict(index='PubMed Central XML',source=f'https://pmc.ncbi.nlm.nih.gov/articles/{pmc}/',authors=authors)


def collect(root: Path, indexed):
    cache=root/'public-cache'/'pmc'
    cache.mkdir(parents=True,exist_ok=True)

    def publication(item):
        doi,row=item
        pmc=row.get('pmc')
        if not pmc or not re.fullmatch(r'PMC[0-9]+',pmc):
            return doi,None
        path=cache/f'{pmc}.json'
        if path.exists():
            return doi,read(path)
        url=f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML'
        try:
            with urlopen(Request(url,headers={'Accept':'application/xml','User-Agent':'OpenAlex authorship evidence review'}),timeout=12) as result:
                data=result.read(4*1024*1024+1)
            record=project(ET.fromstring(data),doi,pmc) if len(data)<=4*1024*1024 else None
            receipt=dict(url=url,status='ok' if record else 'no_matching_metadata',record=record)
        except (URLError,TimeoutError,ET.ParseError) as error:
            receipt=dict(url=url,status='unavailable',http=getattr(error,'code',None),error=type(error).__name__)
        save(path,receipt)
        return doi,receipt

    with ThreadPoolExecutor(max_workers=5) as pool:
        return {doi:entry for doi,entry in pool.map(publication,sorted(indexed.items())) if entry}
