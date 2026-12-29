SELECT id,prior_ts,chosen_ts,review_group,candidate,selected,prior_type,chosen_type,prior_reason,chosen_reason,
 old_count,new_count,coverage_loss,lost_names,lost_orcids,lost_affs,lost_bundles,identity_fields_changed,
 topic_changed,topic_lost,fewer_links,fewer_txt,corr_changed,role_changed,flag_change,sensitive,doi_change
FROM exception_test
QUALIFY ROW_NUMBER() OVER(PARTITION BY review_group,candidate ORDER BY FARM_FINGERPRINT(id),id)<=5
ORDER BY review_group,candidate,id
