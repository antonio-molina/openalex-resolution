SELECT src_pair,old_in,new_in,COUNT(*) ids, COUNTIF(count_error) count_errors,
 COUNTIF(title_changed) titles,COUNTIF(title_lost) titles_lost,
 COUNTIF(raw_changed) raw_changes,COUNTIF(raw_changed AND NOT bag_changed) reordered,
 COUNTIF(seed_changed) seed_changes,COUNTIF(seed_changed AND NOT raw_changed) only_seed_vs_raw,
 COUNTIF(aff_changed) aff_changes,COUNTIF(aff_delta_count<0) aff_losses,COUNTIF(aff_delta_count>0) aff_gains,
 COUNTIF(orcid_delta<0) orcid_losses,COUNTIF(orcid_delta>0) orcid_gains,COUNTIF(name_delta<0) name_losses,
 COUNTIF(n_old>n_new OR aff_delta_count<0 OR orcid_delta<0 OR name_delta<0 OR title_lost) any_loss,
 COUNTIF(sensitive) review_risk,
 COUNTIF(NOT(raw_changed OR aff_changed OR seed_changed OR title_changed OR sensitive OR doi_change OR source_change OR date_change OR kind_change OR creation_change OR para_change OR count_error) AND old_in AND new_in AND old_reason='direct' AND new_reason='direct') stable_checked
FROM audit GROUP BY src_pair,old_in,new_in ORDER BY ids DESC
