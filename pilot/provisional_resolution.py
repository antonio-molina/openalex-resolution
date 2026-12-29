"""Deterministic provisional profile creation, matching, and re-partitioning."""
from collections import defaultdict
from datetime import datetime
from itertools import combinations

from .authorship_review_cases import provisional_ref
from .compatible_names import compare, tokens
from .competing_profile_broader import FAMILIES, build_topic_support
from .competing_profile_merge import affiliation_index, key, work_pointer, witness
from .evidence import orcid, require
from .institution_extract import WORK
from .orcid_review import doi
from .publish_2026 import read

POLICY = 'provisional-resolution-v1'
GROUP_WORDS = {'collaboration', 'committee', 'consortium', 'investigators', 'network'}
BLOCK_LIMIT = 256


def choose_version(versions):
    """Use the latest source row after excluding repository versions when a journal exists."""
    has_journal = any(v['source_type']=='journal' for v in versions)
    eligible = [v for v in versions if v.get('source_updated_at')
                and not (has_journal and v['source_type']=='repository')]
    if not eligible:
        return None
    newest = max(datetime.fromisoformat(v['source_updated_at']) for v in eligible)
    same_key = [v for v in versions if v.get('source_updated_at')
                and datetime.fromisoformat(v['source_updated_at'])==newest]
    return same_key[0] if len(same_key)==1 else None


def singleton(row):
    work, version, offset = key(row)
    return provisional_ref({'occurrence':dict(snapshot=WORK,work_id=work,
                            source_updated_at=version,author_offset=offset)})


def _names(row):
    return set(tokens(row['raw_name']))


def conflict(left, right):
    a,b = orcid(left['raw_orcid']),orcid(right['raw_orcid'])
    if left['work_id']==right['work_id'] or doi(left.get('doi')) and doi(left.get('doi'))==doi(right.get('doi')):
        return 'same_work_or_doi'
    if a and b and a!=b:
        return 'different_valid_orcids'
    if compare(left['raw_name'],right['raw_name'])[0]=='conflict':
        return 'conflicting_full_names'
    return None


class Resolver:
    def __init__(self):
        self.topic_support = build_topic_support(read(FAMILIES)['families'])

    def compare(self, left, right):
        if conflict(left,right) or any(row.get('identity_hold') for row in (left,right)):
            return None
        if any(set(GROUP_WORDS) & _names(row) for row in (left,right)):
            return None
        verdict, operation = compare(left['raw_name'],right['raw_name'])
        if verdict!='compatible':
            return None
        account = orcid(left['raw_orcid'])
        if account and account==orcid(right['raw_orcid']):
            return dict(reason='same_orcid_compatible_name',name_operation=operation,
                        orcid=account,left=work_pointer(left),right=work_pointer(right))
        same_seed=bool(left.get('seed') and left['seed']==right.get('seed'))
        shared_team=set(left.get('trusted_distinctive_collaborators',())) & set(right.get('trusted_distinctive_collaborators',()))
        if not same_seed and len(shared_team)<2:
            return None
        evidence=witness([left],[right],topic_support=self.topic_support)
        if evidence and same_seed:
            return dict(evidence,reason='same_seed_name_affiliation_topic')
        if evidence and evidence['topic_rank']<=1:
            return dict(evidence,reason='name_affiliation_topic_distinctive_team',collaborator_refs=sorted(shared_team))
        return None


def _blocks(row):
    if account := orcid(row['raw_orcid']):
        yield ('orcid',account)
    seed=row.get('seed')
    name=tuple(sorted(tokens(row['raw_name'],fold_marks=True)))
    has_team=len(set(row.get('trusted_distinctive_collaborators',())))>=2
    for affiliation in affiliation_index(row):
        if seed:
            yield ('seed_affiliation',str(seed),affiliation)
        if name and has_team:
            yield ('name_affiliation_team',name,affiliation)


def _repeated(row):
    return any(offset!=row['author_offset'] and compare(name,row['raw_name'])[0]=='compatible'
               for offset,name in enumerate(row.get('full_raw_names',[])))


def _profile_evidence(resolver, row, members):
    if any(m.get('identity_hold') or _repeated(m) or conflict(row,m) for m in members):
        return None
    supports = [found for m in members if m.get('automatic_anchor_eligible',True)
                and (found:=resolver.compare(row,m)) and found['reason']!='name_affiliation_topic_distinctive_team']
    if supports:
        return min(supports,key=lambda s:(s['reason']!='same_orcid_compatible_name',
                                         s.get('topic_rank',0),
                                         s['right']['work_id'],s['right']['author_offset']))
    return None


def resolve(rows, established, *, catalog_complete, previous=None, block_limit=BLOCK_LIMIT):
    """Rebuild the affected provisional blocks from exact evidence, preserving stable references."""
    prior = previous or {}
    require(block_limit>=2,'Invalid block limit')
    indexed = sorted(rows,key=key)
    require(len(indexed)==len({key(r) for r in indexed}),'Duplicate current byline')
    require(len({(r['work_id'],r['source_updated_at']) for r in indexed})==len({r['work_id'] for r in indexed}),
            'Select one source version per work first')
    require(all(r.get('profile_state') in {None,'held','unresolved','provisional'} for r in indexed),
            'Incoming rows must be unassigned or provisional')
    resolver=Resolver()
    account_evidence=defaultdict(set)
    for r in indexed:
        if a:=orcid(r['raw_orcid']):
            account_evidence[a].add(r['raw_name'] or '')
    known=defaultdict(set)
    for ref,members in established.items():
        for member in members:
            if a:=orcid(member['raw_orcid']):
                account_evidence[a].add(member['raw_name'] or '')
            for block in _blocks(member):
                known[block].add(ref)
    unsafe_accounts={a for a,names in account_evidence.items() if len(names)>block_limit or
                     any(compare(x,y)[0]=='conflict' for x,y in combinations(sorted(names),2))}
    by_block=defaultdict(list)
    attachments={}
    outcomes={}
    evaluations={}
    for index,row in enumerate(indexed):
        keys=list(_blocks(row))
        for b in keys:
            by_block[b].append(index)
        refs=set(row.get('candidate_refs',())) | set().union(*(known[b] for b in keys))
        complete=catalog_complete and refs<=established.keys() and len(refs)<=block_limit
        supported={}
        account_risk=orcid(row['raw_orcid']) in unsafe_accounts
        if not account_risk and not _repeated(row) and len(refs)<=block_limit:
            for ref in sorted(refs & established.keys()):
                evidence=_profile_evidence(resolver,row,established[ref])
                if evidence:
                    supported[ref]=evidence
        evaluations[index]=dict(candidates=sorted(refs)[:block_limit],candidate_count=len(refs),
                                supported=sorted(supported),complete=complete,account_conflict_or_oversized=account_risk)
        if len(supported)==1 and complete:
            ref, evidence=next(iter(supported.items()))
            attachments.setdefault(ref,[]).append((index,evidence))
    for ref,proposals in attachments.items():
        if len(proposals)>block_limit:
            continue
        bad=set()
        for (i,_),(j,_) in combinations(proposals,2):
            if conflict(indexed[i],indexed[j]):
                bad.update((i,j))
        for index,evidence in proposals:
            if index not in bad:
                outcomes[index]=dict(profile_ref=ref,profile_state='grouped',reason=evidence['reason'],
                    hold=False,automatic_anchor_eligible=evidence['reason']=='same_orcid_compatible_name',evidence=evidence,
                    explanation=_explanation(evidence))

    large=set()
    pairs=set()
    for indices in by_block.values():
        pending=[i for i in indices if i not in outcomes]
        if len(pending)>block_limit:
            large.update(pending)
        else:
            pairs.update(combinations(pending,2))
    support={}
    adjacent=defaultdict(set)
    for a,b in sorted(pairs):
        if (a in large or b in large or _repeated(indexed[a]) or _repeated(indexed[b])
                or orcid(indexed[a]['raw_orcid']) in unsafe_accounts or orcid(indexed[b]['raw_orcid']) in unsafe_accounts):
            continue
        if evidence:=resolver.compare(indexed[a],indexed[b]):
            support[a,b]=evidence
            adjacent[a].add(b)
            adjacent[b].add(a)
    remaining=set(range(len(indexed)))-outcomes.keys()
    partitions=[]
    seen=set()
    for start in sorted(remaining):
        if start in seen:
            continue
        connected={start}
        stack=[start]
        while stack:
            for peer in adjacent[stack.pop()]-connected:
                connected.add(peer)
                stack.append(peer)
        seen.update(connected)
        if all((a,b) in support for a,b in combinations(sorted(connected),2)):
            partitions.append(sorted(connected))
        else:
            partitions.extend([i] for i in sorted(connected))

    # An existing provisional ID stays on the partition containing its original anchor.
    for cluster in partitions:
        def priority(i):
            ref=singleton(indexed[i])
            return (prior.get(key(indexed[i]))!=ref,i)
        anchor=min(cluster,key=priority)
        ref=singleton(indexed[anchor])
        for index in cluster:
            evidence=None
            if len(cluster)>1:
                peer=anchor if index!=anchor else next(i for i in cluster if i!=index)
                evidence=support[min(index,peer),max(index,peer)]
            evaluation=evaluations[index]
            if evidence:
                reason='provisional_group_with_direct_evidence'
                explanation=_explanation(evidence)+' This group is provisional and remains eligible for re-evaluation.'
            elif evaluation['account_conflict_or_oversized']:
                reason='reported_orcid_requires_reconciliation'
                explanation='This byline has its own provisional profile while the reported ORCID and observed names are reconciled.'
            elif index in large:
                reason='candidate_block_requires_complete_search'
                explanation='This byline has its own provisional profile while an oversized candidate block is evaluated.'
            elif adjacent[index]:
                reason='connected_candidates_lack_full_pairwise_support'
                explanation='This byline has its own provisional profile because the connected candidates lack direct support across every pair.'
            elif evaluation['candidate_count']:
                reason='candidate_assignment_unconfirmed'
                explanation='This byline has its own provisional profile because the candidate evidence did not support one safe assignment.'
            elif _repeated(indexed[index]):
                reason='repeated_compatible_name_on_work'
                explanation='This byline has its own provisional profile because this work reports a compatible name at another author position.'
            else:
                reason='no_applicable_existing_profile' if evaluation['complete'] else 'catalog_search_pending'
                explanation='This byline has its own provisional profile pending stronger identity evidence.'
            outcomes[index]=dict(profile_ref=ref,profile_state='provisional',hold=False,
                                 automatic_anchor_eligible=False,reason=reason,evidence=evidence or {},explanation=explanation)
    decisions=[dict(outcomes[i], occurrence=list(key(r)), previous_hold=r.get('profile_state')=='held',
                    evaluation=evaluations[i],policy=POLICY) for i,r in enumerate(indexed)]
    lineage=defaultdict(set)
    for decision in decisions:
        occurrence=tuple(decision['occurrence'])
        if old:=prior.get(occurrence):
            lineage[old].add(decision['profile_ref'])
    transitions=[dict(previous_ref=old,current_refs=sorted(refs),operation='split' if len(refs)>1 else 'redirect')
                 for old,refs in sorted(lineage.items()) if refs!={old}]
    state={tuple(d['occurrence']):d['profile_ref'] for d in decisions}
    return decisions,transitions,state


def _explanation(evidence):
    left=evidence['left']['work_id'].rsplit('/',1)[-1]
    right=evidence['right']['work_id'].rsplit('/',1)[-1]
    if evidence['reason']=='same_orcid_compatible_name':
        return f'{left} and {right} report the same valid ORCID with compatible full names.'
    if evidence['reason']=='name_affiliation_topic_distinctive_team':
        return (f'{left} and {right} report compatible full names and matching raw affiliations, '
                f'with {evidence["topic_explanation"]} and {len(evidence["collaborator_refs"])} '
                'shared independently established collaborators.')
    return (f'{left} and {right} report the same OpenAlex author ID, compatible full names and '
            f'matching raw affiliations, with topic support from {evidence["topic_explanation"]}.')


def established_conflicts(profiles, *, block_limit=BLOCK_LIMIT):
    """Flag concrete split evidence for established identities without changing their references."""
    flags=[]
    for ref, rows in sorted(profiles.items()):
        if len(rows)>block_limit:
            flags.append(dict(profile_ref=ref,reason='complete_profile_audit_required',bylines=len(rows)))
            continue
        for left,right in combinations(sorted(rows,key=key),2):
            if reason:=conflict(left,right):
                flags.append(dict(profile_ref=ref,reason=reason,left=work_pointer(left),right=work_pointer(right)))
    return flags
