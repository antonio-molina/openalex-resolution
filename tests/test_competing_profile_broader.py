import unittest

from pilot.competing_profile_broader import build_topic_support, verify_historical_focal


def paper(title,topic,subfield,field='F1'):
    return dict(title=title,topic=topic,topic_name=title,subfield=subfield,primary_field=field)


class BroaderTopicTests(unittest.TestCase):
    def test_subfield_agreement_and_curated_family(self):
        support=build_topic_support([dict(label='skin disease',pattern=r'\b(?:skin disease|psoriasis)\b',sources=[])])
        left=paper('Skin disease therapies','T1','S1')
        right=paper('Scalp psoriasis','T2','S2')
        self.assertEqual(support(left,right)['topic_operation'],'shared_research_theme')
        self.assertEqual(support(left,dict(right,subfield='S1'))['topic_operation'],'same_subfield')
        self.assertIsNone(support(left,paper('Cardiovascular medicine','T3','S3')))

    def test_ranked_topic_needs_affirmative_support_in_both_works(self):
        support=build_topic_support([])
        left=paper('One','T1','S1') | {'alternate_topics':[{'id':'T3','score':'0.85'}]}
        right=paper('Two','T2','S2') | {'alternate_topics':[{'id':'T3','score':'0.01'}]}
        self.assertIsNone(support(left,right))
        right['alternate_topics'][0]['score']='0.7'
        self.assertEqual(support(left,right)['topic_operation'],'shared_ranked_topic')

    def test_focal_history_can_clear_broad_flag_but_never_a_hold(self):
        affiliation='Department of Statistics Example University'
        row=dict(work_id='https://openalex.org/W1',source_updated_at='latest',author_offset=0,
                 raw_name='Eleanor Example',raw_orcid='0000-0003-0083-3865',doi='10.1/test',
                 affiliations=[affiliation],profile_state='grouped',reason_code='shared_orcid_and_name',
                 sensitive='false',historical_sensitive='false',version_guard='true')
        byline=[dict(name=row['raw_name'],account=row['raw_orcid'])]
        versions=[dict(source_updated_at='earlier',doi=row['doi'],type='review',is_retracted='false',
                       publication_date='2025-01-01',byline=byline),
                  dict(source_updated_at='latest',doi=row['doi'],type='article',is_retracted='false',
                       publication_date='2025-02-01',byline=byline)]
        affiliations={(row['work_id'],v['source_updated_at']):[dict(affiliations=[dict(raw=affiliation)])]
                      for v in versions}
        self.assertTrue(verify_historical_focal(row,versions,affiliations,set())['cleared'])
        self.assertFalse(verify_historical_focal(dict(row,profile_state='held'),versions,affiliations,set())['cleared'])
        affiliations[row['work_id'],'earlier']=[dict(affiliations=[dict(raw='Department of Mathematics Other University')])]
        self.assertFalse(verify_historical_focal(row,versions,affiliations,set())['cleared'])
