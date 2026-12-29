"""Score the approved same-OpenAlex-ID provisional merge rule on frozen blocks."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
import math
import os
from statistics import variance

from .compatible_names import compare
from .competing_profile_scale_score import Unions
from .established_subsets import SearchLimit, maximum_cliques
from .evidence import norm, orcid, yes
from .extract import check
from .orcid_review import doi
from .provisional_seed_pilot_extract import BASELINE, ROOT
from .publish_2026 import read
from .scope_reconciliation import save
from .seed_affiliation_audit import affiliation_tokens

RULE = 'provisional_same_openalex_id_name_affiliation_or_distinctive_coauthor_v1'
INSTITUTION_WORDS = frozenset('university universite universidad universitat universidade universität institute '
                              'institut instituto hospital clinique college academy laboratory institutet'.split())
STOP = INSTITUTION_WORDS|frozenset('university medical center centre department faculty research school of the and for '
                                   'de la los del et des at in science sciences'.split())


def pointer(row):
    return {k:row[k] for k in ('work_id','source_updated_at','author_offset','title','raw_name','doi')}


@lru_cache(maxsize=20000)
def affiliation_key(value):
    parts = tuple(affiliation_tokens(value.replace('[email redacted]','')))
    return parts if sum(any(c.isalpha() for c in part) for part in parts)>=4 else ()


@lru_cache(maxsize=20000)
def phrases(parts):
    return {snippet for i in range(len(parts)-4) if (snippet:=parts[i:i+5])
            and INSTITUTION_WORDS.intersection(snippet)
            and len({w for w in snippet if w not in STOP and w.isalpha()})>=2}


def shared_affiliation(a,b):
    for x in a['affiliations']:
        first = affiliation_key(x)
        if not first:
            continue
        for y in b['affiliations']:
            second = affiliation_key(y)
            if second and first==second:
                return dict(kind='normalized_raw_affiliation',left=x,right=y)
            if shared:=phrases(first)&phrases(second):
                return dict(kind='specific_shared_institution_phrase',left=x,right=y,phrase=' '.join(min(shared)))
    return None


def shared_collaborator(a,b):
    for x in a['team']:
        for y in b['team']:
            if compare(x['name'],y['name'])[0]!='compatible':
                continue
            if x['account'] and x['account']==y['account']:
                return dict(kind='shared_valid_coauthor_orcid',left=x['name'],right=y['name'],orcid=x['account'])
            if x['block']==y['block'] and max(x['frequency'],y['frequency'])<=64:
                return dict(kind='shared_rare_coauthor_name',left=x['name'],right=y['name'],
                            frequency=max(x['frequency'],y['frequency']))
    return None


def prepare(row):
    k = int(row['k'])
    names = row['byline_names']
    data = dict(row,work_id=f"https://openalex.org/W{row['w']}",source_updated_at=row['ts'],author_offset=k,
               publication_year=int(row['y']),raw_name=row['raw_name'] or '',
               raw_orcid=orcid(row['account']),profile_size=int(row['profile_size']),
               guarded=any(yes(row[x]) for x in ('held','repeated')) or int(row['repeated_seed_positions'])>1
                 or any(j!=k and compare(row['raw_name'],name)[0]=='compatible' for j,name in enumerate(names)))
    data['team'] = [
        dict(name=names[int(t['k'])] or '',account=orcid(t['account']),block=t['block'],frequency=int(t['frequency']))
        for t in row['team']
        if compare(row['raw_name'],names[int(t['k'])])[0]!='compatible'
    ]
    return data


def profile_pair(left,right):
    if any(row['guarded'] for row in (*left,*right)):
        return 'held_or_repeated_byline', None
    if len({r['raw_orcid'] for r in (*left,*right) if r['raw_orcid']})>1:
        return 'conflicting_valid_orcids', None
    if ({r['work_id'] for r in left}&{r['work_id'] for r in right}
         or ({doi(r['doi']) for r in left}-{''})&({doi(r['doi']) for r in right}-{''})):
        return 'same_work_or_doi', None
    if any(compare(a,b)[0]=='conflict' for a in {r['raw_name'] for r in left} for b in {r['raw_name'] for r in right}):
        return 'incompatible_full_names', None
    candidates = []
    compatible = False
    for a in left:
        for b in right:
            name,operation = compare(a['raw_name'],b['raw_name'])
            if name!='compatible':
                continue
            compatible = True
            aff = shared_affiliation(a,b)
            colleague = shared_collaborator(a,b)
            if aff or colleague:
                score = (int(bool(aff))+int(bool(colleague)),int(bool(colleague)),
                         int(operation=='normalized_name'),a['publication_year']+b['publication_year'])
                candidates.append((score,a,b,operation,aff,colleague))
    if not candidates:
        return ('no_shared_affiliation_or_distinctive_coauthor' if compatible else 'name_alignment_insufficient'),None
    _,a,b,name,aff,colleague = max(candidates,key=lambda x:x[0])
    return 'supported',dict(left=pointer(a),right=pointer(b),name_operation=name,affiliation=aff,collaborator=colleague)


def subsets(profiles,pairs):
    graph = Unions()
    for (a,b), (reason,_) in pairs.items():
        if reason=='supported':
            graph.add((a,b))
    chosen,tied,limited = [],set(),set()
    for component in graph.clusters():
        remaining = component
        while len(remaining)>=2:
            try:
                cliques = maximum_cliques(remaining,lambda a,b:pairs[a,b][0]=='supported')
            except SearchLimit:
                limited.update(remaining)
                break
            if not cliques:
                break
            occurrences = Counter(ref for clique in cliques for ref in clique)
            for clique in cliques:
                if all(occurrences[ref]==1 for ref in clique):
                    chosen.append(clique)
                else:
                    tied.update(clique)
            remaining = [ref for ref in remaining if ref not in occurrences]
    return chosen,tied,limited


def decide(block):
    profiles = defaultdict(list)
    for row in block:
        profiles[row['profile_ref']].append(row)
    check(len(block)==int(block[0]['block_size']) and len(profiles)>1,'Incomplete sampled seed')
    incomplete = {ref for ref,rows in profiles.items() if len(rows)!=rows[0]['profile_size']}
    conflicts_inside = {ref for ref,rows in profiles.items()
                        if len({r['work_id'] for r in rows})!=len(rows)
                        or len({d for r in rows if (d:=doi(r['doi']))})!=sum(bool(doi(r['doi'])) for r in rows)}
    pairs = {}
    groups, tied, limited = [],set(),set()
    if len(profiles)<=256:
        for a,b in combinations(sorted(profiles),2):
            if a in incomplete or b in incomplete:
                pairs[a,b] = ('membership_extends_outside_sampled_seed',None)
            elif a in conflicts_inside or b in conflicts_inside:
                pairs[a,b] = ('same_work_or_doi',None)
            else:
                pairs[a,b] = profile_pair(profiles[a],profiles[b])
        groups,tied,limited = subsets(profiles,pairs)
    declines = Counter()
    survivor = {}
    moves = []
    for group in groups:
        winner = min(group,key=lambda ref:(-len(profiles[ref]),ref))
        survivor.update({ref:winner for ref in group})
        for retired in group:
            if retired==winner:
                continue
            _,proof = pairs[tuple(sorted((retired,winner)))]
            assert proof
            explanation = ('Your paper was on a provisional profile merged with this profile. '
                           'The supporting bylines share an OpenAlex author ID, have compatible names, and '
                           + ('share affiliation and a distinctive coauthor.'
                              if proof['affiliation'] and proof['collaborator'] else
                              'share a recorded institutional affiliation.' if proof['affiliation'] else
                              'share a distinctive coauthor.'))
            moves.append(dict(previous_ref=retired,profile_ref=winner,proof=proof,explanation=explanation,
                              positions=[pointer(row) for row in profiles[retired]]))
    pair_results = []
    for (a,b),(reason,proof) in pairs.items():
        decline_reason = None
        if survivor.get(a,a)!=survivor.get(b,b):
            decline_reason = reason
            if reason=='supported':
                decline_reason = ('component_search_limit' if a in limited or b in limited else
                                  'tied_or_competing_supported_subsets')
            declines[decline_reason]+=1
        pair_results.append(dict(left=a,right=b,reason=reason,decline_reason=decline_reason,proof=proof))
    return dict(seed=int(block[0]['seed']),size_band=block[0]['size_band'],has_account=yes(block[0]['has_account']),
                population=int(block[0]['population']),positions=len(block),profiles=len(profiles),
                incomplete_profiles=len(incomplete),held_positions=sum(yes(r['held']) for r in block),
                moves=moves,groups=len(groups),moved_bylines=sum(len(r['positions']) for r in moves),
                duplicate_or_held_moves=sum(r['guarded'] for r in block
                                            if r['profile_ref'] in survivor and survivor[r['profile_ref']]!=r['profile_ref']),
                participating_bylines=sum(len(profiles[ref]) for ref in survivor),
                declined_pairs=dict(declines),
                pair_results=pair_results)


def estimates(decisions):
    strata=defaultdict(list)
    for row in decisions:
        strata[row['size_band'],row['has_account']].append(row)
    estimates = {}
    for metric in ('moved_bylines','participating_bylines','retired_profiles'):
        total = var = 0
        for batch in strata.values():
            sample = [len(row['moves']) if metric=='retired_profiles' else row[metric] for row in batch]
            n,pop = len(sample),batch[0]['population']
            total += sum(sample)*pop/n
            if n>1:
                var += pop**2*(1-n/pop)*variance(sample)/n
        estimates[metric] = dict(estimated=total,se=math.sqrt(max(0,var)))
    return estimates


def score():
    data = read(ROOT/'results/23export.json')
    blocks=defaultdict(list)
    for row in data:
        blocks[int(row['seed'])].append(prepare(row))
    decisions=[decide(block) for block in blocks.values()]
    check(sum(r['duplicate_or_held_moves'] for r in decisions)==0,'A guard was bypassed')
    retired = [m['previous_ref'] for row in decisions for m in row['moves']]
    winners = {m['profile_ref'] for row in decisions for m in row['moves']}
    check(len(set(retired))==len(retired) and not set(retired)&winners,'Nonunique or chained redirect')
    frame = read(ROOT/'results/12frame_audit.json')
    eligible = sum(int(r['bylines']) for r in frame if yes(r['cross_profile']) and r['size_band']!='257_plus')
    eligible_blocks = sum(int(r['blocks']) for r in frame if yes(r['cross_profile']) and r['size_band']!='257_plus')
    planned = {(r['size_band'],yes(r['has_account'])):int(r['blocks'])
               for r in frame if yes(r['cross_profile']) and r['size_band']!='257_plus'}
    seen = {(r['size_band'],r['has_account']):r['population'] for r in decisions}
    check(planned==seen,'Sample omitted a nonempty stratum or frame counts differ')
    outcome = dict(positions=len(data),seeds=len(decisions),eligible_frame_bylines=eligible,eligible_frame_seeds=eligible_blocks,
                   provisional_frame_bylines=sum(int(r['bylines']) for r in frame),
                   oversized_frame_bylines=sum(int(r['bylines']) for r in frame
                                               if yes(r['cross_profile']) and r['size_band']=='257_plus'),
                   groups=sum(r['groups'] for r in decisions),retired_profiles=len(retired),profiles_in_sample=len({r['profile_ref'] for r in data}),
                   moved_bylines=sum(r['moved_bylines'] for r in decisions),
                   participating_bylines=sum(r['participating_bylines'] for r in decisions),
                   blank_raw_orcid_bylines=sum(not orcid(r['account']) for r in data),
                   held_positions=sum(r['held_positions'] for r in decisions),
                   weighted_estimates=estimates(decisions),strata=len(planned),vertex_ai_calls=0)
    save(ROOT/'score.json',outcome)
    save(ROOT/'decisions.json',decisions)
    print(outcome,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    score()
