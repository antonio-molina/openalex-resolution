import unittest

from pilot.account_index_score import details


ACCOUNT = '0000000218255621'


def profile(index, name, state='provisional', held=False):
    row = dict(w=str(index), k='0', ts='2026-09-24', doi=f'10.1000/p{index}', published='2026-09-23',
               title=f'Work {index}', raw_name=name, account=ACCOUNT, repeated=False, explicit_hold=False)
    return dict(members=[row], size=1, held=held, state=state,
                account_entry=dict(positions='1', guarded='0'))


def proposal(profiles):
    row=profiles['a']['members'][0]
    return details(dict(row,profile_ref='a', refs=len(profiles),positions=len(profiles)),profiles)


class AccountIndexScoreTests(unittest.TestCase):
    def test_clusters_before_attaching_every_source_to_established_target(self):
        full = 'Carlos Julio Mendez'
        profiles = {'a': profile(1,full), 'b': profile(2,'Carlos J Mendez'),
                    'target': profile(3,full,'grouped')}
        result = proposal(profiles)
        self.assertEqual('attach',result['decision'])
        self.assertEqual(['a','b'],result['component'])
        self.assertEqual([('a','target'),('b','target')],
                         [(r['source'],r['target']) for r in result['routes']])

    def test_initials_do_not_bridge_incompatible_expansions(self):
        profiles = {'a': profile(1,'Carlos Julio Mendez'), 'b': profile(2,'Carlos J Mendez'),
                    'c': profile(3,'Carlos Julian Mendez')}
        result = proposal(profiles)
        self.assertEqual('provisional_component_has_an_unsupported_bridge',result['reason'])
        self.assertFalse(result['routes'])

    def test_account_with_held_sibling_is_deferred(self):
        full = 'Carlos Julio Mendez'
        profiles = {'a': profile(1,full), 'b': profile(2,full), 'h': profile(3,full,'grouped_on_hold',True)}
        result = proposal(profiles)
        self.assertEqual('account_has_held_or_repeated_posting',result['reason'])
        self.assertFalse(result['routes'])


if __name__ == '__main__':
    unittest.main()
