"""Conservative proposals within complete strict blocks. All outputs are provisional."""
from collections import Counter
from itertools import combinations
import re

from .evidence import key, norm, orcid, require, yes

LEGACY_VERSION = '2026-pilot-v1'
VERSION = '2026-pilot-v2'
VERSIONS = (LEGACY_VERSION, VERSION)
TEAM_LIMIT = 30
MAX_BLOCK = 160
RARE = 16  # Phase 0 approximate p99. Experimental, not a precision guarantee.
GROUP = re.compile(r'\b(consortium|committee|collaboration|study group|investigators|task force|network|working group)\b')


def full_name(name):
    words = re.findall(r'[^\W\d_]+', name, re.UNICODE)
    return sum(len(x)>1 for x in words)>=2 and not GROUP.search(name)


def words(s):
    return ' '+' '.join(re.findall(r'\w+', norm(s)))+' '


def affiliations(row):
    """Check catalog hypotheses independently per string, never propagate between works."""
    results = []
    for i, raw in enumerate(row['raw_affiliations']):
        matches = {}
        for inst in row['catalog']:
            label = words(inst.get('label'))
            ror = inst.get('ror')
            if ror and inst.get('id') and len(label.strip())>=12 and len(label.split())>=2 and label in words(raw):
                matches[inst['id']] = ror
        unique = len(matches)==1
        results.append(dict(index=i, candidates=sorted(matches),
                            corroborated=next(iter(matches.values())) if unique else None,
                            reason='catalog_phrase' if unique else 'ambiguous' if matches else 'unresolved'))
    return results


def features(row, repeated, mask=False):
    account = None if mask else orcid(row['raw_orcid'])
    guards = list(row['version_flags'])
    if mask:
        # Prior byline change flags can depend on literal ORCID changes.
        guards = [g for g in guards if g!='byline_review']
    if yes(row['flag']) or row['kind']=='retraction':
        guards.append('sensitive')
    if not full_name(row['block']):
        guards.append('group_or_short')
    if repeated:
        guards.append('same_name_twice')
    if account:
        if int(row.get('account_names') or 0)!=1 or yes(row.get('repeated_account')):
            guards.append('global_orcid_review')
    if not mask and norm(row['raw_orcid']) and not account:
        guards.append('invalid_orcid')
    links = affiliations(row)
    team = {p['block'] for p in row['collaborators']
            if p['block'] and full_name(p['block']) and int(p['frequency'])<=RARE}
    return dict(account=account, guards=sorted(set(guards)), links=links,
                institutions={x['corroborated'] for x in links if x['corroborated']},
                team=team if int(row['n'])<=TEAM_LIMIT else set())


def compare(a,b,x,y,*,version=VERSION):
    """Use only the current evidence. Neither input seed is consulted."""
    shared_people = sorted(x['team'] & y['team'])
    shared_orgs = sorted(x['institutions'] & y['institutions'])
    topic = bool(a['topic'] and a['topic']==b['topic'])
    same = bool(x['account'] and x['account']==y['account'])
    different = bool(x['account'] and y['account'] and not same)
    count = len(shared_people)
    corroboration = count>=2 and (bool(shared_orgs) or (count>=3 and topic))
    if a['id']==b['id']:
        reason = 'same_work'
    elif norm(a['doi']) and norm(a['doi'])==norm(b['doi']):
        reason = 'same_doi_review'
    elif different:
        reason = 'multiple_account_review' if corroboration else 'different_accounts'
    elif x['guards'] or y['guards']:
        reason = 'guarded'
    elif same and (shared_orgs or count):
        reason = 'account_supported'
    elif same and version==VERSION and a['block']==b['block'] and full_name(a['block']):
        reason = 'account_full_name'
    elif corroboration:
        reason = 'team_supported'
    elif same:
        reason = 'account_only_review'
    else:
        reason = 'insufficient'
    return dict(reason=reason, compatible=reason in ('account_supported','account_full_name','team_supported'),
                same_account=same, different_accounts=different, shared_team=shared_people,
                shared_institutions=shared_orgs, same_topic=topic)


def complete_link(keys, pairs):
    """Never infer A=C from A=B and B=C. Stable ordering breaks competing ties."""
    groups = {k:{k} for k in keys}
    candidates = [p for p,v in pairs.items() if v['compatible']]
    candidates.sort(key=lambda p:(not pairs[p]['same_account'], -len(pairs[p]['shared_team']),p))
    for a,b in candidates:
        left, right = groups[a],groups[b]
        if left is right:
            continue
        if all(pairs[tuple(sorted((i,j)))]['compatible'] for i in left for j in right):
            union = left | right
            for k in union:
                groups[k] = union
    return {i:min(g) for i,g in groups.items()}


def resolve_block(rows, mask=False, *, version=VERSION):
    require(version in VERSIONS,'Unknown rule version')
    require(0<len(rows)<=MAX_BLOCK,'Outside reviewed pilot bound')
    lookup = {key(r):r for r in rows}
    require(len(lookup)==len(rows) and len({r['block'] for r in rows})==1,'Invalid block')
    keys = sorted(lookup)
    work_counts = Counter(r['id'] for r in rows)
    attrs = {k:features(lookup[k],work_counts[k[0]]>1,mask) for k in keys}
    pairs = {(a,b):compare(lookup[a],lookup[b],attrs[a],attrs[b],version=version) for a,b in combinations(keys,2)}
    membership = complete_link(keys,pairs)
    return attrs,pairs,membership
