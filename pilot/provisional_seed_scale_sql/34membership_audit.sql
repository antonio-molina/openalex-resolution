WITH membership AS (
 SELECT previous_ref,COUNT(*) AS n,ANY_VALUE(profile_size) AS expected,
        COUNT(DISTINCT profile_ref) AS destinations
 FROM scale_delta GROUP BY previous_ref
), statuses AS (
 SELECT COUNT(*) AS positions,COUNTIF(moved_from_fragment) AS moved_excluding_survivors,
        COUNTIF(held OR repeated) AS held_or_repeated,
        COUNT(DISTINCT CONCAT(CAST(w AS STRING),'/',CAST(k AS STRING),'/',CAST(ts AS STRING))) AS unique_positions
 FROM scale_delta
)
SELECT statuses.*,
 (SELECT COUNT(*) FROM membership) AS retired_references,
 (SELECT COUNTIF(n!=expected OR destinations!=1) FROM membership) AS partial_or_multi_destination,
 (SELECT COUNT(*) FROM scale_members) AS joined_evidence,
 (SELECT COUNT(*) FROM scale_group_totals) AS promoted_profiles,
 (SELECT COUNTIF(doi_collisions!=0 OR works!=authorships OR account_count>1 OR guarded>0)
  FROM scale_group_totals) AS invalid_new_groups,
 (SELECT COUNTIF(reported_orcid IS NOT NULL AND orcid IS NULL) FROM scale_profiles) AS withheld_account_display
FROM statuses
