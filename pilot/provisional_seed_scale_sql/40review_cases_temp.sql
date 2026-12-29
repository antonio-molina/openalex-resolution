CREATE TEMP TABLE scale_review_cases AS
WITH positive AS (
 SELECT CONCAT('P:',TO_HEX(old_ref)) AS case_id,'profile_merge' AS outcome,seed,
        old_ref AS left_ref,anchor_ref AS right_ref,TO_HEX(profile_ref) AS final_ref,
        lw,lk,rw,rk,aff,team,aff_left,aff_right,coauthor,op
 FROM scale_routes WHERE old_ref!=anchor_ref
 QUALIFY ROW_NUMBER() OVER(PARTITION BY (aff!=''),(team!='')
  ORDER BY FARM_FINGERPRINT(CONCAT('merge-review-v1:',TO_HEX(old_ref))),old_ref)<=34
), negative AS (
 SELECT CONCAT('N:',CAST(s.seed AS STRING),':',r.ref_a,':',r.ref_b) AS case_id,r.why AS outcome,s.seed,
        FROM_HEX(r.ref_a) AS left_ref,FROM_HEX(r.ref_b) AS right_ref,CAST(NULL AS STRING) AS final_ref,
        CAST(NULL AS INT64) AS lw,CAST(NULL AS INT64) AS lk,
        CAST(NULL AS INT64) AS rw,CAST(NULL AS INT64) AS rk,
        CAST(NULL AS STRING) AS aff,CAST(NULL AS STRING) AS team,CAST(NULL AS INT64) AS aff_left,
        CAST(NULL AS INT64) AS aff_right,CAST(NULL AS STRING) AS coauthor,CAST(NULL AS STRING) AS op
 FROM scale_scored s,UNNEST(s.outcome.examples) r
 QUALIFY ROW_NUMBER() OVER(PARTITION BY r.why ORDER BY
   FARM_FINGERPRINT(CONCAT('decline-review-v1:',CAST(s.seed AS STRING),':',r.ref_a,':',r.ref_b)))<=14
)
SELECT * FROM positive UNION ALL SELECT * FROM negative
