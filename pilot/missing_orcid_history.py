"""Cross-ID history retrieval for rules-only, read-only missing-ORCID proposals."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from html import unescape
from itertools import combinations, product
import json
from pathlib import Path
import re

from .adjudication_context import paper_date
from .compatible_names import compare, tokens
from .evidence import norm, orcid
from .orcid_review import doi
from .provisional_seed_pilot import affiliation_key, INSTITUTION_WORDS, phrases, STOP
from .rules import TEAM_LIMIT, full_name

POLICY = 'missing-orcid-cross-id-history-v1'
COAUTHOR_MAX_FREQUENCY = 64
MIN_LEAD = 3
MAX_CANDIDATES = 128
GENERIC_INSTITUTION_WORDS = STOP | frozenset('national state royal central technical technology general '
                                             'international regional community teaching polytechnic federal'.split())


def institutions(row):
    keys = {'id:' + norm(value) for value in row.get('institution_ids', []) if value}
    for raw in row.get('raw_affiliations', []):
        if not raw:
            continue
        raw = unescape(raw)
        parts = affiliation_key(raw)
        if INSTITUTION_WORDS.intersection(parts) and len({w for w in parts if w.isalpha() and w not in STOP}) >= 2:
            keys.add('raw:' + ' '.join(parts))
        keys.update('phrase:' + ' '.join(signature) for signature in phrases(parts))
        for component in re.split(r'[,;\n]', raw):
            words = tokens(component, fold_marks=True)
            if (2 <= len(words) <= 8 and
                    (words[0] in INSTITUTION_WORDS or words[-1] in INSTITUTION_WORDS) and
                    any(len(word) >= 3 and word not in GENERIC_INSTITUTION_WORDS for word in words)):
                keys.add('component:' + ' '.join(words))
    return frozenset(keys)


def coauthors(row, name):
    size = int(row.get('n') or row.get('author_count') or 0)
    if not 2 <= size <= TEAM_LIMIT:
        return frozenset()
    keys = set()
    for person in row.get('collaborators', []):
        block = ' '.join(tokens(person.get('block') or person.get('name'), fold_marks=True))
        frequency = int(person.get('frequency') or 0)
        name_verdict, operation = compare(block, name)
        if (full_name(block) and 1 <= frequency <= COAUTHOR_MAX_FREQUENCY and
                name_verdict != 'compatible' and operation != 'one_token_edit_requires_review'):
            keys.add(block)
    return frozenset(keys)


@dataclass(frozen=True)
class Paper:
    row: dict
    work_id: str
    offset: int
    version: str
    name_pairs: tuple
    institutions: frozenset
    coauthors: frozenset
    publication_keys: frozenset

    @classmethod
    def from_row(cls, row):
        work_id = row.get('work_id') or row.get('id')
        version = row.get('source_updated_at') or row.get('ts')
        offset = row.get('author_offset', row.get('k'))
        if not work_id or not version or offset is None:
            raise ValueError('Work ID, selected raw version and author offset are required')
        name = row.get('raw_name') or ''
        full_tokens = sorted({t for t in tokens(name, fold_marks=True) if len(t) >= 2})
        value = doi(row.get('doi'))
        keys = {'doi:' + value} if value else {'work:' + work_id}
        return cls(row, work_id, int(offset), version,
                   tuple(combinations(full_tokens, 2)) if full_name(norm(name)) else (),
                   institutions(row), coauthors(row, name), frozenset(keys))

    @property
    def name(self):
        return self.row.get('raw_name')

    @property
    def date(self):
        return paper_date(self.row.get('publication_date') or self.row.get('pub'))

    def posting_keys(self):
        signals = self.institutions | {'coauthor:' + key for key in self.coauthors}
        return product(self.name_pairs, signals)

    def pointer(self):
        return dict(work_id=self.work_id, source_updated_at=self.version, author_offset=self.offset,
                    raw_name=self.name, title=self.row.get('title'), publication_date=self.date.isoformat() if self.date else None,
                    doi=self.row.get('doi'), raw_affiliations=self.row.get('raw_affiliations', []),
                    topic=self.row.get('topic'), topic_family=self.row.get('topic_family'))


def distinct_publications(papers):
    """Use normalized DOI when present and the work ID otherwise."""
    groups = defaultdict(list)
    for paper in papers:
        groups[paper.publication_keys].append(paper)
    return list(groups.items())


def rank_context(target, witnesses):
    """Topics and dates contribute ranking points only on corroborating publications."""
    topical, temporal = 0, 0
    for paper in witnesses:
        if target.row.get('topic') and target.row['topic'] == paper.row.get('topic'):
            topical = 2
        elif target.row.get('topic_family') and target.row['topic_family'] == paper.row.get('topic_family'):
            topical = max(topical, 1)
        if target.date and paper.date:
            gap = abs(target.date.year - paper.date.year)
            temporal = max(temporal, 2 if gap <= 2 else 1 if gap <= 5 else 0)
    return topical, temporal


class HistoryIndex:
    """Index terminal profile references from a pinned history snapshot."""

    def __init__(self, profiles, *, max_candidates=MAX_CANDIDATES):
        self.profiles = {}
        self.postings = defaultdict(set)
        self.max_candidates = max_candidates
        for profile in profiles:
            ref = profile['profile_ref']
            if ref in self.profiles:
                raise ValueError(f'Duplicate profile reference {ref}')
            papers = [Paper.from_row(row) for row in profile['works']]
            accounts = {orcid(row.row.get('effective_orcid', row.row.get('raw_orcid'))) for row in papers}
            accounts.discard(None)
            accounts.discard('')
            blocking_reason = ('profile_identity_hold' if profile.get('hold') else
                               'profile_has_conflicting_accounts' if len(accounts) > 1 else None)
            state = profile.get('state')
            for paper in papers:
                for key in paper.posting_keys():
                    self.postings[key].add(ref)
            self.profiles[ref] = (state, blocking_reason, distinct_publications(papers))

    def score(self, target, ref):
        state, blocked, groups = self.profiles[ref]
        witnesses = []
        institution_counts, coauthor_counts = Counter(), Counter()
        institution_groups, coauthor_groups = set(), set()
        for keys, papers in groups:
            if keys & target.publication_keys or any(p.work_id == target.work_id for p in papers):
                if any(p.work_id == target.work_id and p.version == target.version and p.offset != target.offset
                       for p in papers):
                    blocked = blocked or 'another_byline_on_target_work'
                continue
            group_evidence, shared_inst, shared_team = [], set(), set()
            for peer in papers:
                name, operation = compare(target.name, peer.name)
                if name == 'conflict':
                    blocked = blocked or 'profile_has_incompatible_name'
                if name != 'compatible':
                    continue
                inst = target.institutions & peer.institutions
                team = target.coauthors & peer.coauthors
                if inst or team:
                    shared_inst.update(inst)
                    shared_team.update(team)
                    group_evidence.append((peer, operation, inst, team))
            if group_evidence:
                group_id = len(witnesses)
                if shared_inst:
                    institution_groups.add(group_id)
                if shared_team:
                    coauthor_groups.add(group_id)
                institution_counts.update(shared_inst)
                coauthor_counts.update(shared_team)
                witnesses.append(group_evidence)
        repeated_inst = sorted(key for key, count in institution_counts.items() if count >= 2)
        repeated_team = sorted(key for key, count in coauthor_counts.items() if count >= 2)
        mixed = bool(institution_groups and coauthor_groups and len(institution_groups | coauthor_groups) >= 2)
        topic, date = rank_context(target, (p for group in witnesses for p, *_ in group))
        components = dict(papers=3 * min(len(witnesses), 2), recurring_coauthor=4 * bool(repeated_team),
                          institution_history=3 * bool(repeated_inst), separate_signals=2 * mixed,
                          topic=topic, date=date)
        return dict(profile_ref=ref, state=state, blocking_reason=blocked, score=sum(components.values()),
                    components=components, independent_publications=len(witnesses),
                    meets_identity_rule=bool(repeated_inst or repeated_team or mixed),
                    recurring_coauthors=repeated_team, recurring_institutions=repeated_inst,
                    separate_coauthor_and_institution=mixed,
                    evidence=[[dict(work=peer.pointer(), name_rule=operation,
                                    shared_institutions=sorted(inst), shared_coauthors=sorted(team))
                               for peer, operation, inst, team in group] for group in witnesses])

    def decide(self, byline):
        target = Paper.from_row(byline)
        result = dict(policy=POLICY, action='defer', profile_ref=None, byline=target.pointer(), ranked=[])
        if byline.get('hold'):
            return dict(result, reason='identity_hold')
        if orcid(byline.get('effective_orcid', byline.get('raw_orcid'))):
            return dict(result, reason='usable_orcid_route')
        refs = set()
        # Exceeding the bound defers the whole case before scoring a partial shortlist.
        for key in target.posting_keys():
            matching = self.postings.get(key, ())
            if len(matching) > self.max_candidates:
                return dict(result, reason='candidate_search_bound')
            refs.update(matching)
            if len(refs) > self.max_candidates:
                return dict(result, reason='candidate_search_bound')
        if not refs:
            return dict(result, reason='no_history_candidates')
        ranked = sorted((self.score(target, ref) for ref in refs), key=lambda row: (-row['score'], row['profile_ref']))
        result['ranked'] = ranked
        plausible = [row for row in ranked if row['independent_publications'] and
                     row['blocking_reason'] not in {'profile_has_incompatible_name', 'another_byline_on_target_work'}]
        if not plausible or not plausible[0]['meets_identity_rule']:
            return dict(result, reason='insufficient_independent_corroboration')
        best = plausible[0]
        if best['blocking_reason'] or best['state'] != 'established':
            return dict(result, reason='leading_profile_unavailable_as_anchor')
        if len(plausible) > 1:
            result['lead'] = best['score'] - plausible[1]['score']
            if result['lead'] < MIN_LEAD:
                return dict(result, reason='competing_profiles_without_clear_lead')
        reason = ('recurring_distinctive_coauthor' if best['recurring_coauthors'] else
                  'corroborating_institution_history' if best['recurring_institutions'] else
                  'coauthor_and_institution_on_separate_papers')
        explanation = (f"Compatible names and {reason.replace('_', ' ')} support this assignment across "
                       f"{best['independent_publications']} separate publications.")
        if 'lead' in result:
            explanation += f" The candidate scored {result['lead']} points above the next plausible profile."
        return dict(result, action='propose_attachment', profile_ref=best['profile_ref'],
                    reason=reason, explanation=explanation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='JSON object with profiles and bylines arrays')
    parser.add_argument('output', type=Path, help='Path for JSON Lines decisions')
    args = parser.parse_args()
    evidence = json.loads(args.input.read_text())
    index = HistoryIndex(evidence['profiles'])
    with args.output.open('x') as out:
        for byline in evidence['bylines']:
            print(json.dumps(index.decide(byline), ensure_ascii=False), file=out)


if __name__ == '__main__':
    main()
