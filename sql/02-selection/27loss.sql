SELECT candidate,first_ok,selected,COUNT(*) ids,COUNTIF(lost_names>0) ids_losing_names,
 COUNTIF(lost_orcids>0) ids_losing_orcids,COUNTIF(lost_affs>0) ids_losing_affs,
 SUM(lost_names) lost_names,SUM(lost_orcids) lost_orcids,SUM(lost_affs) lost_affs,
 SUM(gained_names) gained_names,SUM(gained_orcids) gained_orcids,SUM(gained_affs) gained_affs,
 SUM(lost_bundles) lost_bundles,SUM(gained_bundles) gained_bundles,
 COUNTIF(lost_orcids>0 AND orcid_delta>=0) lost_orcid_no_drop,
 COUNTIF(lost_names>0 AND name_delta>=0) lost_name_no_drop,
 COUNTIF(lost_affs>0 AND aff_delta_count>=0) lost_aff_no_drop,
 COUNTIF(value_loss_flag AND new_count=old_count) lost_same_size
FROM exception_test GROUP BY candidate,first_ok,selected ORDER BY ids DESC
