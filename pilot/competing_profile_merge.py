"""A deterministic competing-profile merge rule and private decisions for the validation panel."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
import json
import os

from .compatible_names import compare
from .competing_profile_evidence import ROOT
from .evidence import orcid, yes
from .extract import check
from .orcid_review import doi
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_audit import affiliation_tokens

RULE = 'competing_profile_exact_topic_affiliation_v1'


def key(row):
    return row['work_id'],row['source_updated_at'],int(row['author_offset'])


def work_pointer(row):
    return dict(work_id=row['work_id'],source_updated_at=row['source_updated_at'],author_offset=int(row['author_offset']),
                title=row.get('title'),doi=row.get('doi'),raw_name=row['raw_name'])


@lru_cache(maxsize=100000)
def _affiliation_key(value):
    tokens = tuple(affiliation_tokens(value.replace('[email redacted]','')))
    return tokens if sum(any(c.isalpha() for c in token) for token in tokens)>=4 else ()


def affiliation_index(row):
    return {tokens:value for value in row['affiliations'] if (tokens:=_affiliation_key(value))}


def same_name_occurrences(row, name):
    return [i for i,n in enumerate(row['full_raw_names']) if compare(n,name)[0]=='compatible']


def guarded(row):
    if '_frozen_guarded' in row:
        return row['_frozen_guarded']
    matches = same_name_occurrences(row,row['raw_name'])
    return (any(yes(row.get(flag)) for flag in ('sensitive','historical_sensitive','version_guard'))
            or row['profile_state'] in {'held','grouped_on_hold'}
            or row['reason_code'].startswith('hold_') or row['reason_code']=='context_protected_attribution'
            or any(i!=int(row['author_offset']) for i in matches))


def known_accounts(profile,members):
    return frozenset(a for raw in [profile.get('orcid'),*(r['raw_orcid'] for r in members)] if (a:=orcid(raw)))


def name_conflict(left,right):
    return any(compare(a,b)[0]=='conflict' for a in {r['raw_name'] for r in left}
               for b in {r['raw_name'] for r in right})


def work_overlap(left,right):
    return ({r['work_id'] for r in left}&{r['work_id'] for r in right}
            or ({doi(r['doi']) for r in left}-{''})&({doi(r['doi']) for r in right}-{''}))


def witness(left,right,*,require_topic=True,topic_support=None):
    best=None
    by_affiliation=defaultdict(list)
    for b in right:
        for affiliation in affiliation_index(b):
            by_affiliation[affiliation].append(b)
    for a in left:
        aff_a=affiliation_index(a)
        candidates={key(b):b for affinity in aff_a for b in by_affiliation.get(affinity,())}
        for b in candidates.values():
            verdict,operation=compare(a['raw_name'],b['raw_name'])
            if verdict!='compatible':
                continue
            aff_b=affiliation_index(b)
            shared=aff_a.keys()&aff_b.keys()
            if not shared:
                continue
            same_topic=bool(a['topic'] and a['topic']==b['topic'])
            topic_evidence=topic_support(a,b) if require_topic and topic_support else None
            if require_topic and not (topic_evidence if topic_support else same_topic):
                continue
            affinity=min(shared,key=lambda k:(-len(k),k))
            evidence=dict(left=work_pointer(a),right=work_pointer(b),name_operation=operation,
                          left_affiliation=aff_a[affinity],right_affiliation=aff_b[affinity],
                          topic=(a['topic_name'] or a['topic']) if a['topic']==b['topic'] else None)
            if topic_evidence:
                evidence.update(topic_evidence)
            rank=(topic_evidence['topic_rank'] if topic_evidence else 0,
                  0 if operation=='normalized_name' else 1,-len(affinity),
                  -(int(a['publication_year'])+int(b['publication_year'])),key(a),key(b))
            if best is None or rank<best[0]:
                best=(rank,evidence)
    return best[1] if best else None


def topic_profile(rows):
    topics = {}
    for row in rows:
        if row['topic'] and not guarded(row):
            topics.setdefault(doi(row['doi']) or row['work_id'],row['topic'])
    counts = Counter(topics.values())
    return {k:v/len(topics) for k,v in counts.items()} if len(topics)>=2 else {}


def topic_similarity(left,right):
    a,b=topic_profile(left),topic_profile(right)
    if not a or not b:
        return None
    keys=a.keys()|b.keys()
    return sum(min(a.get(t,0),b.get(t,0)) for t in keys)/sum(max(a.get(t,0),b.get(t,0)) for t in keys)


def pair_decision(left,right,accounts,*,topic_support=None):
    reasons = []
    protected = [work_pointer(row) for row in (*left,*right) if guarded(row)]
    if len(accounts)>1:
        reasons.append('conflicting_valid_orcids')
    if protected:
        reasons.append('protected_membership_or_repeated_name')
    if work_overlap(left,right):
        reasons.append('work_or_doi_overlap')
    if name_conflict(left,right):
        reasons.append('incompatible_observed_name_forms')
    if reasons:
        return dict(state='held',reasons=reasons,protected_memberships=protected)
    supported=witness(left,right,topic_support=topic_support)
    if supported:
        reason=('compatible_name_affiliation_and_broader_topic' if supported.get('topic_rank',0)>0
                else 'compatible_name_affiliation_and_exact_topic')
        return dict(state='compatible',reasons=[reason],evidence=supported)
    context=witness(left,right,require_topic=False)
    return dict(state='unresolved',reasons=[
        'no_exact_specific_topic_on_corroborating_works' if context else 'no_compatible_name_and_exact_raw_affiliation'],
        evidence=context,topic_similarity=topic_similarity(left,right) if context else None)


def decide(item,members,incoming,*,topic_support=None,rule=RULE):
    profiles={p['profile']['profile_ref']:p['profile'] for p in item['profiles']}
    refs=sorted(profiles)
    accounts={ref:known_accounts(profiles[ref],members[ref]) for ref in refs}
    pairs=[dict(left_ref=left,right_ref=right,**pair_decision(members[left],members[right],accounts[left]|accounts[right],
                                                           topic_support=topic_support))
           for left,right in combinations(refs,2)]
    before=incoming['profile_ref']
    result=dict(case_id=item['case']['case_id'],rule=rule,state='unresolved',incoming=work_pointer(incoming),
                previous_incoming_ref=before,incoming_final_ref=before,profile_pairs=pairs,redirects=[],
                affected_positions=[],incoming_appended=False)
    if not pairs or any(p['state']!='compatible' for p in pairs):
        result['explanation']='The competing profiles lack corroboration across every pair or a safeguard blocks the merge. The incoming authorship keeps its standalone reference.'
        return result
    union=[row for ref in refs for row in members[ref]]
    # The pilot accepts one ORCID-bearing fragment. The frozen reference order breaks any tie.
    winner=min(refs,key=lambda ref:(not bool(accounts[ref]),ref))
    combined_accounts=set().union(*accounts.values())
    check(len(combined_accounts)<=1,'Compatible profile pairs produced conflicting accounts')
    check(not any(guarded(row) for row in union),'A protected authorship entered a draft merge')
    result.update(state='merged',survivor=winner,redirects=[dict(old_ref=r,new_ref=winner) for r in refs if r!=winner])
    for ref in refs:
        if ref==winner:
            continue
        direct=next(p['evidence'] for p in pairs if {p['left_ref'],p['right_ref']}=={ref,winner})
        topic_explanation = direct.get('topic_explanation','the same specific research topic')
        for row in members[ref]:
            result['affected_positions'].append(dict(**work_pointer(row),previous_profile_ref=ref,profile_ref=winner,
                 reason_code='profile_fragment_merged',support=direct,explanation=
                 f'This byline retains its authorship on the merged profile. Works {direct["left"]["work_id"]} and '
                 f'{direct["right"]["work_id"]} corroborate the two profiles through compatible names, '
                 f'matching raw affiliation and {topic_explanation}.'))
    candidate_witnesses={(p['peer_work_id'],p['peer_source_updated_at'],int(p['peer_author_offset']))
                         for p in item['case']['candidates']}
    eligible_witnesses=[r for r in union if key(r) in candidate_witnesses]
    attachment=(None if guarded(incoming) or work_overlap([incoming],union)
                else witness([incoming],eligible_witnesses,require_topic=False))
    if attachment:
        support = pairs[0]['evidence']
        attachment['openalex_author_number'] = int(item['case']['openalex_author_number'])
        result.update(incoming_appended=True,incoming_final_ref=winner,incoming_evidence=attachment,
                      explanation=f'The competing profiles were merged using {support["left"]["work_id"]} and '
                      f'{support["right"]["work_id"]}, which corroborated names, raw affiliation and research topic. '
                      f'This incoming byline has a compatible name and matching raw affiliation on '
                      f'{attachment["right"]["work_id"]}, so it is attached to the surviving profile.')
    else:
        result['explanation']='The existing profiles passed the merge checks. The incoming byline kept its standalone reference after its separate attachment checks.'
    return result


def independent_labels(item,members,incoming,truth):
    account=item['account']
    claims=truth['claims_by_profile']
    name=truth.get('identity_name') or next(p['profile']['canonical_name'] for p in item['profiles']
                                           if orcid(p['profile']['orcid'])==account)
    def binds(row):
        return (same_name_occurrences(row,name)==[int(row['author_offset'])]
                and orcid(row['raw_orcid']) in (None,account))
    bindings={ref:[work_pointer(r) for r in rows if doi(r['doi']) in claims[ref] and binds(r)]
              for ref,rows in members.items()}
    incoming_binding=bool(truth['claimed_incoming'] and doi(incoming['doi'])==truth['incoming_doi'] and binds(incoming))
    return dict(case_id=item['case']['case_id'],account=account,profile_bindings=bindings,
                verified_profile_match=all(bindings.values()),verified_incoming_match=incoming_binding,
                source=truth.get('source') or f'https://pub.orcid.org/v3.0/{"-".join(account[i:i+4] for i in range(0,16,4))}/works',
                source_kind=truth.get('method','orcid_owner_work_assertions'),bibliography=truth.get('bibliography',{}))


def enriched_members(root=ROOT):
    topics={(x['work_id'],x['source_updated_at']):x for x in read(root/'results/specific_topics.json')}
    headers={(x['work_id'],x['source_updated_at']):x for x in read(root/'results/paper_headers.json')}
    history={x['work_id']:x for x in read(root/'results/historical_checks.json')}
    affiliations={key(x):x['affiliations'] for x in read(root/'results/raw_affiliations.json')}
    groups=defaultdict(list)
    for row in read(root/'results/membership.json'):
        version=(row['work_id'],row['source_updated_at'])
        row.update({**topics[version],**headers[version],**history.get(row['work_id'],{}),
                    'affiliations':affiliations[key(row)]})
        groups[row['case_id']].append(row)
    return groups


def validation_panel():
    groups=enriched_members()
    selected=read(ROOT/'selected-cases.json')
    variant=ROOT/'name-variant'
    if (variant/'cost-summary.json').exists():
        check(read(variant/'inputs-before.json')==read(variant/'inputs-after.json'),'Variant pilot source pins changed')
        extra=enriched_members(variant)
        check(not groups.keys()&extra.keys(),'Duplicate baseline and variant case IDs')
        groups.update(extra)
        selected+=read(variant/'selected-cases.json')
    return selected,groups


def main():
    os.umask(0o077)
    panel,groups=validation_panel()
    decisions, evidence_inputs, labels = [], [], []
    for item in panel:
        case_id=item['case']['case_id']
        members=defaultdict(list)
        incoming=[]
        for row in groups[case_id]:
            if row['role']=='member':
                members[row['profile_ref']].append(row)
            else:
                incoming.append(row)
        check(len(incoming)==1 and incoming[0]['profile_state']=='unresolved','Pilot incoming attribution changed')
        decision=decide(item,members,incoming[0])
        decision['incoming_truth_eligible']=False
        decisions.append(decision)
        evidence_inputs.append((item,members,incoming[0]))
    truth={row['case_id']:row for row in read(ROOT/'truth-screen.json')}
    if (ROOT/'name-variant/cost-summary.json').exists():
        variant=read(ROOT/'variant-independent-source.json')
        truth[variant['case_id']]=variant
    for decision,(item,members,incoming) in zip(decisions,evidence_inputs,strict=True):
        label=independent_labels(item,members,incoming,truth[decision['case_id']])
        labels.append(label)
        decision['incoming_truth_eligible']=label['verified_incoming_match']
    control_rows=groups.get('same_name_collision',[])
    controls=[]
    for work_id in sorted({r['work_id'] for r in control_rows}):
        rows=[r for r in control_rows if r['work_id']==work_id]
        if len(rows)!=2:
            continue
        accounts={orcid(r['raw_orcid']) for r in rows}
        if accounts!={'0000000300833865','0000000349921831'}:
            continue
        verdict=pair_decision(rows[:1],rows[1:],accounts)
        check(verdict['state']=='held','A verified two-position collision passed the merge rule')
        controls.append(dict(case_id='same_name_collision',family='Jing Zhang coauthors',works=rows,
                             verdict=verdict,truth='different_people',
                             truth_artifact='../identity-collision-validation-01/README.md'))
    redirects=[r for d in decisions for r in d['redirects']]
    check(len({r['old_ref'] for r in redirects})==len(redirects)
          and not {r['old_ref'] for r in redirects}&{r['new_ref'] for r in redirects},'Overlapping merge plans require review')
    moved=[r for d in decisions for r in d['affected_positions']]
    check(len({key(r) for r in moved})==len(moved)
          and not {key(r) for r in moved}&{key(d['incoming']) for d in decisions},'Draft assigns an occurrence twice')
    check(decisions==[dict(decide(item,members,incoming),incoming_truth_eligible=label['verified_incoming_match'])
          for (item,members,incoming),label in zip(evidence_inputs,labels,strict=True)],'Deterministic replay differs')
    appended=[dict(**d['incoming'],previous_profile_ref=d['previous_incoming_ref'],profile_ref=d['incoming_final_ref'],
                  reason_code='attach_after_profile_merge',support=d['incoming_evidence'],
                  merge_support=[p['evidence'] for p in d['profile_pairs']],explanation=d['explanation'])
              for d in decisions if d['incoming_appended']]
    overlay=moved+appended
    original={key(row):row for rows in groups.values() for row in rows}
    check(len({key(row) for row in overlay})==len(overlay)
          and all(original[key(row)]['profile_ref']==row['previous_profile_ref']
                  and not guarded(original[key(row)]) for row in overlay),
          'Draft overlay failed its exact occurrence, reference or hold checks')
    save(ROOT/'draft-decisions.json',decisions)
    save(ROOT/'draft-assignment-overlay.json',overlay)
    save(ROOT/'draft-reference-redirects.json',redirects)
    save(ROOT/'independent-labels.json',labels)
    save(ROOT/'negative-controls.json',controls)
    result=dict(state='validated_draft',live_cases=len(decisions),
       verified_profile_matches=sum(l['verified_profile_match'] for l in labels),
       verified_incoming_matches=sum(l['verified_incoming_match'] for l in labels),
       merged=sum(d['state']=='merged' for d in decisions),
       merged_verified=sum(d['state']=='merged' and l['verified_profile_match'] for d,l in zip(decisions,labels,strict=True)),
       appended=sum(d['incoming_appended'] for d in decisions),
       appended_verified=sum(d['incoming_appended'] and l['verified_incoming_match'] for d,l in zip(decisions,labels,strict=True)),
       relocated_existing_positions=len(moved),redirects=len(redirects),negative_controls=len(controls),
       negative_control_families=len({c['family'] for c in controls}),released_holds=0,vertex_ai_calls=0)
    save(ROOT/'summary.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
