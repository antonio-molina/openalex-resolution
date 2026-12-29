SELECT COUNT(*) anchors_with_2025_account,
 COUNTIF(name_or_work_conflict) anchors_with_global_conflict,
 COUNTIF(cross_year_doi) anchors_with_cross_year_doi,
 COUNTIF(name_or_work_conflict OR cross_year_doi) anchors_flagged_for_review,
 COUNTIF(accepted_2025>0) anchors_extended,
 COUNTIF(accepted_2025>0 AND (name_or_work_conflict OR cross_year_doi)) anchors_extended_with_a_flag,
 (SELECT COUNTIF(same_doi_2026) FROM classified_account) positions_cross_year_doi,
 (SELECT COUNTIF(account_conflict) FROM classified_account) positions_account_conflict,
 (SELECT COUNT(DISTINCT c.compact) FROM classified_account c
  WHERE c.status='eligible_account' AND EXISTS (SELECT 1 FROM prior_accounts p
    WHERE p.compact=c.compact AND p.block=c.block AND p.code='S')
  AND NOT EXISTS (SELECT 1 FROM anchors a WHERE a.compact=c.compact AND a.block=c.block)) accounts_with_unresolved_2026_peer
FROM anchor_impact
