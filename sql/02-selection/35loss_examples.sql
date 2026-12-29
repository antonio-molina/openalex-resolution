WITH labels AS (
 SELECT id,prior_ts,chosen_ts,candidate,review_group,old_count,new_count,
 lost_orcids,lost_names,lost_affs,orcid_delta,aff_delta_count,
 CASE WHEN candidate AND fewer_links THEN 'fewer_links'
 WHEN candidate AND fewer_corr THEN 'fewer_corresponding'
 WHEN selected AND old_count>0 AND new_count=0 THEN 'empty_replacement'
 WHEN selected AND lost_orcids>0 AND orcid_delta>=0 THEN 'orcid_literal_change'
 WHEN selected AND lost_affs>0 AND aff_delta_count>=0 THEN 'affiliation_literal_change'
 WHEN selected AND lost_names>0 AND name_delta>=0 THEN 'name_literal_change' END example
 FROM exception_test
)
SELECT * FROM labels WHERE example IS NOT NULL
QUALIFY ROW_NUMBER() OVER(PARTITION BY example ORDER BY FARM_FINGERPRINT(id),id)<=4
ORDER BY example,id
