"""Propose reversible evidence corrections and hold removals from public metadata."""
from collections import Counter, defaultdict
import csv
import gzip
import json
import os

from .extract import RATE, TIB, check
from .orcid_misalignment_evidence import ROOT, align, compatible, unique_position
from .orcid_review import orcid_path
from .provisional_seed_pilot_reports import sample
from .publish_2026 import digest, read
from .representative_history_extract import storage_receipt
from .scope_reconciliation import save
from .seed_affiliation_review_html import e,external,item_list,write_report

ALLOWED_BLOCKERS = {'incompatible_full_names','name_compatibility_unresolved','repeated_author_positions'}


def correction(row,record,claims,public,owner):
    p = claims['raw_offset']
    q = claims['owner_offset']
    for article in public:
        authors = article['authors']
        a = unique_position(authors,row['raw_names'][p])
        b = unique_position(authors,row['raw_names'][q])
        if a is not None and authors[a]['authenticated'] and authors[a]['account']==row['account']:
            return None
        if b is not None and authors[b]['account'] not in (None,row['account']):
            return None
    observation = next(o for o in row['observations'] if o['k']==p)
    original_id = orcid_path(row['account'])
    return dict(work_id='https://openalex.org/W'+row['w'],source_updated_at=row['ts'],author_offset=p,
                owner_offset=q,wrong_raw_name=row['raw_names'][p],owner_raw_name=row['raw_names'][q],
                reported_orcid=original_id,effective_orcid=None,owner_profile_ref=row['profile_ref'],
                member_of_owner_profile=observation['member'],doi=row['doi'],metadata=claims,
                sources=[owner['source'],record['source']],
                explanation=f'This byline is listed as {row["raw_names"][p]}. The same article lists '
                            f'{row["raw_names"][q]} as a separate author, and the public ORCID record '
                            f'identifies {row["raw_names"][q]} as the holder of {original_id}. '
                            'The reported ORCID is excluded from evidence for this byline.')


def assess(history,public,accounts,previous_reasons):
    releases = []
    rejected = []
    corrections = []
    for ref,rows in sorted(history.items()):
        frame = rows[0]
        owner = accounts.get(frame['account'],{})
        names = owner.get('names',[])
        facts = dict(profile_ref=ref,canonical_name=frame['canonical_name'],held_bylines=frame['held_bylines'],
                     account=orcid_path(frame['account']),work_count=len(rows),owner=owner)
        if not names:
            candidate_works = [r for r in rows if r['coauthor_candidate']]
            if owner:
                reason = 'public_orcid_name_unavailable'
            elif any(public.get(r['doi']) for r in candidate_works):
                reason = 'no_unique_separate_authors_in_public_metadata'
            else:
                reason = 'no_public_doi_author_list'
            rejected.append(dict(facts,reason=reason,
                                 example=next((r for r in rows if r['coauthor_candidate']),frame)))
            continue
        residual = Counter()
        if not any(compatible(frame['canonical_name'],alias) for alias in names):
            residual['registered_owner_differs_from_profile_name'] += 1
        found = []
        owner_members = 0
        for row in rows:
            doc = public.get(row['doi'],[]) if row['coauthor_candidate'] else []
            evidence = {}
            for record in doc:
                for offset,item in align(row,record,names).items():
                    if offset not in evidence and (proposed:=correction(row,record,item,doc,owner)):
                        evidence[offset] = proposed
            found.extend(evidence.values())
            retained_owner_positions = 0
            for position in row['observations']:
                matches = any(compatible(position['raw_name'],alias) for alias in names)
                if position['member'] and matches:
                    owner_members += 1
                if position['k'] in evidence:
                    if position['member']:
                        residual['confirmed_wrong_position_is_a_profile_member']+=1
                elif not matches:
                    residual['unverified_account_or_member_name']+=1
                elif position['account']==row['account'] or position['member']:
                    retained_owner_positions += 1
            if retained_owner_positions>1:
                residual['multiple_remaining_owner_positions_on_one_work']+=1
        corrections.extend(found)
        if not found:
            residual['no_verified_same_article_misalignment']+=1
        if owner_members != frame['held_bylines']:
            residual['unverified_profile_membership']+=1
        if set(frame['blockers'])-ALLOWED_BLOCKERS:
            residual['independent_existing_hold_safeguard']+=1
        facts.update(verified_positions=len(found),blockers=frame['blockers'],residual=dict(residual))
        if residual:
            rejected.append(dict(facts,reason='remaining_hold_evidence',
                                 example=next((r for r in rows if r['coauthor_candidate']),frame)))
        else:
            releases.append(dict(facts,previous_reason_code=previous_reasons.get(ref,'hold_grouped_attribution'),
                                 new_reason_code='release_verified_coauthor_orcid_misalignment',
                                 explanation='The byline remains on its existing profile. The public ORCID record '
                                             'matches the profile’s author. Article author lists identify separate '
                                             'coauthors on the conflicting works, and their misaligned ORCID claims '
                                             'were excluded from attribution evidence.'))
    return releases,rejected,corrections


def render(releases,rejected,corrections,context):
    positive = []
    negative = []
    refs = {r['profile_ref'] for r in releases}
    fixture = [r for r in corrections if r['doi']=='10.21603/2308-4057-2024-1-599'
               and r['reported_orcid']=='0000-0002-9061-1256']
    examples = sample([r for r in corrections if r not in fixture],
                      lambda r:(r['owner_profile_ref'] in refs,r['profile_disposition']),
                      lambda r:f'{r["work_id"]}:{r["author_offset"]}:{r["reported_orcid"]}')
    for r in (fixture+examples)[:100]:
        meta = r['metadata']
        paper = context.get((r['work_id'].rsplit('W',1)[-1],r['source_updated_at']),{})
        title = paper.get('title') or meta['title'] or r['work_id']
        links = ' · '.join(external(url,url) for url in r['sources'])
        status = 'Hold removal proposed' if r['owner_profile_ref'] in refs else 'Correction proposed; profile still held'
        affiliations = raw_affiliations(paper,r['author_offset'])
        assignment = r['published_assignment']
        positive.append(f'''<details class="case" data-search="{e(title+' '+r['wrong_raw_name']+' '+r['owner_raw_name'])}">
<summary><div><strong>{e(title)}</strong><span>{e(r['wrong_raw_name'])} · {e(r['owner_raw_name'])}</span></div>
<div class="summary-profile">{e(status)}</div></summary><div class="card-content">
<section><h2>Original byline and account</h2><p>{e(r['wrong_raw_name'])} · original offset {r['author_offset']} · {e(r['reported_orcid'])}</p>
<p>{external(r['work_id'],title)} · {e(paper.get('publication_date'))} · selected version {e(r['source_updated_at'])}</p>
{item_list(affiliations)}<p>Current profile <code>{e(assignment['profile_ref'])}</code> · {e(assignment['profile_state'])}</p></section>
<section><h2>Final draft explanation</h2><p>{e(r['explanation'])}</p><p>{links}</p>
<p>Account holder offset {r['owner_offset']}. Owner profile <code>{e(r['owner_profile_ref'])}</code></p></section></div></details>''')
    selection = sample(rejected,lambda x:(x['reason'],bool(x.get('verified_positions'))),lambda x:x['profile_ref'])
    for item in selection:
        example = item['example']
        paper = context.get((example['w'],example['ts']),{})
        detail = ', '.join(f'{key.replace("_"," ")} ({n})' for key,n in item.get('residual',{}).items())
        detail = detail or item['reason'].replace('_',' ').capitalize()+'.'
        names = ', '.join(o['raw_name'] or '(missing)' for o in example['observations'])
        bylines = ''.join(f'<p>Offset {o["k"]} · {e(o["raw_name"])}</p>{item_list(raw_affiliations(paper,o["k"]))}'
                          for o in example['observations'])
        work = 'https://openalex.org/W'+example['w']
        negative.append(f'''<details class="case" data-search="{e(item['canonical_name']+' '+names+' '+detail)}">
<summary><div><strong>{e(item['canonical_name'])}</strong><span>{e(item['account'])}</span></div>
<div class="summary-profile">Hold retained</div></summary><div class="card-content">
<section><h2>Original bylines</h2><p>{external(work,paper.get('title') or work)} · {e(example['doi'])}</p>{bylines}</section>
<section><h2>Final draft explanation</h2><p>{e(detail)}</p>
<p><code>{e(item['profile_ref'])}</code></p></section></div></details>''')
    write_report(ROOT/'verified-corrections.html','Verified ORCID misalignments',
                 f'{len(corrections):,} proposed byline evidence corrections. {len(releases):,} owner profiles qualify for hold removal. Up to 100 examples.',positive)
    write_report(ROOT/'holds-retained.html','Holds retained after public evidence review',
                 f'{len(rejected):,} candidate profiles remain held. Up to 100 examples.',negative)


def raw_affiliations(paper,offset):
    values = paper.get('affiliations',[])
    return (values[offset] or {}).get('raw',[]) if 0<=offset<len(values) else []


def main():
    os.umask(0o077)
    csv.field_size_limit(16*2**20)
    history = defaultdict(list)
    with gzip.open(ROOT/'candidate-history.ndjson.gz','rt',encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if not row['coauthor_candidate']:
                row.pop('raw_names')
            history[row['profile_ref']].append(row)
    public = read(ROOT/'public-doi-evidence.json')
    owners = read(ROOT/'public-orcid-evidence.json')
    counts = read(ROOT/'results/43misalignment_counts.json')
    check(len(history)==sum(int(r['candidate_profiles']) for r in counts),'Reviewed candidates differ from census')
    previous_reasons = {r['profile_ref']:r['reason_code'] for r in read(ROOT/'results/46misalignment_indexed_reasons.json')}
    releases,rejected,proposed = assess(history,public,owners,previous_reasons)
    check(len(releases)+len(rejected)==len(history),'Missing candidate disposition')
    grouped = defaultdict(list)
    for row in proposed:
        grouped[(row['work_id'],row['source_updated_at'],row['author_offset'],row['reported_orcid'])].append(row)
    check(all(len({r['owner_offset'] for r in items})==1 for items in grouped.values()),'Review proposed incompatible account owners')
    corrections = [items[0] for items in grouped.values()]
    positions = {}
    assignment_file = ROOT/'published-position-evidence.csv.gz'
    check(digest(assignment_file)==read(ROOT/'published-position-archive.json')['sha256'],
          'Published position evidence changed')
    with gzip.open(assignment_file,'rt',encoding='utf-8',newline='') as stream:
        for row in csv.DictReader(stream):
            positions[(row['work_id'],row['ts'],int(row['author_offset']))] = row
    current_states = Counter()
    for row in corrections:
        position = positions[row['work_id'],row['source_updated_at'],row['author_offset']]
        check((position['profile_ref']==row['owner_profile_ref'])==row['member_of_owner_profile'],
              'Current assignment disagrees with the reviewed membership evidence')
        row['published_assignment'] = position
        current_states[position['profile_state']] += 1
        if row['member_of_owner_profile']:
            row['profile_disposition'] = 'review_detachment_from_incompatible_owner_profile'
        elif position['profile_state']=='grouped' and 'orcid' in position['reason_code']:
            row['profile_disposition'] = 'recheck_current_orcid_based_assignment'
        else:
            row['profile_disposition'] = 'preserve_current_profile_reference'
    for file,items in (('orcid-evidence-corrections',corrections),('proposed-hold-removals',releases),('retained-holds',rejected)):
        path = ROOT/(file+'.ndjson.gz')
        with gzip.open(path,'wt',encoding='utf-8') as stream:
            for row in items:
                stream.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
    storage_receipt(ROOT)
    with (ROOT/'cost-ledger.csv').open() as stream:
        billed = sum(int(r['billed'] or 0) for r in csv.DictReader(stream) if r['status'] in {'done','error'})
    analysis = billed*RATE/TIB
    temporary = read(ROOT/'temporary-storage.json')['estimated_usd_through_expiry']
    prior = read(ROOT/'starting-cost.json')['cumulative_estimated_usd']
    cumulative = prior+analysis+temporary
    public_requests = Counter()
    for path in (ROOT/'public-cache').glob('*/*.json'):
        public_requests[path.parent.name] += len(read(path)['attempts'])
    summary = dict(published=False,rule_version='same-article-orcid-owner-v1',
                   active_held_profiles=sum(int(r['held_profiles']) for r in counts),
                   screened_candidates=len(history),noncandidate_profiles=sum(int(r['held_profiles']) for r in counts)-len(history),
                   candidate_profiles_retained=len(rejected),confirmed_wrong_orcid_positions=len(corrections),
                   candidate_retention_reasons=dict(Counter(r['reason'] for r in rejected)),
                   confirmed_wrong_owner_profile_members=sum(r['member_of_owner_profile'] for r in corrections),
                   profiles_with_supported_correction=len({r['owner_profile_ref'] for r in proposed}),
                   corrected_positions_by_current_state=dict(current_states),
                   corrected_position_profile_dispositions=dict(Counter(r['profile_disposition'] for r in corrections)),
                   proposed_hold_removal_profiles=len(releases),proposed_hold_removal_bylines=sum(r['held_bylines'] for r in releases),
                   published_duplicate_unauthenticated_positions=sum(r['metadata']['published_account']==r['reported_orcid'].replace('-','')
                                                                  for r in corrections),
                   verified_positions_by_article_source=dict(Counter('crossref' if 'api.crossref.org' in r['metadata']['source']
                                                                    else 'pubmed' for r in corrections)),
                   coverage=read(ROOT/'lookup-coverage.json'),requests=dict(public_requests),
                   costs=dict(billed_bytes=billed,bigquery_usd=analysis,temporary_storage_usd=temporary,public_requests_usd=0,
                              ai_usd=0,incremental_estimate_usd=analysis+temporary,
                              cumulative_estimate_usd=cumulative,remaining_usd=150-cumulative),
                   fingerprints={name:digest(ROOT/name) for name in ('orcid-evidence-corrections.ndjson.gz',
                         'proposed-hold-removals.ndjson.gz','retained-holds.ndjson.gz')})
    context = {}
    context_file = ROOT/'paper-review-context.csv.gz'
    check(digest(context_file)==read(ROOT/'paper-review-context-archive.json')['sha256'],'Paper review context changed')
    with gzip.open(context_file,'rt',encoding='utf-8',newline='') as stream:
        for row in csv.DictReader(stream):
            row['affiliations'] = json.loads(row.pop('affiliations_json')) or []
            context[(row['work_number'],row['ts'])] = row
    render(releases,rejected,corrections,context)
    save(ROOT/'summary.json',summary)
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    main()
