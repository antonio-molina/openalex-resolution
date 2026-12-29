WITH combined AS (
 SELECT COUNT(*) AS profiles,COUNT(DISTINCT profile_ref) AS unique_profiles,SUM(authorships) AS bylines
 FROM `__DEST__.group_profiles`
), review AS (
 SELECT survivor,ANY_VALUE(positions) AS positions,ANY_VALUE(works) AS works
 FROM `__DEST__.merge_membership` GROUP BY survivor
), sources AS (
 SELECT m.survivor,COUNT(*) AS members,COUNT(p.profile_ref) AS source_members,
        COUNT(DISTINCT NULLIF(p.orcid,'')) AS accounts,
        COUNTIF(p.profile_state!='grouped' OR p.replay_review_state IN ('held','hold_pending_indexed_doi_review')) AS holds
 FROM `__DEST__.merge_membership` m LEFT JOIN `__BASE__.group_profiles` p ON p.profile_ref=m.member
 GROUP BY m.survivor
)
SELECT combined.*,
 (SELECT COUNT(*) FROM review r FULL JOIN `__DEST__.merged_profiles` p ON p.profile_ref=r.survivor
  WHERE r.positions IS DISTINCT FROM p.authorships OR r.works IS DISTINCT FROM p.works) AS merge_errors,
 (SELECT COUNT(*) FROM sources WHERE members!=source_members OR accounts>1 OR holds!=0) AS source_errors,
 (SELECT COUNT(*) FROM `__DEST__.merge_redirects` r JOIN `__DEST__.group_profiles` p ON r.old_ref=p.profile_ref) AS active_retirees
FROM combined
