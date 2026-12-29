"""Replay the frozen competing-profile pilot with broader, cited topic compatibility."""
from collections import defaultdict
from functools import lru_cache
import json
import os
from pathlib import Path
import re

from .compatible_names import compare
from .competing_profile_merge import (ROOT as PILOT, decide, guarded, key, pair_decision, validation_panel,
                                      work_pointer)
from .competing_topic_evidence import ROOT
from .evidence import norm, orcid, yes
from .extract import check
from .orcid_review import doi
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_audit import affiliation_tokens

RULE = 'competing_profile_broader_topic_v2'
FAMILIES = Path(__file__).with_name('competing_topic_families.json')
MIN_RANKED_TOPIC_SCORE = 0.30


def build_topic_support(families):
    patterns = [(group,re.compile(group['pattern'])) for group in families]

    @lru_cache(maxsize=40000)
    def concepts(topic_name,title):
        normalized=' '.join(re.findall(r'[^W_]+',norm(' '.join(
            value for value in (topic_name,title) if value))))
        return {group['label']:(group,match.group()) for group,pattern in patterns
                if (match:=pattern.search(normalized))}

    def support(left,right):
        left_topic,right_topic=left.get('topic'),right.get('topic')
        if left_topic and left_topic==right_topic:
            return dict(topic_rank=0,topic_operation='same_primary_topic',
                        topic_explanation='the same specific research topic',
                        topic_basis=dict(topic_id=left_topic,topic_name=left.get('topic_name')))
        def ranked(row):
            return {t['id']:float(t['score']) for t in row.get('alternate_topics',[])
                    if t.get('id') and t.get('score') is not None
                    and float(t['score'])>=MIN_RANKED_TOPIC_SCORE}
        lrank,rrank=ranked(left),ranked(right)
        overlap=lrank.keys()&rrank.keys()
        if overlap:
            topic=min(overlap,key=lambda k:(-min(lrank[k],rrank[k]),k))
            return dict(topic_rank=1,topic_operation='shared_ranked_topic',
                        topic_explanation='a shared ranked research topic',
                        topic_basis=dict(topic_id=topic,left_score=lrank[topic],right_score=rrank[topic]))
        if left.get('subfield') and left['subfield']==right.get('subfield'):
            return dict(topic_rank=2,topic_operation='same_subfield',
                        topic_explanation='the same research subfield',
                        topic_basis=dict(subfield_id=left['subfield'],left_topic=left.get('topic_name'),
                                         right_topic=right.get('topic_name')))
        lc=concepts(left.get('topic_name'),left.get('title'))
        rc=concepts(right.get('topic_name'),right.get('title'))
        common=lc.keys()&rc.keys()
        if common:
            label=min(common)
            return dict(topic_rank=3,topic_operation='shared_research_theme',
                        topic_explanation=f'a shared research theme in {label}',
                        topic_basis=dict(theme=label,left_term=lc[label][1],right_term=rc[label][1],
                                         sources=lc[label][0]['sources']))
        return None

    return support


def all_affiliations(strings):
    return {tuple(tokens) for value in strings if value and
            (tokens:=affiliation_tokens(value.replace('[email redacted]','')))}


def verify_historical_focal(row,versions,affiliations,profile_accounts):
    """Clear a broad version flag only with stable focal evidence across every version."""
    observed = []
    blockers = []
    if len(versions)<2 or row['source_updated_at'] not in {v['source_updated_at'] for v in versions}:
        blockers.append('incomplete_raw_version_history')
    focal_accounts={x for x in (orcid(row['raw_orcid']),*profile_accounts) if x}
    original_aff=all_affiliations(row['affiliations'])
    for version in versions:
        ts=version['source_updated_at']
        if yes(version['is_retracted']) or version['type'] not in {'article','review'} or doi(version['doi'])!=doi(row['doi']):
            blockers.append('sensitive_type_or_doi_change')
        matches=[(i,a) for i,a in enumerate(version['byline']) if compare(a['name'],row['raw_name'])[0]=='compatible']
        if len(matches)!=1 or matches[0][0]!=int(row['author_offset']):
            blockers.append('historical_focal_offset_or_name_conflict')
            continue
        i,author=matches[0]
        reported=orcid(author.get('account'))
        if reported:
            focal_accounts.add(reported)
        prior_rows=affiliations.get((row['work_id'],ts))
        if prior_rows is None or i>=len(prior_rows):
            blockers.append('historical_affiliation_unavailable')
            continue
        prior_aff=all_affiliations(a['raw'] for a in prior_rows[i]['affiliations'])
        if prior_aff!=original_aff:
            blockers.append('historical_focal_affiliation_change')
        observed.append(dict(source_updated_at=ts,author_offset=i,name=author['name'],orcid=reported,
                             work_type=version['type'],publication_date=version['publication_date'],
                             unchanged_focal_affiliations=prior_aff==original_aff))
    if len(focal_accounts)>1:
        blockers.append('historical_focal_orcid_conflict')
    if row['profile_state'] in {'held','grouped_on_hold'} or row['reason_code'].startswith('hold_')        or yes(row['sensitive']) or yes(row.get('historical_sensitive')):
        blockers.append('existing_hold_or_sensitive_attribution')
    return dict(work=work_pointer(row),cleared=not blockers,protected_reasons=sorted(set(blockers)),versions=observed)


def main():
    os.umask(0o077)
    config=read(FAMILIES)
    save(ROOT/'topic-policy.json',config)
    support=build_topic_support(config['families'])
    panel,groups=validation_panel()
    labels={x['case_id']:x for x in read(PILOT/'independent-labels.json')}
    topics={(r['work_id'],r['source_updated_at']):r['alternate_topics'] for r in read(ROOT/'results/ranked_topic_ids.json')}
    fields={(r['work_id'],r['source_updated_at']):r for r in read(ROOT/'results/primary_fields.json')}
    versions=defaultdict(list)
    for row in read(ROOT/'results/historical_bylines.json'):
        versions[row['work_id']].append(row)
    affiliations={(f"https://openalex.org/W{r['w']}",r['source_updated_at']):r['authors']
                  for r in read(ROOT/'results/historical_affiliations.json')}
    audits=[]
    original={}
    for item in panel:
        members={p['profile']['profile_ref']:orcid(p['profile']['orcid']) for p in item['profiles']}
        for row in groups[item['case']['case_id']]:
            original[key(row)]=row.copy()
            v=(row['work_id'],row['source_updated_at'])
            row.update(fields[v],alternate_topics=topics[v])
            if yes(row.get('version_guard')):
                check(row['work_id'] in versions,'Flagged work lacks a raw-version review')
                account=members.get(row['profile_ref'])
                audit=verify_historical_focal(row,versions[row['work_id']],affiliations,{account} if account else set())
                audits.append(audit)
                if audit['cleared']:
                    row['version_guard']=False
    decisions=[]
    resolved_inputs=[]
    for item in panel:
        cid=item['case']['case_id']
        members=defaultdict(list)
        incoming=[]
        for row in groups[cid]:
            if row['role']=='member':
                members[row['profile_ref']].append(row)
            else:
                incoming.append(row)
        check(len(incoming)==1,'Ambiguous frozen incoming byline')
        chosen=decide(item,members,incoming[0],topic_support=support,rule=RULE)
        chosen['incoming_truth_eligible']=labels[cid]['verified_incoming_match']
        decisions.append(chosen)
        resolved_inputs.append((item,members,incoming[0]))
    check(decisions==[dict(decide(item,members,incoming,topic_support=support,rule=RULE),
                           incoming_truth_eligible=labels[item['case']['case_id']]['verified_incoming_match'])
                     for item,members,incoming in resolved_inputs],'Numeric topic replay differs')
    controls=[]
    for archived in read(PILOT/'negative-controls.json'):
        rows=archived['works']
        accounts={orcid(r['raw_orcid']) for r in rows if orcid(r['raw_orcid'])}
        verdict=pair_decision(rows[:1],rows[1:],accounts,topic_support=support)
        check(verdict['state']=='held','The independent negative control lost its hold')
        controls.append(dict(archived,verdict=verdict))
    redirects=[r for d in decisions for r in d['redirects']]
    check(len({r['old_ref'] for r in redirects})==len(redirects)
          and not {r['old_ref'] for r in redirects}&{r['new_ref'] for r in redirects},'Overlapping or cyclic draft redirects')
    moved=[r for d in decisions for r in d['affected_positions']]
    appended=[dict(**d['incoming'],previous_profile_ref=d['previous_incoming_ref'],profile_ref=d['incoming_final_ref'],
                   reason_code='attach_after_profile_merge',support=d['incoming_evidence'],
                   merge_support=[p['evidence'] for p in d['profile_pairs']],explanation=d['explanation'])
              for d in decisions if d['incoming_appended']]
    updated={key(row):row for rows in groups.values() for row in rows}
    overlay=moved+appended
    check(len({key(row) for row in overlay})==len(overlay)
          and all(original[key(row)]['profile_ref']==row['previous_profile_ref'] and not guarded(updated[key(row)])
                  for row in overlay),'Draft changed a held, duplicate or unrecognized position')
    save(ROOT/'historical-guard-review.json',audits)
    save(ROOT/'draft-decisions.json',decisions)
    save(ROOT/'draft-assignment-overlay.json',overlay)
    save(ROOT/'draft-reference-redirects.json',redirects)
    save(ROOT/'negative-controls.json',controls)
    save(ROOT/'independent-labels.json',list(labels.values()))
    first=read(PILOT/'summary.json')
    result=dict(state='replayed_unpublished',rule=RULE,live_cases=len(decisions),
       verified_profile_matches=sum(l['verified_profile_match'] for l in labels.values()),
       verified_incoming_matches=sum(l['verified_incoming_match'] for l in labels.values()),
       merged=sum(d['state']=='merged' for d in decisions),
       merged_verified=sum(d['state']=='merged' and labels[d['case_id']]['verified_profile_match'] for d in decisions),
       appended=len(appended),appended_verified=sum(d['incoming_appended'] and d['incoming_truth_eligible'] for d in decisions),
       relocated_existing_positions=len(moved),redirects=len(redirects),negative_controls=len(controls),
       historical_memberships_cleared=sum(a['cleared'] for a in audits),
       historical_memberships_still_guarded=sum(not a['cleared'] for a in audits),released_holds=0,
       previous_exact_topic_merges=first['merged'],vertex_ai_calls=0)
    save(ROOT/'summary.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
