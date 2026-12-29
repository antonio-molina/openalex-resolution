CREATE TEMP TABLE corrected_review_selection AS
WITH positive AS (
 SELECT IF(r.promoted,'new_profile','merge') AS category,r.rule AS decision,r.previous_ref AS ref_a,r.survivor_before AS ref_b,
  r.previous_name AS name_a,r.survivor_name AS name_b,r.survivor, r.prior_bylines AS affected,
  r.lw,r.lk,r.rw,r.rk,r.proof_json
 FROM corrected_routes r
 QUALIFY ROW_NUMBER() OVER(PARTITION BY rule,r.promoted ORDER BY
    r.iteration!=0,
    FARM_FINGERPRINT(CONCAT('review-post-correction:',r.previous_ref)),r.previous_ref)<=48
), negative AS (
 SELECT 'merge_declined' AS category, IF(d.decision='compatible','competing_or_incomplete_direct_support',d.decision) AS decision,
  d.ref_a,d.ref_b,a.canonical_name AS name_a,b.canonical_name AS name_b,
  CAST(NULL AS STRING) AS survivor,0 AS affected,d.lw,d.lk,d.rw,d.rk,d.proof_json
 FROM corrected_pair_decisions d JOIN corrected_profile_evidence a ON a.profile_ref=d.ref_a
 JOIN corrected_profile_evidence b ON b.profile_ref=d.ref_b
 LEFT JOIN corrected_routes l ON l.previous_ref=d.ref_a LEFT JOIN corrected_routes r ON r.previous_ref=d.ref_b
 LEFT JOIN corrected_profile_delta x ON x.preserved_or_origin_ref=d.ref_a
 LEFT JOIN corrected_profile_delta y ON y.preserved_or_origin_ref=d.ref_b
 WHERE COALESCE(l.survivor,x.profile_ref,d.ref_a)!=COALESCE(r.survivor,y.profile_ref,d.ref_b)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY IF(d.decision='compatible','competing_or_incomplete_direct_support',d.decision)
    ORDER BY FARM_FINGERPRINT(CONCAT('review-post-correction:',d.ref_a,d.ref_b)),d.ref_a,d.ref_b)<=10
), hold_cases AS (
 SELECT profile_ref,ANY_VALUE(STRUCT(w,k)) AS witness,COUNT(*) AS affected
 FROM corrected_corpus WHERE profile_state='grouped_on_hold' GROUP BY profile_ref
 ORDER BY FARM_FINGERPRINT(profile_ref) LIMIT 10
), holds AS (
 SELECT 'hold_retained' AS category,'existing_identity_hold' AS decision,h.profile_ref AS ref_a,
  CAST(NULL AS STRING) AS ref_b,p.canonical_name AS name_a,CAST(NULL AS STRING) AS name_b,
  h.profile_ref AS survivor,h.affected,h.witness.w AS lw,h.witness.k AS lk,
  CAST(NULL AS INT64) AS rw,CAST(NULL AS INT64) AS rk,'{}' AS proof_json
 FROM hold_cases h JOIN `__BASE__.group_profiles` p USING(profile_ref)
)
SELECT * FROM positive UNION ALL SELECT * FROM negative UNION ALL SELECT * FROM holds
