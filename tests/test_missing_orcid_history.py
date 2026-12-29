import unittest

from pilot.missing_orcid_history import HistoryIndex


NEW = 'Faculty of Engineering, University of Edinburgh'
OLD = 'Physics Department, University of Oxford'
TEAM = 'Miriam Porter'


def paper(work, *, name='Élodie Marie Bernard', affiliation=None, team=None,
          year=2025, topic='materials', seed='A1', **other):
    return dict(work_id=f'W{work}', source_updated_at='2026-09-23 05:00:35', author_offset=0,
                raw_name=name, raw_affiliations=[affiliation] if affiliation else [],
                publication_date=f'{year}-04-02', topic=topic, title=f'Paper number {work}',
                n=4, collaborators=[dict(block=team, frequency=12)] if team else [],
                openalex_author_id=seed, **other)


def profile(ref, *works, **other):
    return dict(profile_ref=ref, works=works, **{'state': 'established', **other})


class CrossIdHistoryTest(unittest.TestCase):
    def test_recurring_coauthor_bridges_employer_topic_and_openalex_id(self):
        target = paper(1, name='Bernard, Elodie M.', affiliation=NEW, team=TEAM, seed='A9')
        index = HistoryIndex([profile('established', *[
            paper(i, affiliation=OLD, team=TEAM, year=2015 + i, topic='fluid dynamics') for i in (2, 3)])])
        result = index.decide(target)
        self.assertEqual((result['action'], result['reason'], result['profile_ref']),
                         ('propose_attachment', 'recurring_distinctive_coauthor', 'established'))
        self.assertEqual(result['ranked'][0]['components']['topic'], 0)
        self.assertEqual(result['ranked'][0]['independent_publications'], 2)

    def test_institution_bridge_and_complementary_corroboration(self):
        target = paper(1, affiliation=NEW, team=TEAM)
        index = HistoryIndex([profile('established', paper(2, affiliation=OLD, team=TEAM),
                                      paper(3, affiliation='University of Edinburgh'))])
        self.assertEqual(index.decide(target)['reason'], 'coauthor_and_institution_on_separate_papers')

    def test_topics_and_dates_can_break_clear_lead_but_tie_defers(self):
        target = paper(1, affiliation=NEW)
        near = profile('near', paper(2, affiliation=NEW), paper(3, affiliation=NEW))
        far = profile('far', paper(4, affiliation=NEW, year=2014, topic='physics'),
                      paper(5, affiliation=NEW, year=2015, topic='physics'))
        result = HistoryIndex([near, far]).decide(target)
        self.assertEqual((result['profile_ref'], result['lead']), ('near', 4))
        target.update(publication_date=None, topic=None)
        result = HistoryIndex([near, far]).decide(target)
        self.assertEqual((result['reason'], result['lead']), ('competing_profiles_without_clear_lead', 0))

    def test_repository_duplicates_and_target_copies_cannot_corroborate(self):
        target = paper(1, affiliation=NEW, team=TEAM, doi='10.1/target')
        index = HistoryIndex([profile('established', paper(2, affiliation=NEW, team=TEAM, doi='10.1/witness'),
                                      paper(3, affiliation=NEW, team=TEAM, doi='https://doi.org/10.1/witness'),
                                      paper(4, affiliation=NEW, team=TEAM, doi='10.1/target'))])
        result = index.decide(target)
        self.assertEqual(result['reason'], 'insufficient_independent_corroboration')
        self.assertEqual(result['ranked'][0]['independent_publications'], 1)

    def test_equal_titles_with_different_dois_are_independent(self):
        target = paper(1, affiliation=NEW, team=TEAM, doi='10.1/target')
        title = 'The same title appearing on a paper and its notice'
        original = dict(paper(2, affiliation=NEW, team=TEAM, doi='10.1/original'), title=title)
        notice = dict(paper(3, affiliation=NEW, team=TEAM, doi='10.1/notice'), title=title)
        duplicate = dict(paper(4, affiliation=NEW, team=TEAM, doi='https://doi.org/10.1/notice'), title=title)
        result = HistoryIndex([profile('established', original, notice, duplicate)]).decide(target)
        self.assertEqual(result['action'], 'propose_attachment')
        self.assertEqual(result['ranked'][0]['independent_publications'], 2)

    def test_topics_and_dates_without_independent_links_do_not_attach(self):
        target = paper(1, affiliation=NEW)
        rows = [paper(2, affiliation=OLD), paper(3, affiliation=OLD)]
        self.assertEqual(HistoryIndex([profile('established', *rows)]).decide(target)['reason'],
                         'no_history_candidates')

    def test_hold_valid_orcid_and_unavailable_profiles(self):
        target = paper(1, affiliation=NEW)
        rows = [paper(2, affiliation=NEW), paper(3, affiliation=NEW)]
        index = HistoryIndex([profile('provisional', *rows, state='provisional')])
        self.assertEqual(index.decide(target)['reason'], 'leading_profile_unavailable_as_anchor')
        self.assertEqual(index.decide(dict(target, hold=True))['reason'], 'identity_hold')
        self.assertEqual(index.decide(dict(target, raw_orcid='0000-0002-9061-1256'))['reason'],
                         'usable_orcid_route')
        index = HistoryIndex([profile('held', *rows, hold=True)])
        self.assertEqual(index.decide(target)['reason'], 'leading_profile_unavailable_as_anchor')

    def test_candidate_bound_defers_without_ranking_partial_list(self):
        target = paper(1, affiliation=NEW)
        index = HistoryIndex([profile('first', paper(2, affiliation=NEW)),
                              profile('second', paper(3, affiliation=NEW))], max_candidates=1)
        result = index.decide(target)
        self.assertEqual((result['reason'], result['ranked']), ('candidate_search_bound', []))

    def test_another_position_on_target_work_and_conflicting_profile_names_block(self):
        target = paper(1, affiliation=NEW)
        historical = [paper(2, affiliation=NEW), paper(3, affiliation=NEW)]
        conflict = dict(paper(1, affiliation=NEW), author_offset=1)
        result = HistoryIndex([profile('established', *historical, conflict)]).decide(target)
        self.assertEqual(result['ranked'][0]['blocking_reason'], 'another_byline_on_target_work')
        conflict = paper(4, name='Leila Zuniga')
        result = HistoryIndex([profile('established', *historical, conflict)]).decide(target)
        self.assertEqual(result['ranked'][0]['blocking_reason'], 'profile_has_incompatible_name')
